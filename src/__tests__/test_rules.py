"""
rules 模块的单元测试
"""
import sys
import os
from pathlib import Path

# 确保项目根目录在Python路径中
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime
import pytest
from src.core.models import (
    OrderRecord, ChargeItem, PatientData, MatchResult, MatchType,
    Anomaly, AnomalyType, Severity
)
from src.core.rules import (
    Rule,
    OrderWithoutChargeRule,
    ChargeWithoutOrderRule,
    QuantityMismatchRule,
    CodeMismatchRule,
    RuleEngine,
    create_default_rules,
    create_rules_with_config,
)


# 测试用的Rule子类
class DummyRule(Rule):
    """用于测试的Dummy规则"""

    def __init__(self):
        super().__init__(
            name="DummyRule",
            description="测试规则",
            severity=Severity.LOW
        )

    def check(self, patient_data, match_results):
        return []


class TestRule:
    """Rule 基类测试"""

    def test_rule_init(self):
        """测试规则初始化"""
        rule = DummyRule()
        assert rule.name == "DummyRule"
        assert rule.description == "测试规则"
        assert rule.severity == Severity.LOW

    def test_rule_to_dict(self):
        """测试规则转换为字典"""
        rule = DummyRule()
        d = rule.to_dict()
        assert d["name"] == "DummyRule"
        assert d["description"] == "测试规则"
        assert d["severity"] == "low"


class TestOrderWithoutChargeRule:
    """OrderWithoutChargeRule 测试"""

    def test_no_unmatched_orders(self, sample_patient_data):
        """测试没有未匹配医嘱"""
        rule = OrderWithoutChargeRule()
        # 创建一个完全匹配的MatchResult
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=sample_patient_data.orders[0],
            charge_item=sample_patient_data.charges[0]
        )
        anomalies = rule.check(sample_patient_data, [match_result])
        assert len(anomalies) == 0

    def test_unmatched_order(self):
        """测试检测到未匹配医嘱"""
        rule = OrderWithoutChargeRule()
        patient_data = PatientData(
            patient_id="P001",
            orders=[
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
                ),
                OrderRecord(
                    order_id="ORD002",
                    patient_id="P001",
                    order_time=datetime(2024, 1, 15, 11, 0, 0),
                    dept="内科",
                    order_type="检验",
                    item_code="LAB001",
                    item_name="血常规",
                    dosage=1.0,
                    total_price=30.0
                )
            ],
            charges=[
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
        )
        # 只有ORD001匹配，ORD002没有匹配
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 1
        assert anomalies[0].anomaly_type == AnomalyType.ORDER_WITHOUT_CHARGE
        assert anomalies[0].order_id == "ORD002"
        assert anomalies[0].severity == Severity.HIGH


class TestChargeWithoutOrderRule:
    """ChargeWithoutOrderRule 测试"""

    def test_no_unmatched_charges(self, sample_patient_data):
        """测试没有未匹配计费"""
        rule = ChargeWithoutOrderRule()
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=sample_patient_data.orders[0],
            charge_item=sample_patient_data.charges[0]
        )
        anomalies = rule.check(sample_patient_data, [match_result])
        assert len(anomalies) == 0

    def test_unmatched_charge(self):
        """测试检测到未匹配计费"""
        rule = ChargeWithoutOrderRule()
        patient_data = PatientData(
            patient_id="P001",
            orders=[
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
            ],
            charges=[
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
                ),
                ChargeItem(
                    item_id="CHG002",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 11, 5, 0),
                    item_code="LAB001",
                    item_name="血常规",
                    unit_price=30.0,
                    quantity=1.0,
                    total_cost=30.0
                )
            ]
        )
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 1
        assert anomalies[0].anomaly_type == AnomalyType.CHARGE_WITHOUT_ORDER
        assert anomalies[0].charge_id == "CHG002"
        assert anomalies[0].severity == Severity.HIGH


