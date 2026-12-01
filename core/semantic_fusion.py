# -*- coding: utf-8 -*-
"""
语义-统计融合模块

实现"先验引导，后验校准"的混合决策体系。

后验校准采用正态-正态共轭更新（Murphy 2007 §2.2 式 (19)(20) 的 n=1 形态）：
语义先验给出 AR(1) 的先验分布，统计指纹给出观测值，后验精度 = 先验精度 + 观测精度。
数据充足度（期数 × 截面覆盖率 × 指纹有效性）通过放大观测噪声体现「数据薄则先验主导」。
核心组件：
- SemanticPrior: 语义先验，将语义分析结果转换为统计先验分布
- BayesianFactorClassifier: 贝叶斯分类器，支持语义先验的融合分类
- ConflictArbitrator: 冲突仲裁引擎，处理语义与统计不一致的情况
- SemanticStatisticalFusion: 端到端融合接口

设计哲学：
- 冷启动信任语义：数据不足时，语义是唯一可靠依据
- 数据充足信任统计：统计指纹是因子本质的反映
- 冲突时保守降级：不一致时采用最保守的混合管道
"""

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import numpy as np
import logging
from scipy import stats

from .fingerprint import FactorFingerprint, FactorType
from .classifier import ClassificationResult, AdaptiveFactorClassifier, ClassificationConfig
from .semantic import ExtractedRule, FactorSemanticUnderstanding

logger = logging.getLogger(__name__)


# =============================================================================
# 冲突诊断类型
# =============================================================================

class ConflictDiagnosis(Enum):
    """冲突诊断类型"""
    DESCRIPTION_ERROR = "description_error"
    MARKET_REGIME_CHANGE = "regime_change"
    CONSTRUCTION_IMPURITY = "impurity"
    STATISTICAL_NOISE = "noise"
    HUMAN_REVIEW = "human_review"


# =============================================================================
# 语义先验
# =============================================================================

@dataclass
class SemanticPrior:
    """
    语义先验：将语义分析结果转换为统计分类器可理解的先验分布
    
    Attributes
    ----------
    expected_type : FactorType
        语义推断的因子类型
    prior_strength : float
        先验强度 [0, 1]，0=无先验，1=完全信任先验
    confidence : float
        语义分析的置信度
    """
    expected_type: FactorType
    prior_strength: float = 0.7
    confidence: float = 0.7
    
    # 类别到类型的映射
    CATEGORY_TO_TYPE = {
        'value': FactorType.STATIC,
        'quality': FactorType.STATIC,
        'size': FactorType.STATIC,
        'momentum': FactorType.MIXED,
        'growth': FactorType.MIXED,
        'reversal': FactorType.DYNAMIC,
        'liquidity': FactorType.DYNAMIC,
        'sentiment': FactorType.DYNAMIC,
    }
    
    # 稳定性到类型的映射
    STABILITY_TO_TYPE = {
        'static': FactorType.STATIC,
        'dynamic': FactorType.DYNAMIC,
        'mixed': FactorType.MIXED,
    }
    
    # AR(1) 先验分布参数 (均值, 标准差)
    AR1_PRIOR_MAP = {
        FactorType.STATIC: (0.85, 0.10),
        FactorType.MIXED: (0.60, 0.15),
        FactorType.DYNAMIC: (0.20, 0.10),
        FactorType.UNKNOWN: (0.50, 0.25),
    }
    
    def to_ar1_prior(self) -> Tuple[float, float]:
        """
        将语义类型转换为 AR(1) 的高斯先验分布
        
        Returns
        -------
        Tuple[float, float]
            (均值, 标准差)
        """
        return self.AR1_PRIOR_MAP.get(self.expected_type, (0.50, 0.25))
    
    @classmethod
    def from_extracted_rule(cls, rule: ExtractedRule) -> 'SemanticPrior':
        """
        从 ExtractedRule 创建 SemanticPrior
        
        Parameters
        ----------
        rule : ExtractedRule
            语义分析提取的规则
            
        Returns
        -------
        SemanticPrior
            语义先验对象
        """
        # 确定因子类型
        factor_type = FactorType.UNKNOWN
        
        # 优先使用 category 映射
        if rule.category and rule.category in cls.CATEGORY_TO_TYPE:
            factor_type = cls.CATEGORY_TO_TYPE[rule.category]
        # category 缺失时回退到语义层推断的稳定性（STABILITY_TO_TYPE 此前无引用）
        elif getattr(rule, 'inferred_factor_type', None) in cls.STABILITY_TO_TYPE:
            factor_type = cls.STABILITY_TO_TYPE[rule.inferred_factor_type]
        
        # 计算先验强度
        prior_strength = rule.category_confidence * 0.8
        prior_strength += rule.overall_confidence * 0.2
        prior_strength = min(prior_strength, 1.0)
        
        return cls(
            expected_type=factor_type,
            prior_strength=prior_strength,
            confidence=rule.overall_confidence
        )
    
    @classmethod
    def from_description(cls,
                         description: str,
                         analyzer: Optional['FactorSemanticUnderstanding'] = None
                         ) -> 'SemanticPrior':
        """
        从自然语言描述直接创建 SemanticPrior

        Parameters
        ----------
        description : str
            因子构造描述
        analyzer : FactorSemanticUnderstanding, optional
            复用的语义分析器。缺省时新建一个；调用方持有实例时应传入——
            构造一套 tokenizer + SRL + 知识图谱 + matcher 的代价不低，
            批量分类里逐条重建会把它变成 O(n) 的固定开销。

        Returns
        -------
        SemanticPrior
            语义先验对象
        """
        if analyzer is None:
            analyzer = FactorSemanticUnderstanding()
        rule = analyzer.understand(description)
        return cls.from_extracted_rule(rule)


