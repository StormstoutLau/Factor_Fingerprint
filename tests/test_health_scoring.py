# -*- coding: utf-8 -*-
"""健康度评分口径测试（P-002：U-19 诊断量分区与 p 值判向、U-21 无 ±inf）"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.health import (  # noqa: E402
    FactorHealthMonitor, HealthConfig, SCORING_METRICS, DIAGNOSTIC_METRICS,
)


def _panel(n_dates=30, n_stocks=25, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2019-01-31", periods=n_dates, freq="ME")
    cols = [f"S{i}" for i in range(n_stocks)]
    return (pd.DataFrame(rng.normal(size=(n_dates, n_stocks)), index=idx, columns=cols),
            pd.DataFrame(rng.normal(size=(n_dates, n_stocks)) * 0.02, index=idx, columns=cols))


# --------------------------------------------------------------------------
# U-19：评分 / 诊断 显式分区
# --------------------------------------------------------------------------

def test_partition_disjoint():
    assert not (SCORING_METRICS & DIAGNOSTIC_METRICS), SCORING_METRICS & DIAGNOSTIC_METRICS


def test_partition_covers_all_produced_metrics():
    """每个维度实际产出的 metrics 键，必须要么参与评分、要么被显式标为诊断量。"""
    hm = FactorHealthMonitor(HealthConfig())
    fac, ret = _panel()
    mcap = fac.abs() * 1e10
    produced = {}
    for dim, (fn, args) in {
        'crowding': (hm._evaluate_crowding, (fac, ret)),
        'capacity': (hm._evaluate_capacity, (fac, mcap)),
        'decay': (hm._evaluate_decay, (fac, ret)),
        'regime': (hm._evaluate_regime, (fac, ret)),
    }.items():
        _, metrics, _ = fn(*args)
        produced[dim] = set(metrics)
        orphans = set(metrics) - SCORING_METRICS - DIAGNOSTIC_METRICS
        assert not orphans, f"{dim} 存在既不进分又未标注的孤儿指标: {sorted(orphans)}"
    assert produced, "未产出任何 metrics"


def test_scoring_metrics_are_actually_read():
    """声明参与评分的键必须真的被对应评分函数读取（防声明漂移）。"""
    hm = FactorHealthMonitor(HealthConfig())
    import inspect
    readers = {
        'crowding': hm._crowding_score,
        'capacity': hm._capacity_score,
        'decay': hm._decay_score,
        'regime': hm._regime_score,
    }
    src = "\n".join(inspect.getsource(f) for f in readers.values())
    for key in SCORING_METRICS:
        assert key in src, f"{key} 声明参与评分但无评分函数读取它"


# --------------------------------------------------------------------------
# U-19：双侧 p 值判向
# --------------------------------------------------------------------------

def test_improving_factor_not_penalized():
    """IC 显著**改善**（tau > 0 且 p 很小）不得被衰减维度惩罚。"""
    hm = FactorHealthMonitor(HealthConfig())
    improving = hm._decay_score({'mk_trend_pvalue': 0.001, 'mk_tau': 0.8})
    deteriorating = hm._decay_score({'mk_trend_pvalue': 0.001, 'mk_tau': -0.8})
    assert improving == pytest.approx(100.0)
    assert improving > deteriorating + 50


def test_insignificant_trend_is_neutral():
    hm = FactorHealthMonitor(HealthConfig())
    score = hm._decay_score({'mk_trend_pvalue': 0.9, 'mk_tau': -0.05})
    assert 0.0 <= score <= 100.0


def test_decay_score_without_tau_falls_back():
    """tau 不可得时退回旧口径，不得抛异常。"""
    hm = FactorHealthMonitor(HealthConfig())
    assert hm._decay_score({'mk_trend_pvalue': 0.001}) == pytest.approx(0.1, abs=1e-6)


# --------------------------------------------------------------------------
# U-21：比率函数不得返回 ±inf
# --------------------------------------------------------------------------

def test_long_short_decay_never_infinite():
    hm = FactorHealthMonitor(HealthConfig())
    fac, ret = _panel()
    assert np.isfinite(hm._compute_long_short_decay(fac, ret)) or \
        np.isnan(hm._compute_long_short_decay(fac, ret))
    # 恒定因子使多空价差趋零 → 分母趋零 → 必须 NaN 而非 ±inf
    const = fac.copy()
    const[:] = 1.0
    value = hm._compute_long_short_decay(const, ret)
    assert not np.isinf(value), f"返回 {value}，±inf 会穿过阈值判定造成假告警"


def test_bull_bear_ratio_never_infinite():
    hm = FactorHealthMonitor(HealthConfig())
    dates = pd.date_range("2020-01-31", periods=12, freq="ME")
    ic = pd.Series([0.05] * 6 + [0.0] * 6, index=dates)
    mkt = pd.Series([0.01] * 6 + [-0.01] * 6, index=dates)
    value = hm._compute_bull_bear_ic_ratio(ic, mkt)
    assert not np.isinf(value), f"返回 {value}"


def test_no_infinite_metric_in_full_report():
    """端到端：对抗性输入下报告内不得出现 ±inf（调用方只 guard isnan）。"""
    hm = FactorHealthMonitor(HealthConfig())
    fac, ret = _panel(n_dates=40, seed=5)
    const = fac.copy()
    const[:] = 0.3
    for name, f, r in [("normal", fac, ret), ("constant", const, ret), ("zero_ret", fac, ret * 0)]:
        report = hm.evaluate_health(name, f, returns_data=r, market_cap_data=fac.abs() * 1e10)
        for group in (report.crowding_metrics, report.efficacy_metrics,
                      report.capacity_metrics, report.decay_metrics, report.regime_metrics):
            for k, v in (group or {}).items():
                assert not np.isinf(v), f"{name}/{k} = {v}"


# --------------------------------------------------------------------------
# U-10：融合层复用实例 analyzer
# --------------------------------------------------------------------------

def test_fusion_reuses_analyzer_instance():
    """`semantic_analyzer` 曾建而未用：每次 from_description 都重建整套语义栈。"""
    from Factor_Fingerprint.core import semantic_fusion as sf

    calls = []
    real_cls = sf.FactorSemanticUnderstanding

    class CountingAnalyzer(real_cls):
        def __init__(self):
            calls.append(1)
            super().__init__()

    sf.FactorSemanticUnderstanding = CountingAnalyzer
    try:
        fusion = sf.SemanticStatisticalFusion()
        built_at_init = len(calls)
        fp = sf.FactorFingerprint(ar1_median=0.82)
        for desc in ["市盈率因子", "市净率因子", "ROE 因子"]:
            fusion.classify(desc, fp, data_months=24)
        assert len(calls) == built_at_init, "classify 期间重建了语义分析器"
    finally:
        sf.FactorSemanticUnderstanding = real_cls


def test_from_description_accepts_reusable_analyzer():
    from Factor_Fingerprint.core.semantic_fusion import SemanticPrior
    from Factor_Fingerprint.core.semantic import FactorSemanticUnderstanding
    analyzer = FactorSemanticUnderstanding()
    prior = SemanticPrior.from_description("市盈率因子", analyzer)
    assert prior.expected_type is not None