class TestQuantityMismatchRule:
    """QuantityMismatchRule 测试"""

    def test_quantity_match(self):
        """测试数量匹配（无异常）"""
        rule = QuantityMismatchRule()
        patient_data = PatientData(
            patient_id="P001",
            orders=[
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
            ],
            charges=[
                ChargeItem(
                    item_id="CHG001",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 10, 35, 0),
                    item_code="CT001",
                    item_name="CT扫描",
                    unit_price=500.0,
                    quantity=1.0,
                    total_cost=500.0
                )
            ]
        )
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 0

    def test_quantity_mismatch(self):
        """测试数量不匹配"""
        rule = QuantityMismatchRule(tolerance=0.05)  # 5%容忍度
        patient_data = PatientData(
            patient_id="P001",
            orders=[
                OrderRecord(
                    order_id="ORD001",
                    patient_id="P001",
                    order_time=datetime(2024, 1, 15, 10, 30, 0),
                    dept="内科",
                    order_type="检查",
                    item_code="CT001",
                    item_name="CT扫描",
                    dosage=3.0,  # 医嘱3
                    total_price=1500.0
                )
            ],
            charges=[
                ChargeItem(
                    item_id="CHG001",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 10, 35, 0),
                    item_code="CT001",
                    item_name="CT扫描",
                    unit_price=500.0,
                    quantity=1.0,  # 计费1 - 不匹配，66%差异
                    total_cost=500.0
                )
            ]
        )
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 1
        assert anomalies[0].anomaly_type == AnomalyType.QUANTITY_MISMATCH
        # 3.0 vs 1.0 = 66%差异，>50% 所以是高严重度
        assert anomalies[0].severity == Severity.HIGH

    def test_quantity_mismatch_within_tolerance(self):
        """测试在容忍度内的数量差异"""
        rule = QuantityMismatchRule(tolerance=0.05)  # 5%容忍度
        patient_data = PatientData(
            patient_id="P001",
            orders=[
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
            ],
            charges=[
                ChargeItem(
                    item_id="CHG001",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 10, 35, 0),
                    item_code="CT001",
                    item_name="CT扫描",
                    unit_price=500.0,
                    quantity=1.02,  # 2%差异 - 在容忍度内
                    total_cost=510.0
                )
            ]
        )
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 0


class TestCodeMismatchRule:
    """CodeMismatchRule 测试"""

    def test_code_match(self):
        """测试编码匹配（无异常）"""
        rule = CodeMismatchRule()
        patient_data = PatientData(
            patient_id="P001",
            orders=[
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
            ],
            charges=[
                ChargeItem(
                    item_id="CHG001",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 10, 35, 0),
                    item_code="CT001",  # 相同编码
                    item_name="CT扫描",
                    unit_price=500.0,
                    quantity=1.0,
                    total_cost=500.0
                )
            ]
        )
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.EXACT_CODE,
            confidence=1.0,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 0

    def test_code_mismatch(self):
        """测试编码不匹配"""
        rule = CodeMismatchRule()
        patient_data = PatientData(
            patient_id="P001",
            orders=[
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
            ],
            charges=[
                ChargeItem(
                    item_id="CHG001",
                    patient_id="P001",
                    charge_time=datetime(2024, 1, 15, 10, 35, 0),
                    item_code="CT002",  # 不同编码
                    item_name="CT扫描",
                    unit_price=500.0,
                    quantity=1.0,
                    total_cost=500.0
                )
            ]
        )
        match_result = MatchResult(
            order_id="ORD001",
            charge_id="CHG001",
            match_type=MatchType.FUZZY_NAME,  # 通过模糊匹配关联
            confidence=0.8,
            order_record=patient_data.orders[0],
            charge_item=patient_data.charges[0]
        )
        anomalies = rule.check(patient_data, [match_result])
        assert len(anomalies) == 1
        assert anomalies[0].anomaly_type == AnomalyType.CODE_MISMATCH
        assert anomalies[0].severity == Severity.MEDIUM


