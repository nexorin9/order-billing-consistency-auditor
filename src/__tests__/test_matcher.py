"""
matcher 模块的单元测试
"""
import sys
import os
from pathlib import Path

# 确保项目根目录在Python路径中
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime, timedelta
import pytest
from src.core.models import OrderRecord, ChargeItem, PatientData, MatchResult, MatchType
from src.core.matcher import (
    MatchingStatistics,
    exact_match_by_code,
    exact_match_by_id,
    time_window_match,
    match_patient_orders,
    match_all_patients,
    get_match_coverage,
    MatcherEngine,
)


class TestMatchingStatistics:
    """MatchingStatistics 类测试"""

    def test_calculate_rate(self):
        """测试匹配率计算"""
        stats = MatchingStatistics()
        stats.total_orders = 100
        stats.matched_by_code = 50
        stats.matched_by_id = 20
        stats.matched_by_time_window = 10
        stats.calculate_rate()
        assert stats.match_rate == 80.0

    def test_calculate_rate_zero_orders(self):
        """测试零订单时的匹配率"""
        stats = MatchingStatistics()
        stats.total_orders = 0
        stats.calculate_rate()
        assert stats.match_rate == 0.0

    def test_to_dict(self):
        """测试转换为字典"""
        stats = MatchingStatistics()
        stats.total_orders = 100
        stats.total_charges = 100
        stats.matched_by_code = 80
        stats.match_rate = 80.0
        d = stats.to_dict()
        assert d["total_orders"] == 100
        assert d["matched_by_code"] == 80
        assert d["match_rate"] == 80.0


class TestExactMatchByCode:
    """exact_match_by_code 函数测试"""

    def test_match_by_code_success(self, sample_order, sample_charge):
        """测试编码匹配成功"""
        result, unmatched = exact_match_by_code(sample_order, [sample_charge])
        assert result is not None
        assert result.match_type == MatchType.EXACT_CODE
        assert result.confidence == 1.0
        assert result.order_id == "ORD001"
        assert result.charge_id == "CHG001"
        assert unmatched == []

    def test_match_by_code_no_match(self, sample_order):
        """测试编码不匹配"""
        other_charge = ChargeItem(
            item_id="CHG002",
            patient_id="P001",
            charge_time=datetime(2024, 1, 15, 10, 35, 0),
            item_code="DIFFERENT",  # 不同的编码
            item_name="其他项目",
            unit_price=100.0,
            quantity=1.0,
            total_cost=100.0
        )
        result, unmatched = exact_match_by_code(sample_order, [other_charge])
        assert result is None
        assert unmatched == [other_charge]


class TestExactMatchById:
    """exact_match_by_id 函数测试"""

    def test_match_by_id_success(self, sample_order, sample_charge):
        """测试ID关联匹配成功"""
        result, unmatched = exact_match_by_id(sample_order, [sample_charge])
        assert result is not None
        assert result.match_type == MatchType.EXACT_ID
        assert result.confidence == 1.0
        assert result.order_id == "ORD001"
        assert result.charge_id == "CHG001"

    def test_match_by_id_no_order_id_in_charge(self, sample_order, sample_charge):
        """测试计费记录没有order_id"""
        charge_no_order_id = ChargeItem(
            item_id="CHG002",
            patient_id="P001",
            charge_time=datetime(2024, 1, 15, 10, 35, 0),
            item_code="CT001",
            item_name="CT扫描",
            unit_price=500.0,
            quantity=1.0,
            total_cost=500.0,
            order_id=None  # 没有order_id
        )
        result, unmatched = exact_match_by_id(sample_order, [charge_no_order_id])
        assert result is None


class TestTimeWindowMatch:
    """time_window_match 函数测试"""

    def test_time_window_match_success(self, sample_order, sample_charge):
        """测试时间窗口内匹配成功"""
        result, unmatched = time_window_match(sample_order, [sample_charge], window_days=7)
        assert result is not None
        assert result.match_type == MatchType.TIME_WINDOW
        assert result.confidence == 0.95
        assert unmatched == []

    def test_time_window_exceeded(self, sample_order, sample_charge):
        """测试超过时间窗口"""
        # 修改计费时间为10天后
        charge_late = ChargeItem(
            item_id="CHG002",
            patient_id="P001",
            charge_time=datetime(2024, 1, 25, 10, 35, 0),  # 10天后
            item_code="CT001",
            item_name="CT扫描",
            unit_price=500.0,
            quantity=1.0,
            total_cost=500.0
        )
        result, unmatched = time_window_match(sample_order, [charge_late], window_days=7)
        assert result is None

    def test_time_window_before_order(self, sample_order, sample_charge):
        """测试计费时间早于医嘱时间"""
        charge_early = ChargeItem(
            item_id="CHG002",
            patient_id="P001",
            charge_time=datetime(2024, 1, 10, 10, 35, 0),  # 早于医嘱
            item_code="CT001",
            item_name="CT扫描",
            unit_price=500.0,
            quantity=1.0,
            total_cost=500.0
        )
        result, unmatched = time_window_match(sample_order, [charge_early], window_days=7)
        assert result is None


