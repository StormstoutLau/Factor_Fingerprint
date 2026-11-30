# -*- coding: utf-8 -*-
"""指纹层 golden 测试（评审 R-02 / R-05 / OCR#5，不变式 INV-2/3/4/10）

确定性断言：全部使用固定 seed 或解析构造的数据，不依赖随机漂移。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.fingerprint import (  # noqa: E402
    FactorFingerprint,
    FactorFingerprinter,
    FingerprintConfig,
)


def _fingerprinter(**cfg):
    return FactorFingerprinter(FingerprintConfig(**cfg))


# --------------------------------------------------------------------------
# INV-2 / R-02：complexity_need 不得被 NaN 的 JS 项清零
# --------------------------------------------------------------------------

def test_complexity_need_ignores_nan_js():
    f = _fingerprinter()
    with_js = f._derive_complexity_need(skew_std=3.0, kurt_std=6.0, js_mean=0.25)
    without_js = f._derive_complexity_need(skew_std=3.0, kurt_std=6.0, js_mean=np.nan)
    # js=0.25 时 js 项贡献 0.2 * clip(0.25/0.5) = 0.1
    assert without_js == pytest.approx(with_js - 0.1, abs=1e-12)
    assert without_js > 0.0


def test_complexity_need_nan_js_not_zeroed():
    f = _fingerprinter()
    value = f._derive_complexity_need(skew_std=3.0, kurt_std=6.0, js_mean=np.nan)
    assert value == pytest.approx(0.8, abs=1e-12)


def test_complexity_need_nan_skew_kurt_returns_nan():
    f = _fingerprinter()
    assert np.isnan(f._derive_complexity_need(np.nan, 1.0, 0.1))
    assert np.isnan(f._derive_complexity_need(1.0, np.nan, 0.1))


def test_complexity_need_bounded_unit_interval():
    f = _fingerprinter()
    for skew in (0.0, 1.0, 100.0):
        for kurt in (0.0, 5.0, 100.0):
            for js in (np.nan, 0.0, 0.5, 10.0):
                v = f._derive_complexity_need(skew, kurt, js)
                assert 0.0 <= v <= 1.0


# --------------------------------------------------------------------------
# INV-3 / R-05a：半衰期 = 权重减半所需期数（pandas ewm 口径 α = 1-exp(-ln2/halflife)）
# --------------------------------------------------------------------------

@pytest.mark.parametrize("halflife", [1, 6, 12, 36])
def test_exponential_weights_half_life(halflife):
    f = _fingerprinter(decay_halflife=halflife)
    n = halflife * 4 + 1
    w = f._exponential_weights(n)
    ratio = w[-1] / w[-1 - halflife]
    assert ratio == pytest.approx(2.0, rel=1e-12)


def test_exponential_weights_monotone_and_normalized():
    f = _fingerprinter()
    w = f._exponential_weights(30)
    assert w.sum() == pytest.approx(1.0)
    assert np.all(np.diff(w) >= 0)


def test_exponential_weights_empty():
    f = _fingerprinter()
    assert f._exponential_weights(0).shape == (1,)


# --------------------------------------------------------------------------
# OCR 复审#11：非正半衰期会静默反转衰减方向，须在构造期就拒绝
# --------------------------------------------------------------------------

@pytest.mark.parametrize("halflife", [0, -5])
def test_nonpositive_halflife_rejected(halflife):
    with pytest.raises(ValueError):
        FingerprintConfig(decay_halflife=halflife)


def test_nonpositive_min_window_rejected():
    with pytest.raises(ValueError):
        FingerprintConfig(min_window=0)


# --------------------------------------------------------------------------
# OCR 复审#2：类 docstring 的 Usage 必须能照抄运行
# --------------------------------------------------------------------------

def test_class_docstring_usage_matches_constructor():
    """`FactorFingerprinter(min_window=...)` 曾直接 TypeError——
    构造器只接受一个 FingerprintConfig。"""
    with pytest.raises(TypeError):
        FactorFingerprinter(min_window=24, decay_halflife=12)
    # 文档给出的形态必须可用
    FactorFingerprinter(FingerprintConfig(min_window=24, decay_halflife=12))


# --------------------------------------------------------------------------
# INV-4 / R-05b：AR(1) 回归对必须在时间上相邻
# --------------------------------------------------------------------------

def _ar_process(n_periods, n_stocks, phi, seed=7):
    rng = np.random.default_rng(seed)
    out = np.zeros((n_periods, n_stocks))
    for t in range(1, n_periods):
        out[t] = phi * out[t - 1] + rng.normal(0, 1, n_stocks)
    return out


def test_ar1_no_adjacent_pairs_returns_nan():
    """只有偶数期有值时不存在任何时间相邻的对，
    正确实现必须返回 NaN，而不是把 lag-2 对当作 lag-1 拟合出 ~phi^2。"""
    phi = 0.9
    data = _ar_process(60, 14, phi)
    panel = pd.DataFrame(data, index=pd.RangeIndex(60), columns=[f"s{i}" for i in range(14)])
    panel.iloc[1::2] = np.nan
    f = _fingerprinter(min_obs_per_stock=12)
    assert np.isnan(f._compute_ar1_median(panel))


def test_ar1_dense_panel_recovers_phi():
    phi = 0.9
    panel = pd.DataFrame(_ar_process(200, 14, phi), columns=[f"s{i}" for i in range(14)])
    f = _fingerprinter(min_obs_per_stock=12)
    # OLS 的 AR(1) 估计存在已知小样本向下偏差，200 期下偏差量级 ~0.02
    assert f._compute_ar1_median(panel) == pytest.approx(phi, abs=0.05)


def test_ar1_gap_pairs_excluded_from_regression():
    """跨缺口对不得进入回归：构造 t0,t1,t2 有效 + t4 有效（t3 缺失）的序列，
    真 lag-1 对给出 phi=1，跨缺口对会把斜率抬到 ~30。"""
    panel = pd.DataFrame(np.nan, index=pd.RangeIndex(5), columns=[f"s{i}" for i in range(12)])
    for col in panel.columns:
        panel.loc[0, col] = 0.0
        panel.loc[1, col] = 1.0
        panel.loc[2, col] = 2.0
        panel.loc[4, col] = 100.0
    f = _fingerprinter(min_obs_per_stock=2, min_stocks=10)
    assert f._compute_ar1_median(panel) == pytest.approx(1.0, abs=1e-9)


# --------------------------------------------------------------------------
# O-H2：退化（恒定）截面不得产生 numpy 运行时警告
# --------------------------------------------------------------------------

@pytest.mark.filterwarnings("error::RuntimeWarning")
def test_degenerate_cross_section_no_warning():
    panel = pd.DataFrame(np.full((30, 15), 0.5), columns=[f"s{i}" for i in range(15)])
    fp = _fingerprinter().extract_fingerprint(panel)
    assert np.isnan(fp.js_divergence_mean)


# --------------------------------------------------------------------------
# INV-10 / n_periods
# --------------------------------------------------------------------------

def test_fingerprint_field_order_stable():
    fields = list(FactorFingerprint._fields)
    assert fields[:13] == [
        'ar1_median', 'rank_autocorr', 'vol_clustering_pvalue', 'half_life',
        'level_diff_ic_ratio', 'skewness_std', 'kurtosis_std', 'js_divergence_mean',
        'missing_cv', 'coverage_ratio', 'sd_score', 'complexity_need', 'snr_estimate',
    ]
    assert fields[-1] == 'n_periods'


def test_n_periods_recorded_from_panel_shape():
    panel = pd.DataFrame(_ar_process(30, 12, 0.8), columns=[f"s{i}" for i in range(12)])
    fp = _fingerprinter().extract_fingerprint(panel)
    assert fp.n_periods == 30


def test_n_periods_zero_for_too_short_panel():
    panel = pd.DataFrame(_ar_process(5, 12, 0.8), columns=[f"s{i}" for i in range(12)])
    fp = _fingerprinter().extract_fingerprint(panel)
    assert fp.n_periods == 0


def test_short_panel_returns_empty_fingerprint():
    panel = pd.DataFrame(np.zeros((3, 5)), columns=[f"s{i}" for i in range(5)])
    fp = _fingerprinter().extract_fingerprint(panel)
    assert np.isnan(fp.ar1_median)


def test_empty_panel_does_not_raise():
    fp = _fingerprinter().extract_fingerprint(pd.DataFrame())
    assert np.isnan(fp.ar1_median)


def test_all_nan_column_excluded_from_median():
    panel = pd.DataFrame(_ar_process(40, 14, 0.9), columns=[f"s{i}" for i in range(14)])
    panel['s0'] = np.nan
    f = _fingerprinter(min_obs_per_stock=12)
    assert not np.isnan(f._compute_ar1_median(panel))


def test_extract_is_idempotent():
    panel = pd.DataFrame(_ar_process(40, 14, 0.9), columns=[f"s{i}" for i in range(14)])
    f = _fingerprinter()
    assert f.extract_fingerprint(panel) == f.extract_fingerprint(panel)