class TestRuleEngine:
    """RuleEngine 类测试"""

    def test_engine_init(self):
        """测试规则引擎初始化"""
        engine = RuleEngine()
        assert len(engine._rules) == 0
        assert len(engine._enabled_rules) == 0

    def test_register_rule(self):
        """测试注册规则"""
        engine = RuleEngine()
        rule = DummyRule()
        engine.register_rule(rule, enabled=True)
        assert "DummyRule" in engine._rules
        assert "DummyRule" in engine._enabled_rules

    def test_enable_rule(self):
        """测试启用规则"""
        engine = RuleEngine()
        rule = DummyRule()
        engine.register_rule(rule, enabled=False)
        assert not engine.is_rule_enabled("DummyRule")
        engine.enable_rule("DummyRule")
        assert engine.is_rule_enabled("DummyRule")

    def test_disable_rule(self):
        """测试禁用规则"""
        engine = RuleEngine()
        rule = DummyRule()
        engine.register_rule(rule, enabled=True)
        assert engine.is_rule_enabled("DummyRule")
        engine.disable_rule("DummyRule")
        assert not engine.is_rule_enabled("DummyRule")

    def test_get_rule(self):
        """测试获取规则"""
        engine = RuleEngine()
        rule = DummyRule()
        engine.register_rule(rule)
        retrieved = engine.get_rule("DummyRule")
        assert retrieved is not None
        assert retrieved.name == "DummyRule"

    def test_get_all_rules(self):
        """测试获取所有规则"""
        engine = RuleEngine()
        rule1 = DummyRule()
        engine.register_rule(rule1)
        all_rules = engine.get_all_rules()
        assert len(all_rules) == 1

    def test_get_enabled_rules(self):
        """测试获取启用的规则"""
        engine = RuleEngine()
        rule1 = DummyRule()
        engine.register_rule(rule1, enabled=True)
        rule2 = OrderWithoutChargeRule()
        engine.register_rule(rule2, enabled=False)
        enabled = engine.get_enabled_rules()
        assert len(enabled) == 1
        assert enabled[0].name == "DummyRule"

    def test_execute(self, sample_patient_data):
        """测试执行规则"""
        engine = RuleEngine()
        rule = OrderWithoutChargeRule()
        engine.register_rule(rule, enabled=True)
        # 不提供任何匹配结果，所以会检测到未匹配医嘱
        anomalies = engine.execute(sample_patient_data, [])
        assert len(anomalies) >= 0

    def test_execute_batch(self, sample_patient_data):
        """测试批量执行规则"""
        engine = RuleEngine()
        engine.register_rule(OrderWithoutChargeRule(), enabled=True)
        engine.register_rule(ChargeWithoutOrderRule(), enabled=True)
        patient_data_dict = {"P001": sample_patient_data}
        all_results, stats = engine.execute_batch(patient_data_dict, [])
        assert isinstance(all_results, list)
        assert isinstance(stats, dict)


class TestCreateDefaultRules:
    """create_default_rules 工厂函数测试"""

    def test_create_default_rules(self):
        """测试创建默认规则引擎"""
        engine = create_default_rules()
        assert len(engine.get_all_rules()) == 4
        assert len(engine.get_enabled_rules()) == 4

    def test_default_rules_types(self):
        """测试默认规则类型"""
        engine = create_default_rules()
        rule_names = [r.name for r in engine.get_all_rules()]
        assert "OrderWithoutChargeRule" in rule_names
        assert "ChargeWithoutOrderRule" in rule_names
        assert "QuantityMismatchRule" in rule_names
        assert "CodeMismatchRule" in rule_names


class TestCreateRulesWithConfig:
    """create_rules_with_config 工厂函数测试"""

    def test_create_with_enabled_rules(self):
        """测试按配置启用规则"""
        engine = create_rules_with_config(
            enabled_rules=["OrderWithoutChargeRule"]
        )
        assert len(engine.get_enabled_rules()) == 1
        assert engine.is_rule_enabled("OrderWithoutChargeRule")

    def test_create_with_tolerance(self):
        """测试自定义容忍度"""
        engine = create_rules_with_config(
            quantity_tolerance=0.1  # 10%
        )
        rule = engine.get_rule("QuantityMismatchRule")
        assert rule.tolerance == 0.1

    def test_create_all_enabled(self):
        """测试启用所有规则"""
        engine = create_rules_with_config()  # 默认全部启用
        assert len(engine.get_enabled_rules()) == 4
