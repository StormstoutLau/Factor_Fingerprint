# -*- coding: utf-8 -*-
"""贝叶斯融合层测试（评审 R-06，OCR#9/#30/#31/#32，不变式 INV-7/9）

后验数学按 Murphy (2007) §2.2 式 (19)(20) 的 n=1 形态手算复核。
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.classifier import ClassificationConfig  # noqa: E402
from Factor_Fingerprint.core.fingerprint import FactorFingerprint, FactorType  # noqa: E402
from Factor_Fingerprint.core.semantic_fusion import (  # noqa: E402
    BayesianFactorClassifier,
    SemanticPrior,
    SemanticStatisticalFusion,
)


# --------------------------------------------------------------------------
# 共轭后验的数学正确性
# --------------------------------------------------------------------------

def test_posterior_matches_hand_computed():
    """先验 N(0.85, 0.10) 强度 0.8、观测 x=0.82 σ_obs=0.03、充足度 1.0：
    σ_p=0.125 → prec_p=64 ；σ_x=0.03 → prec_x=1111.1111
    κ=1175.1111 → µ_n=0.8216338 ，σ_n=0.0291716
    """
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.82)
    prior = SemanticPrior(expected_type=FactorType.STATIC, prior_strength=0.8)
    mu_n, sd_n = clf._posterior_ar1(fp, prior, data_sufficiency=1.0)
    assert mu_n == pytest.approx(0.8216338, abs=1e-6)
    assert sd_n == pytest.approx(0.0291716, abs=1e-6)


def test_posterior_precision_is_additive():
    """Murphy 式 (19)：后验精度 = 先验精度 + 观测精度。"""
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.82)
    prior = SemanticPrior(expected_type=FactorType.STATIC, prior_strength=0.8)
    _, sd_n = clf._posterior_ar1(fp, prior, data_sufficiency=1.0)
    prec_p = 1.0 / (0.10 / 0.8) ** 2
    prec_x = 1.0 / 0.03 ** 2
    assert 1.0 / sd_n ** 2 == pytest.approx(prec_p + prec_x, rel=1e-9)


def test_weak_prior_leans_on_data():
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.85)
    strong = SemanticPrior(expected_type=FactorType.DYNAMIC, prior_strength=1.0)
    weak = SemanticPrior(expected_type=FactorType.DYNAMIC, prior_strength=0.1)
    mu_strong, _ = clf._posterior_ar1(fp, strong, 1.0)
    mu_weak, _ = clf._posterior_ar1(fp, weak, 1.0)
    assert mu_weak > mu_strong          # 先验越弱，后验越靠近观测


def test_low_sufficiency_leans_on_prior():
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.85)
    prior = SemanticPrior(expected_type=FactorType.DYNAMIC, prior_strength=0.6)
    mu_rich, _ = clf._posterior_ar1(fp, prior, 1.0)
    mu_poor, _ = clf._posterior_ar1(fp, prior, 0.1)
    assert mu_poor < mu_rich            # 数据越薄，先验越主导


def test_zero_sufficiency_does_not_divide_by_zero():
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.85)
    prior = SemanticPrior(expected_type=FactorType.DYNAMIC, prior_strength=0.6)
    mu, sd = clf._posterior_ar1(fp, prior, 0.0)
    assert np.isfinite(mu) and np.isfinite(sd) and sd > 0


# --------------------------------------------------------------------------
# 数据充足度：必须基于期数与截面覆盖率（评审 R-06 后半句）
# --------------------------------------------------------------------------

def test_sufficiency_uses_periods_and_coverage():
    fusion = SemanticStatisticalFusion()
    rich = FactorFingerprint(ar1_median=0.8, coverage_ratio=0.95, n_periods=48)
    poor = FactorFingerprint(ar1_median=0.8, coverage_ratio=0.30, n_periods=6)
    assert fusion._compute_data_sufficiency(0, rich) > fusion._compute_data_sufficiency(0, poor)


def test_sufficiency_full_when_data_abundant():
    fusion = SemanticStatisticalFusion()
    fp = FactorFingerprint(ar1_median=0.8, rank_autocorr=0.7, sd_score=0.6,
                           coverage_ratio=1.0, n_periods=60)
    assert fusion._compute_data_sufficiency(36, fp) == pytest.approx(1.0, abs=1e-9)


def test_sufficiency_zero_without_statistic():
    fusion = SemanticStatisticalFusion()
    assert fusion._compute_data_sufficiency(0, FactorFingerprint()) == 0.0


def test_estimate_data_weight_removed():
    """旧 `_estimate_data_weight` 是「AR(1) 到阈值距离」，与期数无关（评审 R-06）。"""
    assert not hasattr(BayesianFactorClassifier, '_estimate_data_weight')


# --------------------------------------------------------------------------
# INV-7：单一融合点，不得二次 boost
# --------------------------------------------------------------------------

def test_no_double_fusion_boost():
    fusion = SemanticStatisticalFusion()
    fp = FactorFingerprint(ar1_median=0.82)
    prior = SemanticPrior.from_description("市盈率因子，基于最新财报数据")
    sufficiency = fusion._compute_data_sufficiency(36, fp)
    fused = fusion.classifier.classify_with_prior(fp, prior, sufficiency)
    result = fusion.classify("市盈率因子，基于最新财报数据", fp, data_months=36)
    assert result.primary_type == fused.primary_type
    assert result.confidence == pytest.approx(fused.confidence, rel=1e-12)


def test_lock_does_not_force_is_hard():
    """OCR#32：`_high_confidence_lock` 曾无条件 is_hard=True。"""
    from Factor_Fingerprint.core.classifier import ClassificationResult
    fusion = SemanticStatisticalFusion()
    soft = ClassificationResult(primary_type=FactorType.STATIC, primary_prob=0.5,
                                confidence=0.2, is_hard=False)
    locked = fusion.arbitrator._high_confidence_lock(soft)
    assert locked.is_hard is False


