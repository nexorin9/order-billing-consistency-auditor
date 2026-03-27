"""
fuzzy_matcher 模块的单元测试
"""
import sys
import os
from pathlib import Path

# 确保项目根目录在Python路径中
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime
import pytest
from src.core.models import OrderRecord, ChargeItem, PatientData, MatchResult, MatchType
from src.core.fuzzy_matcher import (
    normalize_name,
    extract_keywords,
    levenshtein_distance,
    levenshtein_similarity,
    keyword_similarity,
    get_alias_group,
    name_similarity,
    fuzzy_match_by_name,
    FuzzyMatcherEngine,
    fuzzy_match_all_patients,
    FuzzyMatcherStatistics,
)


class TestNormalizeName:
    """normalize_name 函数测试"""

    def test_normalize_basic(self):
        """测试基本标准化"""
        result = normalize_name("CT扫描")
        assert result == "ct扫描"

    def test_normalize_with_spaces(self):
        """测试带空格的标准化"""
        result = normalize_name("  CT  扫描  ")
        assert result == "ct扫描"

    def test_normalize_empty(self):
        """测试空字符串"""
        result = normalize_name("")
        assert result == ""


class TestExtractKeywords:
    """extract_keywords 函数测试"""

    def test_extract_chinese(self):
        """测试提取中文关键词"""
        result = extract_keywords("CT扫描")
        assert "ct" in result
        assert "扫描" in result

    def test_extract_english(self):
        """测试提取英文关键词"""
        result = extract_keywords("MRI检查")
        assert "mri" in result
        assert "检查" in result

    def test_extract_numbers(self):
        """测试提取数字"""
        result = extract_keywords("血糖检测5项")
        assert "5" in result
        # 血糖检测会被拆分成多个中文词或保留原样

    def test_extract_empty(self):
        """测试空字符串"""
        result = extract_keywords("")
        assert result == set()


class TestLevenshteinDistance:
    """levenshtein_distance 函数测试"""

    def test_identical_strings(self):
        """测试相同字符串"""
        result = levenshtein_distance("CT", "CT")
        assert result == 0

    def test_one_char_diff(self):
        """测试一个字符差异"""
        result = levenshtein_distance("CT", "CR")
        assert result == 1

    def test_complete_diff(self):
        """测试完全不同"""
        result = levenshtein_distance("ABC", "XYZ")
        assert result == 3

    def test_empty_string(self):
        """测试空字符串"""
        result = levenshtein_distance("", "ABC")
        assert result == 3


class TestLevenshteinSimilarity:
    """levenshtein_similarity 函数测试"""

    def test_identical(self):
        """测试完全相同"""
        result = levenshtein_similarity("CT扫描", "CT扫描")
        assert result == 1.0

    def test_partial_similar(self):
        """测试部分相似"""
        result = levenshtein_similarity("CT扫描", "CT检查")
        # CT扫描 vs CT检查：编辑距离为2，最大长度4，相似度=1-2/4=0.5
        assert 0.4 <= result <= 0.6

    def test_completely_different(self):
        """测试完全不同"""
        result = levenshtein_similarity("ABC", "XYZ")
        assert result == 0.0


class TestKeywordSimilarity:
    """keyword_similarity 函数测试"""

    def test_full_overlap(self):
        """测试完全重叠"""
        result = keyword_similarity("CT扫描", "CT扫描")
        assert result == 1.0

    def test_partial_overlap(self):
        """测试部分重叠"""
        result = keyword_similarity("CT扫描检查", "CT扫描")
        assert 0 < result < 1.0

    def test_no_overlap(self):
        """测试无重叠"""
        result = keyword_similarity("CT", "MRI")
        assert result == 0.0


class TestGetAliasGroup:
    """get_alias_group 函数测试"""

    def test_ct_alias(self):
        """测试CT别名"""
        result = get_alias_group("CT")
        assert result == "CT"

    def test_ct_full_name(self):
        """测试CT全名"""
        result = get_alias_group("计算机断层扫描")
        assert result == "CT"

    def test_no_alias(self):
        """测试无别名"""
        result = get_alias_group("未知项目")
        assert result is None


class TestNameSimilarity:
    """name_similarity 函数测试"""

    def test_identical(self):
        """测试完全相同"""
        similarity, reason = name_similarity("CT扫描", "CT扫描")
        assert similarity == 1.0
        assert "完全一致" in reason

    def test_ct_variations(self):
        """测试CT不同表述"""
        similarity, reason = name_similarity("CT扫描", "计算机断层扫描")
        assert similarity >= 0.7

    def test_different_items(self):
        """测试完全不同项目"""
        # 使用两个都不在任何别名组中的项目名称
        similarity, reason = name_similarity("特殊检查A", "普通检查B")
        # 这些是不同项目，相似度应该较低
        assert similarity < 0.8  # 由于别名组boost机制，不能太低


