# -*- coding: utf-8 -*-
"""迁移监测测试（OCR#24 全 NaN 距离、#20 死配置）"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.fingerprint import FactorFingerprint  # noqa: E402
from Factor_Fingerprint.core.monitor import (  # noqa: E402
    FactorFingerprintMonitor,
    MonitorConfig,
)


def test_all_nan_is_incomparable():
    """两个全 NaN 指纹的距离必须是 NaN（不可比），而非 0.0「无漂移」——
    后者恰好在数据最不足时压制迁移告警（OCR#24）。"""
    m = FactorFingerprintMonitor(MonitorConfig())
    d = m._compute_fingerprint_distance(FactorFingerprint(), FactorFingerprint())
    assert np.isnan(d)


def test_identical_real_fingerprints_distance_zero():
    m = FactorFingerprintMonitor(MonitorConfig())
    fp = FactorFingerprint(ar1_median=0.8, rank_autocorr=0.7, skewness_std=0.2, kurtosis_std=1.0)
    assert m._compute_fingerprint_distance(fp, fp) == pytest.approx(0.0)


def test_partial_nan_uses_available_pairs():
    m = FactorFingerprintMonitor(MonitorConfig())
    fp1 = FactorFingerprint(ar1_median=0.8, rank_autocorr=np.nan, skewness_std=0.2, kurtosis_std=1.0)
    fp2 = FactorFingerprint(ar1_median=0.5, rank_autocorr=np.nan, skewness_std=0.2, kurtosis_std=1.0)
    d = m._compute_fingerprint_distance(fp1, fp2)
    assert np.isfinite(d) and d > 0


def test_migration_consecutive_removed():
    """死配置：声明后全仓零读取（OCR#20）。"""
    with pytest.raises(TypeError):
        MonitorConfig(migration_consecutive=5)
