"""
异常检测规则引擎
实现四大类异常检测规则：开了没计、计了没开、量不匹配、码不匹配
"""

import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field

from .models import (
    OrderRecord, ChargeItem, MatchResult, Anomaly, AnomalyType,
    Severity, PatientData
)


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# 规则基类
# ============================================================

class Rule(ABC):
    """规则基类"""

    def __init__(self, name: str, description: str, severity: Severity):
        self.name = name
        self.description = description
        self.severity = severity

    @abstractmethod
    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        """
        检查异常

        参数:
            patient_data: 患者数据
            match_results: 匹配结果列表

        返回:
            检测到的异常列表
        """
        pass

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "description": self.description,
            "severity": self.severity.value,
        }


# ============================================================
# 具体规则类
# ============================================================

class OrderWithoutChargeRule(Rule):
    """
    规则：开了没计
    医嘱存在但无匹配计费
    """

    def __init__(self):
        super().__init__(
            name="OrderWithoutChargeRule",
            description="开了没计 - 医嘱存在但无匹配计费",
            severity=Severity.HIGH
        )

    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        anomalies = []

        # 已匹配的医嘱ID集合
        matched_order_ids = set(mr.order_id for mr in match_results)

        for order in patient_data.orders:
            if order.order_id not in matched_order_ids:
                anomaly = Anomaly(
                    anomaly_type=AnomalyType.ORDER_WITHOUT_CHARGE,
                    order_id=order.order_id,
                    charge_id=None,
                    patient_id=patient_data.patient_id,
                    description=f"医嘱【{order.item_name}】(编码:{order.item_code})无处方对应的计费记录",
                    severity=self.severity,
                    details={
                        "order_item_name": order.item_name,
                        "order_item_code": order.item_code,
                        "order_time": order.order_time.isoformat(),
                        "order_dosage": order.dosage,
                        "order_frequency": order.frequency,
                    }
                )
                anomalies.append(anomaly)
                logger.debug(f"检测到开了没计异常: 医嘱{order.order_id}")

        return anomalies


class ChargeWithoutOrderRule(Rule):
    """
    规则：计了没开
    计费存在但无匹配医嘱
    """

    def __init__(self):
        super().__init__(
            name="ChargeWithoutOrderRule",
            description="计了没开 - 计费存在但无匹配医嘱",
            severity=Severity.HIGH
        )

    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        anomalies = []

        # 已匹配的计费ID集合
        matched_charge_ids = set(mr.charge_id for mr in match_results)

        for charge in patient_data.charges:
            if charge.item_id not in matched_charge_ids:
                anomaly = Anomaly(
                    anomaly_type=AnomalyType.CHARGE_WITHOUT_ORDER,
                    order_id=None,
                    charge_id=charge.item_id,
                    patient_id=patient_data.patient_id,
                    description=f"计费【{charge.item_name}】(编码:{charge.item_code})无对应医嘱",
                    severity=self.severity,
                    details={
                        "charge_item_name": charge.item_name,
                        "charge_item_code": charge.item_code,
                        "charge_time": charge.charge_time.isoformat(),
                        "charge_quantity": charge.quantity,
                        "charge_total_cost": charge.total_cost,
                    }
                )
                anomalies.append(anomaly)
                logger.debug(f"检测到计了没开异常: 计费{charge.item_id}")

        return anomalies


class QuantityMismatchRule(Rule):
    """
    规则：量不匹配
    医嘱剂量与计费数量不一致
    """

    # 允许的误差范围（百分比）
    DEFAULT_TOLERANCE = 0.05  # 5%误差

    def __init__(self, tolerance: float = DEFAULT_TOLERANCE):
        super().__init__(
            name="QuantityMismatchRule",
            description="量不匹配 - 医嘱剂量与计费数量不一致",
            severity=Severity.MEDIUM
        )
        self.tolerance = tolerance

    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        anomalies = []

        for match in match_results:
            if match.order_record is None or match.charge_item is None:
                continue

            order = match.order_record
            charge = match.charge_item

            # 计算剂量/数量差异
            # 医嘱的 dosage vs 计费的 quantity
            order_qty = order.dosage if order.dosage > 0 else 1.0
            charge_qty = charge.quantity if charge.quantity > 0 else 1.0

            # 计算差异率
            diff = abs(order_qty - charge_qty)
            max_val = max(order_qty, charge_qty)

            if max_val > 0:
                diff_rate = diff / max_val
            else:
                diff_rate = 0.0

            # 如果超过容忍度
            if diff_rate > self.tolerance:
                # 判断严重程度
                if diff_rate > 0.5:
                    severity = Severity.HIGH
                elif diff_rate > 0.2:
                    severity = Severity.MEDIUM
                else:
                    severity = Severity.LOW

                anomaly = Anomaly(
                    anomaly_type=AnomalyType.QUANTITY_MISMATCH,
                    order_id=order.order_id,
                    charge_id=charge.item_id,
                    patient_id=patient_data.patient_id,
                    description=f"医嘱【{order.item_name}】剂量({order_qty})与计费数量({charge_qty})不一致，差异率{ diff_rate:.1%}",
                    severity=severity,
                    details={
                        "order_item_name": order.item_name,
                        "order_item_code": order.item_code,
                        "order_dosage": order.dosage,
                        "order_dosage_unit": order.dosage_unit,
                        "charge_quantity": charge.quantity,
                        "charge_unit_price": charge.unit_price,
                        "charge_total_cost": charge.total_cost,
                        "diff_rate": round(diff_rate, 4),
                    }
                )
                anomalies.append(anomaly)
                logger.debug(f"检测到量不匹配异常: 医嘱{order.order_id} vs 计费{charge.item_id}, 差异率{diff_rate:.1%}")

        return anomalies