def estimate_data_sufficiency(data_months: int, fingerprint: FactorFingerprint) -> float:
    """数据充足度 [0, 1]，全仓唯一定义。

    三个分量：期数、截面覆盖率、指纹有效性。
    - 期数：优先用调用方给的 data_months，其次用指纹自带的 n_periods；
      两者都未知时不降权（指纹的 min_window 已保证下限）
    - 覆盖率：以 0.8 为满分基准；未知时不降权
    - 有效性：ar1 / rank_autocorr / sd_score 的可用比例
    AR(1) 不可用时直接返回 0 —— 没有统计证据谈不上「数据充足」。
    """
    if np.isnan(fingerprint.ar1_median):
        return 0.0

    months = data_months or getattr(fingerprint, 'n_periods', 0) or 0
    period_score = min(months / 24.0, 1.0) if months > 0 else 1.0

    coverage = getattr(fingerprint, 'coverage_ratio', np.nan)
    if np.isnan(coverage):
        coverage_score = 1.0
    else:
        coverage_score = min(float(coverage) / 0.8, 1.0)

    validity_score = 0.0
    if not np.isnan(fingerprint.ar1_median):
        validity_score += 0.5
    if not np.isnan(fingerprint.rank_autocorr):
        validity_score += 0.3
    if not np.isnan(fingerprint.sd_score):
        validity_score += 0.2

    return float(np.clip(0.5 * period_score + 0.3 * coverage_score + 0.2 * validity_score, 0.0, 1.0))


# =============================================================================
# 贝叶斯分类器
# =============================================================================

