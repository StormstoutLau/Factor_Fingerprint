# -*- coding: utf-8 -*-
"""分类器契约测试（评审 R-03，OCR#14/#15/#16，不变式 INV-5/8/9）"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.classifier import (  # noqa: E402
    AdaptiveFactorClassifier,
    ClassificationConfig,
    ClassificationResult,
)
from Factor_Fingerprint.core.fingerprint import FactorFingerprint, FactorType  # noqa: E402

SUMMARY_COLUMNS = {
    'total_factors', 'static_count', 'dynamic_count', 'mixed_count',
    'unknown_count', 'hard_count', 'avg_confidence',
}


# --------------------------------------------------------------------------
# INV-5 / R-03：get_summary 必须消费 get_classification_summary 的真实列
# --------------------------------------------------------------------------

def test_get_summary_consumes_real_columns():
    c = AdaptiveFactorClassifier()
    fps = {
        'high': FactorFingerprint(ar1_median=0.95),
        'low': FactorFingerprint(ar1_median=0.10),
        'mid': FactorFingerprint(ar1_median=0.60),
        'nan': FactorFingerprint(ar1_median=np.nan),
    }
    table = c.get_classification_summary(c.batch_classify(fps))
    summary = c.get_summary(table)
    assert set(summary) == SUMMARY_COLUMNS
    assert summary['total_factors'] == 4
    assert summary['static_count'] == 1
    assert summary['dynamic_count'] == 1
    assert summary['unknown_count'] == 1


def test_get_summary_empty_table():
    c = AdaptiveFactorClassifier()
    summary = c.get_summary(pd.DataFrame(
        columns=['factor_name', 'primary_type', 'primary_prob', 'secondary_type',
                 'secondary_prob', 'confidence', 'is_hard']))
    assert summary['total_factors'] == 0
    assert summary['static_count'] == 0
    assert np.isnan(summary['avg_confidence'])


def test_classification_summary_has_no_phantom_columns():
    """get_classification_summary 不得声称产出 hard_class / is_boundary / ar1_median，
    因为 ClassificationResult 里没有这些信息源。"""
    c = AdaptiveFactorClassifier()
    table = c.get_classification_summary({'a': c.classify(FactorFingerprint(ar1_median=0.9))})
    assert 'hard_class' not in table.columns
    assert 'is_boundary' not in table.columns
    assert 'ar1_median' not in table.columns


def test_classify_docstring_matches_return_type():
    """类 docstring 的用法示例必须是 dataclass 属性访问（评审 R-03 后半句）。"""
    doc = AdaptiveFactorClassifier.__doc__ or ''
    assert "classification['hard_class']" not in doc
    assert 'primary_type' in doc


# --------------------------------------------------------------------------
# INV-9 / OCR#14：UNKNOWN 不得标为 hard
# --------------------------------------------------------------------------

def test_unknown_is_not_hard():
    c = AdaptiveFactorClassifier()
    r = c.classify(FactorFingerprint(ar1_median=np.nan))
    assert r.primary_type is FactorType.UNKNOWN
    assert r.is_hard is False
    assert r.confidence == 0.0


# --------------------------------------------------------------------------
# INV-8 / OCR#15：confidence 必须描述 primary_type，而非另一个类别
# --------------------------------------------------------------------------

def test_confidence_describes_primary():
    """低陡峭度下 hard_class 与 soft argmax 会分叉：
    修复前 ar1=0.60 得到 primary=STATIC / confidence=1.0 / is_hard=True。"""
    c = AdaptiveFactorClassifier(ClassificationConfig(sigmoid_steepness=0.5))
    r = c.classify(FactorFingerprint(ar1_median=0.60))
    assert r.confidence <= 0.6          # 三类别近似均分，不该出现 1.0
    assert r.is_hard is False


def test_confidence_equals_primary_prob_in_soft_mode():
    c = AdaptiveFactorClassifier()
    r = c.classify(FactorFingerprint(ar1_median=0.60))
    assert r.confidence == pytest.approx(r.primary_prob, rel=1e-12)


def test_clear_static_is_hard():
    c = AdaptiveFactorClassifier()
    r = c.classify(FactorFingerprint(ar1_median=0.99))
    assert r.primary_type is FactorType.STATIC
    assert r.confidence > 0.8
    assert r.is_hard is True


def test_hard_mode_confidence_describes_primary():
    c = AdaptiveFactorClassifier(ClassificationConfig(soft_boundary=False))
    r = c.classify(FactorFingerprint(ar1_median=0.95))
    assert r.primary_type is FactorType.STATIC
    assert 0.0 <= r.confidence <= 1.0


def test_classify_is_idempotent():
    c = AdaptiveFactorClassifier()
    fp = FactorFingerprint(ar1_median=0.72)
    assert c.classify(fp) == c.classify(fp)


def test_mixed_zone_width_removed():
    """死配置：唯一读者 _is_in_boundary_zone 已删除（OCR#16）。"""
    with pytest.raises(TypeError):
        ClassificationConfig(mixed_zone_width=0.2)


def test_boundary_zone_helper_deleted():
    assert not hasattr(AdaptiveFactorClassifier, '_is_in_boundary_zone')


def test_result_is_dataclass_not_dict():
    c = AdaptiveFactorClassifier()
    r = c.classify(FactorFingerprint(ar1_median=0.9))
    assert isinstance(r, ClassificationResult)
    with pytest.raises(TypeError):
        r['hard_class']