class CodeMismatchRule(Rule):
    """
    规则：码不匹配
    医嘱和计费用了不同编码
    """

    def __init__(self):
        super().__init__(
            name="CodeMismatchRule",
            description="码不匹配 - 医嘱和计费用了不同编码",
            severity=Severity.MEDIUM
        )

    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        anomalies = []

        for match in match_results:
            if match.order_record is None or match.charge_item is None:
                continue

            order = match.order_record
            charge = match.charge_item

            # 检查项目编码是否一致
            if order.item_code != charge.item_code:
                anomaly = Anomaly(
                    anomaly_type=AnomalyType.CODE_MISMATCH,
                    order_id=order.order_id,
                    charge_id=charge.item_id,
                    patient_id=patient_data.patient_id,
                    description=f"医嘱【{order.item_name}】编码({order.item_code})与计费编码({charge.item_code})不一致",
                    severity=self.severity,
                    details={
                        "order_item_name": order.item_name,
                        "order_item_code": order.item_code,
                        "charge_item_name": charge.item_name,
                        "charge_item_code": charge.item_code,
                        "match_type": match.match_type.value,
                        "confidence": match.confidence,
                    }
                )
                anomalies.append(anomaly)
                logger.debug(f"检测到码不匹配异常: 医嘱{order.order_id}({order.item_code}) vs 计费{charge.item_id}({charge.item_code})")

        return anomalies


# ============================================================
# 规则引擎
# ============================================================