class BayesianFactorClassifier(AdaptiveFactorClassifier):
    """
    贝叶斯因子分类器
    
    在统计分类基础上，支持语义先验的贝叶斯融合。
    当语义与统计一致时提升置信度，冲突时标记为软分类。
    """
    
    def __init__(self, config: Optional[ClassificationConfig] = None):
        super().__init__(config)
        logger.info("BayesianFactorClassifier initialized")
    
    def classify_with_prior(self,
                           fingerprint: FactorFingerprint,
                           prior: Optional[SemanticPrior] = None,
                           data_sufficiency: Optional[float] = None
                           ) -> ClassificationResult:
        """
        支持语义先验的贝叶斯融合分类（共轭正态-正态后验）

        Parameters
        ----------
        fingerprint : FactorFingerprint
            因子指纹（统计证据）
        prior : SemanticPrior, optional
            语义先验
        data_sufficiency : float, optional
            调用方给出的数据充足度 [0, 1]；None 时由指纹自身推得

        Returns
        -------
        ClassificationResult
            后验派生的分类结果；confidence = 后验落在胜出类别域内的概率
        """
        # 无先验：退化为纯统计
        if prior is None or prior.prior_strength <= 0 or prior.expected_type is FactorType.UNKNOWN:
            return self.classify(fingerprint)

        # 数据无效（NaN）但语义先验存在：信任语义，且不得标为硬分类
        if np.isnan(fingerprint.ar1_median):
            return ClassificationResult(
                primary_type=prior.expected_type,
                primary_prob=prior.confidence,
                confidence=prior.confidence * 0.7,
                is_hard=False
            )

        if data_sufficiency is None:
            data_sufficiency = estimate_data_sufficiency(0, fingerprint)

        mu_n, sd_n = self._posterior_ar1(fingerprint, prior, data_sufficiency)
        probs = self._class_probabilities(mu_n, sd_n)

        ordered = sorted(
            [(FactorType.STATIC, probs['static']),
             (FactorType.MIXED, probs['mixed']),
             (FactorType.DYNAMIC, probs['dynamic'])],
            key=lambda x: x[1],
            reverse=True
        )
        primary_type, primary_prob = ordered[0]
        secondary_type, secondary_prob = ordered[1]

        # 与先验冲突时不得标为硬分类（INV-9）
        agrees_with_prior = (primary_type == prior.expected_type)

        return ClassificationResult(
            primary_type=primary_type,
            primary_prob=primary_prob,
            secondary_type=secondary_type,
            secondary_prob=secondary_prob,
            confidence=primary_prob,
            is_hard=bool(agrees_with_prior and primary_prob > 0.8)
        )

    def _posterior_ar1(self,
                       fingerprint: FactorFingerprint,
                       prior: SemanticPrior,
                       data_sufficiency: float
                       ) -> Tuple[float, float]:
        """AR(1) 的正态-正态共轭后验，返回 (后验均值, 后验标准差)。

        先验强度通过收窄先验标准差进入（strength=1 → 用表格原值，越小越弥散）；
        数据充足度通过放大观测噪声进入（充足度越低，观测越不可信）。
        """
        mu_p, sd_p = prior.to_ar1_prior()
        strength = max(float(prior.prior_strength), 1e-6)
        sigma_p = sd_p / strength
        sigma_x = self.config.ar1_obs_sigma / max(float(data_sufficiency), 0.05)

        prec_p = 1.0 / sigma_p ** 2
        prec_x = 1.0 / sigma_x ** 2
        kappa = prec_p + prec_x

        mu_n = (mu_p * prec_p + float(fingerprint.ar1_median) * prec_x) / kappa
        return float(mu_n), float(kappa ** -0.5)

    def _class_probabilities(self, mu: float, sd: float) -> Dict[str, float]:
        """后验 N(mu, sd^2) 落在三个类别判定域内的概率（三者之和恒为 1）。"""
        s_threshold = self.config.static_ar1_threshold
        d_threshold = self.config.dynamic_ar1_threshold
        p_static = float(stats.norm.sf(s_threshold, loc=mu, scale=sd))
        p_dynamic = float(stats.norm.cdf(d_threshold, loc=mu, scale=sd))
        p_mixed = max(0.0, 1.0 - p_static - p_dynamic)
        total = p_static + p_dynamic + p_mixed
        if total <= 0:
            return {'static': 1 / 3, 'mixed': 1 / 3, 'dynamic': 1 / 3}
        return {
            'static': p_static / total,
            'mixed': p_mixed / total,
            'dynamic': p_dynamic / total,
        }

# =============================================================================
# 冲突仲裁引擎
# =============================================================================

@dataclass
class ArbitratedResult(ClassificationResult):
    """仲裁结果，扩展 ClassificationResult 增加冲突信息"""
    conflict_reason: Optional[str] = None
    diagnosis: Optional[ConflictDiagnosis] = None


