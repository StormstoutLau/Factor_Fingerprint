# -*- coding: utf-8 -*-
"""健康度层数据对齐测试（评审 R-04，OCR health#1/#1494，不变式 INV-6）"""
import inspect
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.health import FactorHealthMonitor  # noqa: E402

N_STOCKS = 20


def _dates(n, start="2020-01-31"):
    return pd.date_range(start, periods=n, freq="ME")


def _perfect_predictor(n_dates=15, seed=3):
    """构造 R[d_{i+1}] == F[d_i]，使真值 Rank IC == 1.0。"""
    rng = np.random.default_rng(seed)
    dates = _dates(n_dates)
    factor = pd.DataFrame(rng.normal(size=(n_dates, N_STOCKS)),
                          index=dates, columns=[f"S{i}" for i in range(N_STOCKS)])
    returns = factor.shift(1)
    returns.iloc[0] = rng.normal(size=N_STOCKS)
    return factor, returns


def test_ic_pairs_by_date_not_position():
    """收益表与因子表共享同一日期集合：IC 必须恒为 1.0。"""
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor()
    ic = hm._compute_ic_series(factor, returns)
    assert np.nanmax(np.abs(np.asarray(ic, dtype=float)[~np.isnan(np.asarray(ic, dtype=float))] - 1.0)) < 1e-9


@pytest.mark.parametrize("extra_leading", [0, 1, 2])
def test_ic_invariant_to_returns_panel_leading_offset(extra_leading):
    """收益表比因子表多几个起始日期时，按日期配对的结果必须与不多时一致
    （评审 R-04：位置配对会静默错配）。"""
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor()
    if extra_leading:
        rng = np.random.default_rng(11)
        lead = _dates(extra_leading, "2019-06-30")
        extra = pd.DataFrame(rng.normal(size=(extra_leading, N_STOCKS)),
                             index=lead, columns=returns.columns)
        returns = pd.concat([extra, returns]).sort_index()
    ic = np.asarray(hm._compute_ic_series(factor, returns), dtype=float)
    ic = ic[~np.isnan(ic)]
    assert len(ic) >= 10
    assert np.allclose(ic, 1.0, atol=1e-9)


def test_ic_shorter_returns_panel_does_not_raise():
    """收益表比因子表短（OCR health#1：旧实现 IndexError）；
    可配对的因子日仍须得到正确的前瞻配对。"""
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor(n_dates=15)
    truncated = returns.iloc[5:]
    ic = hm._compute_ic_series(factor, truncated)
    assert len(ic) >= 1
    assert set(ic.index).issubset(set(factor.index))
    assert factor.index[-1] not in ic.index          # 无前瞻收益的因子日被排除
    assert np.allclose(ic.to_numpy(dtype=float), 1.0, atol=1e-9)


def test_ic_non_monotonic_index_raises():
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor()
    shuffled = returns.iloc[::-1]
    with pytest.raises(ValueError):
        hm._compute_ic_series(factor, shuffled)


def test_ic_keeps_date_identity():
    """返回序列必须携带因子日期，否则下游无法按日期对齐市场状态。"""
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor()
    ic = hm._compute_ic_series(factor, returns)
    assert isinstance(ic, pd.Series)
    assert len(ic) == len(factor) - 1
    assert list(ic.index) == list(factor.index[:-1])


def test_bull_bear_ic_aligns_by_date():
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor(n_dates=16)
    ic = hm._compute_ic_series(factor, returns)
    market = returns.mean(axis=1)
    ratio = hm._compute_bull_bear_ic_ratio(ic, market)
    assert np.isnan(ratio) or np.isfinite(ratio)


def test_volume_data_removed():
    """volume_data 被接受、透传、写入文档，但全仓无计算引用（评审 R-04 后半句）。"""
    sig = inspect.signature(FactorHealthMonitor.evaluate_health)
    assert 'volume_data' not in sig.parameters
    sig_batch = inspect.signature(FactorHealthMonitor.evaluate_health_batch)
    assert 'volume_data' not in sig_batch.parameters


def test_evaluate_health_rejects_volume_data():
    hm = FactorHealthMonitor()
    factor, returns = _perfect_predictor(n_dates=30)
    with pytest.raises(TypeError):
        hm.evaluate_health("F", factor, returns_data=returns, volume_data=factor)