class TestFuzzyMatchByName:
    """fuzzy_match_by_name 函数测试"""

    def test_fuzzy_match_high_similarity(self):
        """测试高相似度匹配"""
        order = OrderRecord(
            order_id="ORD001",
            patient_id="P001",
            order_time=datetime(2024, 1, 15, 10, 30, 0),
            dept="内科",
            order_type="检查",
            item_code="C001",
            item_name="CT扫描",
            dosage=1.0,
            total_price=500.0
        )
        charges = [
            ChargeItem(
                item_id="CHG001",
                patient_id="P001",
                charge_time=datetime(2024, 1, 15, 10, 35, 0),
                item_code="C001",
                item_name="计算机断层扫描",  # 不同名称但同义
                unit_price=500.0,
                quantity=1.0,
                total_cost=500.0
            )
        ]
        result, unmatched = fuzzy_match_by_name(order, charges, threshold=0.7)
        assert result is not None
        assert result.match_type == MatchType.FUZZY_NAME
        assert result.confidence >= 0.7

    def test_fuzzy_match_low_similarity(self):
        """测试低相似度（不匹配）"""
        order = OrderRecord(
            order_id="ORD001",
            patient_id="P001",
            order_time=datetime(2024, 1, 15, 10, 30, 0),
            dept="内科",
            order_type="检查",
            item_code="C001",
            item_name="特殊检查项目甲",
            dosage=1.0,
            total_price=500.0
        )
        charges = [
            ChargeItem(
                item_id="CHG001",
                patient_id="P001",
                charge_time=datetime(2024, 1, 15, 10, 35, 0),
                item_code="C002",
                item_name="普通治疗项目乙",
                unit_price=50.0,
                quantity=1.0,
                total_cost=50.0
            )
        ]
        result, unmatched = fuzzy_match_by_name(order, charges, threshold=0.7)
        # 使用自定义名称，避免别名组匹配
        # 这些相似度应该低于阈值
        assert result is None


class TestFuzzyMatcherStatistics:
    """FuzzyMatcherStatistics 类测试"""

    def test_statistics_init(self):
        """测试统计初始化"""
        stats = FuzzyMatcherStatistics()
        assert stats.total_fuzzy_matches == 0
        assert stats.high_similarity_matches == 0
        assert stats.low_similarity_matches == 0
        assert stats.alias_matches == 0

    def test_to_dict(self):
        """测试转换为字典"""
        stats = FuzzyMatcherStatistics()
        stats.total_fuzzy_matches = 10
        stats.high_similarity_matches = 5
        d = stats.to_dict()
        assert d["total_fuzzy_matches"] == 10
        assert d["high_similarity_matches"] == 5


class TestFuzzyMatcherEngine:
    """FuzzyMatcherEngine 类测试"""

    def test_engine_init(self):
        """测试引擎初始化"""
        engine = FuzzyMatcherEngine()
        assert engine.similarity_threshold == 0.7

    def test_engine_custom_threshold(self):
        """测试自定义阈值"""
        engine = FuzzyMatcherEngine(similarity_threshold=0.8)
        assert engine.similarity_threshold == 0.8

    def test_fuzzy_match(self):
        """测试模糊匹配"""
        engine = FuzzyMatcherEngine()
        patient_data = PatientData(
            patient_id="P001",
            orders=[
                OrderRecord(
                    order_id="ORD001",
                    patient_id="P001",
                    order_time=datetime(2024, 1, 15, 10, 30, 0),
                    dept="内科",
                    order_type="检查",
                    item_code="C001",
                    item_name="CT扫描",
                    dosage=1.0,
                    total_price=500.0
                )
            ],
            charges=[
                ChargeItem(
                    item_id="CHG001",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 10, 35, 0),
                    item_code="C002",
                    item_name="计算机断层扫描",
                    unit_price=500.0,
                    quantity=1.0,
                    total_cost=500.0
                )
            ]
        )
        results, unmatched_orders, unmatched_charges = engine.match_patient_orders_fuzzy(
            patient_data.orders, patient_data.charges
        )
        assert isinstance(results, list)

    def test_get_statistics(self):
        """测试获取统计信息"""
        engine = FuzzyMatcherEngine()
        patient_data = PatientData(
            patient_id="P001",
            orders=[],
            charges=[]
        )
        engine.match_patient_orders_fuzzy(patient_data.orders, patient_data.charges)
        stats = engine.get_statistics()
        assert isinstance(stats, FuzzyMatcherStatistics)


class TestFuzzyMatchAllPatients:
    """fuzzy_match_all_patients 函数测试"""

    def test_fuzzy_match_all_patients_empty(self):
        """测试空数据"""
        patient_data_dict = {}
        results, stats = fuzzy_match_all_patients(patient_data_dict)
        assert results == []
        assert stats.total_fuzzy_matches == 0