class ConflictArbitrator:
    """
    语义-统计冲突仲裁引擎
    
    当语义先验与统计结果不一致时，根据数据充足度进行仲裁。
    """
    
    def __init__(self):
        self.conflict_history: List[Dict] = []
        logger.info("ConflictArbitrator initialized")
    
    def arbitrate(self,
                  semantic_result: SemanticPrior,
                  statistical_result: ClassificationResult,
                  data_sufficiency: float
                  ) -> ArbitratedResult:
        """
        仲裁语义与统计的冲突
        
        Parameters
        ----------
        semantic_result : SemanticPrior
            语义先验
        statistical_result : ClassificationResult
            统计分类结果
        data_sufficiency : float
            数据充足度 [0, 1]
            
        Returns
        -------
        ArbitratedResult
            仲裁结果
        """
        # 情况A：一致 → 高置信度锁定
        if semantic_result.expected_type == statistical_result.primary_type:
            return self._high_confidence_lock(statistical_result)
        
        # 情况B：不一致 → 分阶段处理
        if data_sufficiency < 0.3:
            # 初始期：信任语义
            return self._semantic_override(
                semantic_result, statistical_result,
                reason="insufficient_data"
            )
        elif data_sufficiency < 0.7:
            # 观察期：降级到混合
            return self._fallback_to_mixed(
                semantic_result, statistical_result,
                reason="observation_period"
            )
        else:
            # 数据充足：触发人工审查
            return self._alert_human_review(
                semantic_result, statistical_result,
                reason="persistent_conflict"
            )
    
    def _high_confidence_lock(self,
                               statistical: ClassificationResult
                               ) -> ArbitratedResult:
        """高置信度锁定"""
        return ArbitratedResult(
            primary_type=statistical.primary_type,
            primary_prob=statistical.primary_prob,
            secondary_type=statistical.secondary_type,
            secondary_prob=statistical.secondary_prob,
            confidence=min(statistical.confidence * 1.1, 1.0),
            # 一致性锁定不能把软分类升级为硬分类：没有统计证据的冷启动
            # 即使语义自洽也仍是软结论（旧实现无条件 is_hard=True）
            is_hard=bool(statistical.is_hard),
            conflict_reason=None,
            diagnosis=None
        )
    
    def _semantic_override(self,
                           semantic: SemanticPrior,
                           statistical: ClassificationResult,
                           reason: str
                           ) -> ArbitratedResult:
        """语义覆盖（数据不足时）"""
        return ArbitratedResult(
            primary_type=semantic.expected_type,
            primary_prob=semantic.confidence,
            secondary_type=statistical.primary_type,
            secondary_prob=statistical.primary_prob,
            confidence=semantic.confidence * 0.7,
            is_hard=False,
            conflict_reason=reason,
            diagnosis=ConflictDiagnosis.DESCRIPTION_ERROR
        )
    
    def _fallback_to_mixed(self,
                           semantic: SemanticPrior,
                           statistical: ClassificationResult,
                           reason: str
                           ) -> ArbitratedResult:
        """降级到混合管道（观察期）"""
        return ArbitratedResult(
            primary_type=FactorType.MIXED,
            primary_prob=0.5,
            secondary_type=semantic.expected_type,
            secondary_prob=semantic.confidence * 0.3,
            confidence=0.5,
            is_hard=False,
            conflict_reason=reason,
            diagnosis=ConflictDiagnosis.STATISTICAL_NOISE
        )
    
    def _alert_human_review(self,
                            semantic: SemanticPrior,
                            statistical: ClassificationResult,
                            reason: str
                            ) -> ArbitratedResult:
        """触发人工审查（持续冲突）"""
        # 记录冲突
        self.conflict_history.append({
            'semantic_type': semantic.expected_type.value,
            'statistical_type': statistical.primary_type.value,
            'reason': reason
        })
        
        # 数据充足时信任统计，但标记需要审查
        return ArbitratedResult(
            primary_type=statistical.primary_type,
            primary_prob=statistical.primary_prob,
            secondary_type=semantic.expected_type,
            secondary_prob=semantic.confidence,
            confidence=statistical.confidence * 0.6,
            is_hard=False,
            conflict_reason=f"{reason}:human_review",
            diagnosis=ConflictDiagnosis.HUMAN_REVIEW
        )