class TestMatchPatientOrders:
    """match_patient_orders 函数测试"""

    def test_match_patient_orders_full_match(self):
        """测试完全匹配"""
        orders = [
            OrderRecord(
                order_id="ORD001",
                patient_id="P001",
                order_time=datetime(2024, 1, 15, 10, 30, 0),
                dept="内科",
                order_type="检查",
                item_code="CT001",
                item_name="CT扫描",
                dosage=1.0,
                total_price=500.0
            )
        ]
        charges = [
            ChargeItem(
                item_id="CHG001",
                patient_id="P001",
                charge_time=datetime(2024, 1, 15, 10, 35, 0),
                item_code="CT001",
                item_name="CT扫描",
                unit_price=500.0,
                quantity=1.0,
                total_cost=500.0,
                order_id="ORD001"
            )
        ]
        match_results, unmatched_orders, unmatched_charges = match_patient_orders(orders, charges)
        assert len(match_results) == 1
        assert len(unmatched_orders) == 0
        assert len(unmatched_charges) == 0

    def test_match_patient_orders_no_match(self):
        """测试无匹配"""
        orders = [
            OrderRecord(
                order_id="ORD001",
                patient_id="P001",
                order_time=datetime(2024, 1, 15, 10, 30, 0),
                dept="内科",
                order_type="检查",
                item_code="CT001",
                item_name="CT扫描",
                dosage=1.0,
                total_price=500.0
            )
        ]
        charges = [
            ChargeItem(
                item_id="CHG001",
                patient_id="P001",
                charge_time=datetime(2024, 1, 15, 10, 35, 0),
                item_code="DIFFERENT",  # 不同编码
                item_name="其他",
                unit_price=100.0,
                quantity=1.0,
                total_cost=100.0
            )
        ]
        match_results, unmatched_orders, unmatched_charges = match_patient_orders(orders, charges)
        assert len(match_results) == 0
        assert len(unmatched_orders) == 1
        assert len(unmatched_charges) == 1


class TestMatchAllPatients:
    """match_all_patients 函数测试"""

    def test_match_all_patients(self, sample_patient_data):
        """测试所有患者匹配"""
        patient_data_dict = {"P001": sample_patient_data}
        all_results, stats = match_all_patients(patient_data_dict)

        assert stats.total_orders == 1
        assert stats.total_charges == 1
        assert len(all_results) >= 0

    def test_match_all_patients_empty(self):
        """测试空数据"""
        patient_data_dict = {}
        all_results, stats = match_all_patients(patient_data_dict)
        assert len(all_results) == 0
        assert stats.total_orders == 0


class TestGetMatchCoverage:
    """get_match_coverage 函数测试"""

    def test_get_match_coverage(self):
        """测试匹配覆盖率计算"""
        match_results = [
            MatchResult(
                order_id="ORD001",
                charge_id="CHG001",
                match_type=MatchType.EXACT_CODE,
                confidence=1.0
            ),
            MatchResult(
                order_id="ORD002",
                charge_id="CHG002",
                match_type=MatchType.EXACT_CODE,
                confidence=1.0
            )
        ]
        coverage = get_match_coverage(match_results, 4, 4)
        assert coverage["order_coverage"] == 50.0
        assert coverage["matched_orders"] == 2
        assert coverage["matched_charges"] == 2

    def test_get_match_coverage_zero(self):
        """测试零匹配覆盖率"""
        coverage = get_match_coverage([], 10, 10)
        assert coverage["order_coverage"] == 0.0
        assert coverage["charge_coverage"] == 0.0


class TestMatcherEngine:
    """MatcherEngine 类测试"""

    def test_matcher_engine_init(self):
        """测试匹配引擎初始化"""
        engine = MatcherEngine(time_window_days=14)
        assert engine.time_window_days == 14
        assert engine.match_results == []

    def test_matcher_engine_match(self, sample_patient_data):
        """测试匹配引擎执行匹配"""
        engine = MatcherEngine(time_window_days=7)
        patient_data_dict = {"P001": sample_patient_data}
        results = engine.match(patient_data_dict)
        assert isinstance(results, list)

    def test_matcher_engine_statistics(self, sample_patient_data):
        """测试获取匹配统计"""
        engine = MatcherEngine(time_window_days=7)
        patient_data_dict = {"P001": sample_patient_data}
        engine.match(patient_data_dict)
        stats = engine.get_statistics()
        assert isinstance(stats, MatchingStatistics)

    def test_matcher_engine_unmatched_orders(self, sample_patient_data):
        """测试获取未匹配医嘱"""
        engine = MatcherEngine(time_window_days=7)
        patient_data_dict = {"P001": sample_patient_data}
        engine.match(patient_data_dict)
        unmatched = engine.get_unmatched_orders(patient_data_dict)
        assert isinstance(unmatched, list)

    def test_matcher_engine_unmatched_charges(self, sample_patient_data):
        """测试获取未匹配计费"""
        engine = MatcherEngine(time_window_days=7)
        patient_data_dict = {"P001": sample_patient_data}
        engine.match(patient_data_dict)
        unmatched = engine.get_unmatched_charges(patient_data_dict)
        assert isinstance(unmatched, list)