# --------------------------------------------------------------------------
# 退化路径
# --------------------------------------------------------------------------

def test_prior_strength_zero_degrades_to_statistical():
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.85)
    prior = SemanticPrior(expected_type=FactorType.DYNAMIC, prior_strength=0.0)
    assert clf.classify_with_prior(fp, prior) == clf.classify(fp)


@pytest.mark.parametrize("sigma", [0.02, 0.03, 0.05])
def test_primary_type_stable_under_sigma_obs(sigma):
    """派生需求 `ar1_obs_sigma` 的敏感性：合理区间内不改变分类结论。"""
    clf = BayesianFactorClassifier(ClassificationConfig(ar1_obs_sigma=sigma))
    fp = FactorFingerprint(ar1_median=0.82)
    prior = SemanticPrior(expected_type=FactorType.STATIC, prior_strength=0.8)
    assert clf.classify_with_prior(fp, prior, 1.0).primary_type is FactorType.STATIC


def test_confidence_is_posterior_class_probability():
    clf = BayesianFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.82)
    prior = SemanticPrior(expected_type=FactorType.STATIC, prior_strength=0.8)
    r = clf.classify_with_prior(fp, prior, 1.0)
    assert 0.0 <= r.confidence <= 1.0
    assert r.primary_prob == pytest.approx(r.confidence, rel=1e-12)


# --------------------------------------------------------------------------
# OCR#30：STABILITY_TO_TYPE 与 inferred_factor_type 未接线
# --------------------------------------------------------------------------

def test_prior_uses_inferred_stability():
    from Factor_Fingerprint.core.semantic import ExtractedRule
    rule = ExtractedRule()
    rule.category = None
    rule.inferred_factor_type = 'static'
    rule.category_confidence = 0.6
    rule.overall_confidence = 0.5
    prior = SemanticPrior.from_extracted_rule(rule)
    assert prior.expected_type is FactorType.STATIC


def test_stability_to_type_is_referenced():
    assert SemanticPrior.STABILITY_TO_TYPE is not None


# --------------------------------------------------------------------------
# OCR#34：classify_batch 静默补默认指纹
# --------------------------------------------------------------------------

def test_missing_fingerprint_warns(caplog):
    fusion = SemanticStatisticalFusion()
    with caplog.at_level("WARNING"):
        fusion.classify_batch({'A': '市盈率因子'}, {}, {})
    assert any('A' in rec.message for rec in caplog.records)