# =============================================================================
# 端到端融合接口
# =============================================================================

class SemanticStatisticalFusion:
    """
    语义-统计端到端融合接口
    
    整合语义分析、统计指纹、贝叶斯分类和冲突仲裁的完整流程。
    
    Usage:
        fusion = SemanticStatisticalFusion()
        result = fusion.classify(
            description="市盈率因子",
            fingerprint=fp,
            data_months=36
        )
    """
    
    def __init__(self):
        self.semantic_analyzer = FactorSemanticUnderstanding()
        self.classifier = BayesianFactorClassifier()
        self.arbitrator = ConflictArbitrator()
        logger.info("SemanticStatisticalFusion initialized")
    
    def classify(self,
                 description: str,
                 fingerprint: FactorFingerprint,
                 data_months: int = 0
                 ) -> ArbitratedResult:
        """
        融合分类
        
        Parameters
        ----------
        description : str
            因子构造描述
        fingerprint : FactorFingerprint
            因子指纹
        data_months : int
            数据历史月数
            
        Returns
        -------
        ArbitratedResult
            融合分类结果
        """
        # Step 1: 语义先验
        semantic_prior = SemanticPrior.from_description(
            description, self.semantic_analyzer
        )
        logger.info(f"Semantic analysis: {semantic_prior.expected_type.value}, "
                   f"confidence={semantic_prior.confidence:.2f}")

        # Step 2: 数据充足度（全仓单点计算后透传）
        data_sufficiency = self._compute_data_sufficiency(data_months, fingerprint)

        # Step 3: 唯一数值融合点 —— 共轭后验
        fused = self.classifier.classify_with_prior(
            fingerprint, semantic_prior, data_sufficiency
        )
        logger.info(f"Fused classification: {fused.primary_type.value}, "
                   f"confidence={fused.confidence:.2f}")

        # Step 4: 后验仍与先验冲突时，交规则仲裁降级
        if (semantic_prior.expected_type is not FactorType.UNKNOWN
                and fused.primary_type != semantic_prior.expected_type):
            return self.arbitrator.arbitrate(semantic_prior, fused, data_sufficiency)

        return ArbitratedResult(
            primary_type=fused.primary_type,
            primary_prob=fused.primary_prob,
            secondary_type=fused.secondary_type,
            secondary_prob=fused.secondary_prob,
            confidence=fused.confidence,
            is_hard=fused.is_hard,
            conflict_reason=None,
            diagnosis=None,
        )

    def classify_batch(self,
                       descriptions: Dict[str, str],
                       fingerprints: Dict[str, FactorFingerprint],
                       data_months: Dict[str, int] = None
                       ) -> Dict[str, ArbitratedResult]:
        """
        批量融合分类
        
        Parameters
        ----------
        descriptions : Dict[str, str]
            因子名字到描述的映射
        fingerprints : Dict[str, FactorFingerprint]
            因子名字到指纹的映射
        data_months : Dict[str, int], optional
            因子名字到数据月数的映射
            
        Returns
        -------
        Dict[str, ArbitratedResult]
            融合分类结果
        """
        results = {}
        for name in descriptions:
            if name not in fingerprints:
                logger.warning(
                    f"因子 {name} 缺少指纹，按冷启动处理（仅语义证据，结论不标硬分类）")
            fp = fingerprints.get(name, FactorFingerprint())
            months = data_months.get(name, 0) if data_months else 0
            results[name] = self.classify(descriptions[name], fp, months)
        return results
    
    def _compute_data_sufficiency(self,
                                   data_months: int,
                                   fingerprint: FactorFingerprint
                                   ) -> float:
        """数据充足度（委托 estimate_data_sufficiency，全仓单点定义）"""
        return estimate_data_sufficiency(data_months, fingerprint)
