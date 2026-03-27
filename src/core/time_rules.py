"""
时间逻辑异常检测规则
检测医嘱时间与计费时间之间的逻辑异常
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from .models import (
    OrderRecord, ChargeItem, MatchResult, Anomaly, AnomalyType,
    Severity, PatientData
)
from .rules import Rule


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# 时间逻辑规则类
# ============================================================

class ChargeBeforeOrderRule(Rule):
    """
    规则：计费时间早于医嘱时间
    计费时间在医嘱时间之前，这通常是不合理的
    """

    def __init__(self):
        super().__init__(
            name="ChargeBeforeOrderRule",
            description="计费时间早于医嘱时间 - 计费在医嘱之前",
            severity=Severity.CRITICAL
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

            # 检查计费时间是否早于医嘱时间
            if charge.charge_time < order.order_time:
                # 计算时间差
                time_diff = order.order_time - charge.charge_time
                days_diff = time_diff.days

                anomaly = Anomaly(
                    anomaly_type=AnomalyType.TIME_ANOMALY,
                    order_id=order.order_id,
                    charge_id=charge.item_id,
                    patient_id=patient_data.patient_id,
                    description=f"计费时间({charge.charge_time.strftime('%Y-%m-%d %H:%M')})早于医嘱时间({order.order_time.strftime('%Y-%m-%d %H:%M')})，相差{days_diff}天",
                    severity=self.severity,
                    details={
                        "order_item_name": order.item_name,
                        "order_item_code": order.item_code,
                        "order_time": order.order_time.isoformat(),
                        "charge_item_name": charge.item_name,
                        "charge_item_code": charge.item_code,
                        "charge_time": charge.charge_time.isoformat(),
                        "time_diff_days": days_diff,
                        "time_diff_hours": time_diff.total_seconds() / 3600,
                    }
                )
                anomalies.append(anomaly)
                logger.debug(f"检测到计费早于医嘱异常: 医嘱{order.order_id} vs 计费{charge.item_id}")

        return anomalies


class LargeTimeGapRule(Rule):
    """
    规则：医嘱与计费时间差过大
    医嘱时间和计费时间相差超过合理范围（默认30天）
    """

    # 默认最大时间差（天）
    DEFAULT_MAX_GAP_DAYS = 30

    def __init__(self, max_gap_days: float = DEFAULT_MAX_GAP_DAYS):
        super().__init__(
            name="LargeTimeGapRule",
            description="医嘱与计费时间差过大 - 超过合理范围",
            severity=Severity.MEDIUM
        )
        self.max_gap_days = max_gap_days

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

            # 计算时间差的绝对值
            time_diff = abs((charge.charge_time - order.order_time).total_seconds())
            days_diff = time_diff / (24 * 3600)

            # 检查是否超过最大时间差
            if days_diff > self.max_gap_days:
                # 判断严重程度
                if days_diff > 90:
                    severity = Severity.CRITICAL
                elif days_diff > 60:
                    severity = Severity.HIGH
                elif days_diff > 45:
                    severity = Severity.MEDIUM
                else:
                    severity = Severity.LOW

                anomaly = Anomaly(
                    anomaly_type=AnomalyType.TIME_ANOMALY,
                    order_id=order.order_id,
                    charge_id=charge.item_id,
                    patient_id=patient_data.patient_id,
                    description=f"医嘱时间与计费时间相差{days_diff:.1f}天，超过合理范围({self.max_gap_days}天)",
                    severity=severity,
                    details={
                        "order_item_name": order.item_name,
                        "order_item_code": order.item_code,
                        "order_time": order.order_time.isoformat(),
                        "charge_item_name": charge.item_name,
                        "charge_item_code": charge.item_code,
                        "charge_time": charge.charge_time.isoformat(),
                        "time_diff_days": round(days_diff, 2),
                        "time_diff_hours": round(time_diff / 3600, 2),
                        "max_allowed_days": self.max_gap_days,
                    }
                )
                anomalies.append(anomaly)
                logger.debug(f"检测到时间差过大异常: 医嘱{order.order_id} vs 计费{charge.item_id}, 相差{days_diff:.1f}天")

        return anomalies


class RetroactiveChargeRule(Rule):
    """
    规则：出院后补计费
    计费时间距离最后一次医嘱时间过长（超过合理补计周期）
    主要针对已出院患者的补计费情况
    """

    # 默认认为出院后补计费的时间阈值（天）
    DEFAULT_DISCHARGE_GAP_DAYS = 7

    def __init__(self, discharge_gap_days: float = DEFAULT_DISCHARGE_GAP_DAYS):
        super().__init__(
            name="RetroactiveChargeRule",
            description="出院后补计费 - 时间异常",
            severity=Severity.HIGH
        )
        self.discharge_gap_days = discharge_gap_days

    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        anomalies = []

        if not patient_data.orders:
            return anomalies

        # 获取该患者最新的医嘱时间
        latest_order_time = max(order.order_time for order in patient_data.orders)

        # 获取该患者的最早和最晚计费时间
        if not patient_data.charges:
            return anomalies

        earliest_charge_time = min(charge.charge_time for charge in patient_data.charges)
        latest_charge_time = max(charge.charge_time for charge in patient_data.charges)

        # 检查是否存在出院后补计费的情况
        # 场景1：计费时间远早于最后医嘱（可能是补计之前的费用）
        # 场景2：计费时间远晚于最后医嘱（可能是出院后补计费）
        for charge in patient_data.charges:
            # 计算计费与最后医嘱的时间差
            gap_from_last_order = (charge.charge_time - latest_order_time).total_seconds() / (24 * 3600)

            # 如果计费时间在最后医嘱之后7天以上，且计费时间在最早医嘱之前30天以上
            # 这种模式可能表示补计费
            if gap_from_last_order > self.discharge_gap_days:
                gap_from_first_order = (earliest_charge_time - patient_data.orders[0].order_time).total_seconds() / (24 * 3600)

                # 如果整个计费周期相对医嘱周期有异常延迟
                if gap_from_first_order > 30 and latest_charge_time > latest_order_time + timedelta(days=self.discharge_gap_days):
                    anomaly = Anomaly(
                        anomaly_type=AnomalyType.TIME_ANOMALY,
                        order_id=None,
                        charge_id=charge.item_id,
                        patient_id=patient_data.patient_id,
                        description=f"计费【{charge.item_name}】可能在患者出院后补计，最后医嘱时间{latest_order_time.strftime('%Y-%m-%d')}，计费时间{charge.charge_time.strftime('%Y-%m-%d')}，间隔{gap_from_last_order:.1f}天",
                        severity=self.severity,
                        details={
                            "charge_item_name": charge.item_name,
                            "charge_item_code": charge.item_code,
                            "charge_time": charge.charge_time.isoformat(),
                            "latest_order_time": latest_order_time.isoformat(),
                            "earliest_order_time": patient_data.orders[0].order_time.isoformat(),
                            "gap_days": round(gap_from_last_order, 2),
                            "charge_quantity": charge.quantity,
                            "charge_total_cost": charge.total_cost,
                        }
                    )
                    anomalies.append(anomaly)
                    logger.debug(f"检测到出院后补计费异常: 计费{charge.item_id}, 间隔{gap_from_last_order:.1f}天")

        return anomalies


class OrderChargeSequenceRule(Rule):
    """
    规则：医嘱计费顺序异常
    检查同类项目医嘱和计费的时间顺序是否合理
    """

    def __init__(self):
        super().__init__(
            name="OrderChargeSequenceRule",
            description="医嘱计费顺序异常",
            severity=Severity.MEDIUM
        )

    def check(
        self,
        patient_data: PatientData,
        match_results: List[MatchResult]
    ) -> List[Anomaly]:
        anomalies = []

        # 按项目编码分组，检查同编码项目的时间顺序
        order_by_code = {}
        for order in patient_data.orders:
            if order.item_code not in order_by_code:
                order_by_code[order.item_code] = []
            order_by_code[order.item_code].append(order)

        charge_by_code = {}
        for charge in patient_data.charges:
            if charge.item_code not in charge_by_code:
                charge_by_code[charge.item_code] = []
            charge_by_code[charge.item_code].append(charge)

        # 检查同编码项目的顺序
        for code in set(list(order_by_code.keys()) + list(charge_by_code.keys())):
            orders = order_by_code.get(code, [])
            charges = charge_by_code.get(code, [])

            if not orders or not charges:
                continue

            # 检查每个计费是否都有对应的在前的医嘱
            for charge in charges:
                # 查找计费之前的医嘱
                valid_order_found = False
                for order in orders:
                    # 医嘱时间应该在计费时间之前或同一天
                    if order.order_time <= charge.charge_time + timedelta(minutes=1):
                        valid_order_found = True
                        break

                if not valid_order_found:
                    # 所有医嘱都在计费之后
                    earliest_order = min(orders, key=lambda o: o.order_time)
                    anomaly = Anomaly(
                        anomaly_type=AnomalyType.TIME_ANOMALY,
                        order_id=earliest_order.order_id,
                        charge_id=charge.item_id,
                        patient_id=patient_data.patient_id,
                        description=f"计费【{charge.item_name}】(编码:{code})的所有可能对应医嘱都在计费时间之后，存在时间顺序异常",
                        severity=self.severity,
                        details={
                            "charge_item_name": charge.item_name,
                            "charge_item_code": code,
                            "charge_time": charge.charge_time.isoformat(),
                            "earliest_order_time": earliest_order.order_time.isoformat(),
                            "order_count": len(orders),
                            "charge_count": len(charges),
                        }
                    )
                    anomalies.append(anomaly)
                    logger.debug(f"检测到医嘱计费顺序异常: 代码{code}")

        return anomalies


# ============================================================
# 时间规则工厂
# ============================================================

def create_time_rules() -> List[Rule]:
    """
    创建所有时间逻辑规则

    返回:
        时间逻辑规则列表
    """
    return [
        ChargeBeforeOrderRule(),
        LargeTimeGapRule(),
        RetroactiveChargeRule(),
        OrderChargeSequenceRule(),
    ]


def create_time_rules_with_config(
    max_gap_days: float = 30,
    discharge_gap_days: float = 7
) -> List[Rule]:
    """
    根据配置创建时间逻辑规则

    参数:
        max_gap_days: 医嘱与计费最大时间差（天）
        discharge_gap_days: 出院后补计费认定阈值（天）

    返回:
        配置好的时间逻辑规则列表
    """
    return [
        ChargeBeforeOrderRule(),
        LargeTimeGapRule(max_gap_days=max_gap_days),
        RetroactiveChargeRule(discharge_gap_days=discharge_gap_days),
        OrderChargeSequenceRule(),
    ]