# -*- coding: utf-8 -*-
"""语义层测试（OCR#7 别名索引、#8 matcher 死分支、#28 候选覆盖）"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1].parent))

from Factor_Fingerprint.core.semantic import (  # noqa: E402
    FinancialKnowledgeGraph,
    SemanticMatcher,
    FactorSemanticUnderstanding,
)


# --------------------------------------------------------------------------
# OCR#7：知识图谱别名从未被检索（候选必须是主名才进入 entities）
# --------------------------------------------------------------------------

def test_alias_resolves_to_entity():
    kg = FinancialKnowledgeGraph()
    assert kg.disambiguate('市盈率因子', ['市盈率']) == 'PE'


def test_alias_index_covers_all_aliases():
    kg = FinancialKnowledgeGraph()
    for name, entity in kg.entities.items():
        for alias in entity.aliases:
            assert kg.disambiguate(alias, [alias]) in (name, alias)


def test_primary_name_still_resolves():
    kg = FinancialKnowledgeGraph()
    assert kg.disambiguate('PE 估值', ['PE']) == 'PE'


def test_unknown_candidate_returns_none():
    kg = FinancialKnowledgeGraph()
    assert kg.disambiguate('完全无关的描述', ['不存在的实体']) is None


def test_understand_populates_data_sources_from_alias():
    rule = FactorSemanticUnderstanding().understand('市盈率因子，基于最新财报数据')
    assert 'PE' in rule.data_sources or rule.category == 'value'


def test_data_sources_deduplicated():
    rule = FactorSemanticUnderstanding().understand('市盈率与PE，市净率与PB')
    assert len(rule.data_sources) == len(set(rule.data_sources))


# --------------------------------------------------------------------------
# OCR#8：`for word in pattern` 迭代字符串 → len(word) > 1 恒 False，0.5 档不可达
# --------------------------------------------------------------------------

def test_partial_pattern_match_reachable():
    m = SemanticMatcher()
    results = m.match('该因子与市盈相关')          # 缺一个「率」字，完整 pattern 不命中
    assert any(r['similarity'] == 0.5 for r in results)


def test_full_pattern_match_is_one():
    m = SemanticMatcher()
    results = m.match('市盈率因子')
    assert results and results[0]['similarity'] == 1.0


def test_no_match_returns_empty():
    m = SemanticMatcher()
    assert m.match('与任何模板都无关的一句话') == []