class RuleEngine:
    """
    规则执行引擎
    负责注册规则、执行规则、收集结果
    """

    def __init__(self):
        self._rules: Dict[str, Rule] = {}
        self._enabled_rules: set = set()
        self._statistics: Dict[str, int] = {}

    def register_rule(self, rule: Rule, enabled: bool = True) -> None:
        """
        注册规则

        参数:
            rule: 规则实例
            enabled: 是否启用
        """
        self._rules[rule.name] = rule
        if enabled:
            self._enabled_rules.add(rule.name)
        logger.info(f"注册规则: {rule.name}, 启用={enabled}")

    def enable_rule(self, rule_name: str) -> None:
        """启用规则"""
        if rule_name in self._rules:
            self._enabled_rules.add(rule_name)
            logger.info(f"启用规则: {rule_name}")

    def disable_rule(self, rule_name: str) -> None:
        """禁用规则"""
        if rule_name in self._enabled_rules:
            self._enabled_rules.remove(rule_name)
            logger.info(f"禁用规则: {rule_name}")

    def is_rule_enabled(self, rule_name: str) -> bool:
        """检查规则是否启用"""
        return rule_name in self._enabled_rules

    def get_rule(self, rule_name: str) -> Optional[Rule]:
        """获取规则"""
        return self._rules.get(rule_name)

    def get_all_rules(self) -> List[Rule]:
        """获取所有规则"""
        return list(self._rules.values())

    def get_enabled_rules(self) -> List[Rule]:
        """获取所有启用的规则"""
        return [self._rules[name] for name in self._enabled_rules if name in self._rules]

    def execute(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        """
        执行所有启用的规则

        参数:
            patient_data: 患者数据
            match_results: 匹配结果列表

        返回:
            检测到的所有异常列表
        """
        all_anomalies: List[Anomaly] = []
        self._statistics = {name: 0 for name in self._enabled_rules}

        enabled_rules = self.get_enabled_rules()
        logger.info(f"开始执行{len(enabled_rules)}条规则: {[r.name for r in enabled_rules]}")

        for rule in enabled_rules:
            try:
                anomalies = rule.check(patient_data, match_results)
                self._statistics[rule.name] = len(anomalies)
                all_anomalies.extend(anomalies)
                logger.info(f"规则{rule.name}检测到{len(anomalies)}个异常")
            except Exception as e:
                logger.error(f"规则{rule.name}执行出错: {e}")

        # 按严重程度排序
        all_anomalies.sort(key=lambda a: a.severity_score, reverse=True)

        logger.info(f"规则执行完成，共检测到{len(all_anomalies)}个异常")
        return all_anomalies

    def execute_batch(
        self,
        patient_data_dict: Dict[str, PatientData],
        match_results: List[MatchResult]
    ) -> Tuple[List[Anomaly], Dict[str, int]]:
        """
        批量执行规则（对所有患者）

        参数:
            patient_data_dict: 所有患者数据
            match_results: 所有匹配结果（按患者分组）

        返回:
            (所有异常列表, 各规则检测统计)
        """
        all_anomalies: List[Anomaly] = []
        total_statistics: Dict[str, int] = {}

        # 按患者分组匹配结果
        match_results_by_patient: Dict[str, List[MatchResult]] = {}
        for mr in match_results:
            if mr.order_record:
                pid = mr.order_record.patient_id
            elif mr.charge_item:
                pid = mr.charge_item.patient_id
            else:
                continue

            if pid not in match_results_by_patient:
                match_results_by_patient[pid] = []
            match_results_by_patient[pid].append(mr)

        # 对每个患者执行规则
        for patient_id, patient_data in patient_data_dict.items():
            patient_match_results = match_results_by_patient.get(patient_id, [])

            try:
                anomalies = self.execute(patient_data, patient_match_results)
                all_anomalies.extend(anomalies)
            except Exception as e:
                logger.error(f"患者{patient_id}规则执行出错: {e}")

        # 汇总统计
        for rule_name, count in self._statistics.items():
            if rule_name in total_statistics:
                total_statistics[rule_name] += count
            else:
                total_statistics[rule_name] = count

        return all_anomalies, total_statistics

    def get_statistics(self) -> Dict[str, int]:
        """获取规则执行统计"""
        return self._statistics.copy()

    def get_summary(self) -> Dict[str, Any]:
        """获取规则引擎摘要"""
        return {
            "total_rules": len(self._rules),
            "enabled_rules": len(self._enabled_rules),
            "rules_detail": [
                {
                    "name": r.name,
                    "description": r.description,
                    "severity": r.severity.value,
                    "enabled": r.name in self._enabled_rules,
                }
                for r in self._rules.values()
            ],
            "execution_statistics": self._statistics,
        }


# ============================================================
# 规则工厂
# ============================================================

def create_default_rules() -> RuleEngine:
    """
    创建默认规则引擎（包含所有内置规则）

    返回:
        配置好的规则引擎
    """
    engine = RuleEngine()

    # 注册内置规则
    engine.register_rule(OrderWithoutChargeRule(), enabled=True)
    engine.register_rule(ChargeWithoutOrderRule(), enabled=True)
    engine.register_rule(QuantityMismatchRule(), enabled=True)
    engine.register_rule(CodeMismatchRule(), enabled=True)

    return engine


def create_rules_with_config(
    enabled_rules: List[str] = None,
    quantity_tolerance: float = 0.05
) -> RuleEngine:
    """
    根据配置创建规则引擎

    参数:
        enabled_rules: 启用的规则名称列表（None表示全部启用）
        quantity_tolerance: 数量差异容忍度

    返回:
        配置好的规则引擎
    """
    engine = RuleEngine()

    # 创建规则实例
    order_without_charge_rule = OrderWithoutChargeRule()
    charge_without_order_rule = ChargeWithoutOrderRule()
    quantity_mismatch_rule = QuantityMismatchRule(tolerance=quantity_tolerance)
    code_mismatch_rule = CodeMismatchRule()

    all_rules = {
        order_without_charge_rule.name: order_without_charge_rule,
        charge_without_order_rule.name: charge_without_order_rule,
        quantity_mismatch_rule.name: quantity_mismatch_rule,
        code_mismatch_rule.name: code_mismatch_rule,
    }

    # 注册规则
    if enabled_rules is None:
        # 全部启用
        for rule in all_rules.values():
            engine.register_rule(rule, enabled=True)
    else:
        for rule_name, rule in all_rules.items():
            engine.register_rule(rule, enabled=(rule_name in enabled_rules))

    return engine
