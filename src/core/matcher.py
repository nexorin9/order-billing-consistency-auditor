"""
医嘱-计费精确匹配引擎
实现基于编码和时间窗口的精确匹配算法
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional, Set
from collections import defaultdict

from .models import (
    OrderRecord, ChargeItem, MatchResult, MatchType,
    PatientData
)


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MatchingStatistics:
    """匹配统计信息"""

    def __init__(self):
        self.total_orders: int = 0
        self.total_charges: int = 0
        self.matched_by_code: int = 0
        self.matched_by_id: int = 0
        self.matched_by_time_window: int = 0
        self.unmatched_orders: int = 0
        self.unmatched_charges: int = 0
        self.match_rate: float = 0.0

    def calculate_rate(self):
        """计算匹配率"""
        if self.total_orders > 0:
            total_matched = self.matched_by_code + self.matched_by_id + self.matched_by_time_window
            self.match_rate = round(total_matched / self.total_orders * 100, 2)

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "total_orders": self.total_orders,
            "total_charges": self.total_charges,
            "matched_by_code": self.matched_by_code,
            "matched_by_id": self.matched_by_id,
            "matched_by_time_window": self.matched_by_time_window,
            "total_matched": self.matched_by_code + self.matched_by_id + self.matched_by_time_window,
            "unmatched_orders": self.unmatched_orders,
            "unmatched_charges": self.unmatched_charges,
            "match_rate": self.match_rate,
        }


def exact_match_by_code(
    order: OrderRecord,
    charges: List[ChargeItem]
) -> Tuple[Optional[MatchResult], List[ChargeItem]]:
    """
    通过 item_code 精确匹配

    参数:
        order: 医嘱记录
        charges: 可用的计费列表

    返回:
        (匹配结果, 剩余未匹配计费列表)
    """
    unmatched_charges = []

    for charge in charges:
        if charge.item_code == order.item_code:
            # 找到精确匹配
            match_result = MatchResult(
                order_id=order.order_id,
                charge_id=charge.item_id,
                match_type=MatchType.EXACT_CODE,
                confidence=1.0,
                match_reason=f"项目编码精确匹配: {order.item_code}",
                order_record=order,
                charge_item=charge,
            )
            logger.debug(f"编码匹配: 医嘱{order.order_id} <-> 计费{charge.item_id}")
            return match_result, unmatched_charges + charges[charges.index(charge) + 1:]

        unmatched_charges.append(charge)

    return None, charges


def exact_match_by_id(
    order: OrderRecord,
    charges: List[ChargeItem]
) -> Tuple[Optional[MatchResult], List[ChargeItem]]:
    """
    通过 order_id 关联字段匹配

    参数:
        order: 医嘱记录
        charges: 可用的计费列表

    返回:
        (匹配结果, 剩余未匹配计费列表)
    """
    unmatched_charges = []

    for charge in charges:
        # 如果计费记录有关联的order_id，且与当前医嘱ID匹配
        if charge.order_id and charge.order_id == order.order_id:
            match_result = MatchResult(
                order_id=order.order_id,
                charge_id=charge.item_id,
                match_type=MatchType.EXACT_ID,
                confidence=1.0,
                match_reason=f"医嘱ID关联匹配: {order.order_id}",
                order_record=order,
                charge_item=charge,
            )
            logger.debug(f"ID匹配: 医嘱{order.order_id} <-> 计费{charge.item_id}")
            return match_result, unmatched_charges + charges[charges.index(charge) + 1:]

        unmatched_charges.append(charge)

    return None, charges


def time_window_match(
    order: OrderRecord,
    charges: List[ChargeItem],
    window_days: int = 7
) -> Tuple[Optional[MatchResult], List[ChargeItem]]:
    """
    时间窗口内匹配：医嘱时间后的window_days天内，相同项目编码的计费

    参数:
        order: 医嘱记录
        charges: 可用的计费列表
        window_days: 时间窗口天数

    返回:
        (匹配结果, 剩余未匹配计费列表)
    """
    unmatched_charges = []
    window_delta = timedelta(days=window_days)

    for charge in charges:
        # 检查时间窗口
        time_diff = charge.charge_time - order.order_time

        if time_diff >= timedelta(0) and time_diff <= window_delta:
            # 在时间窗口内，检查项目编码是否相同
            if charge.item_code == order.item_code:
                match_result = MatchResult(
                    order_id=order.order_id,
                    charge_id=charge.item_id,
                    match_type=MatchType.TIME_WINDOW,
                    confidence=0.95,
                    match_reason=f"时间窗口({window_days}天)内编码匹配: 医嘱时间{order.order_time}, 计费时间{charge.charge_time}",
                    order_record=order,
                    charge_item=charge,
                )
                logger.debug(f"时间窗口匹配: 医嘱{order.order_id} <-> 计费{charge.item_id} (差{time_diff.days}天)")
                return match_result, unmatched_charges + charges[charges.index(charge) + 1:]

        unmatched_charges.append(charge)

    return None, charges


def match_patient_orders(
    orders: List[OrderRecord],
    charges: List[ChargeItem]
) -> Tuple[List[MatchResult], List[OrderRecord], List[ChargeItem]]:
    """
    按患者ID分组后的批量匹配流程

    参数:
        orders: 医嘱列表
        charges: 计费列表

    返回:
        (匹配结果列表, 未匹配医嘱列表, 未匹配计费列表)
    """
    match_results: List[MatchResult] = []
    unmatched_orders: List[OrderRecord] = []
    unmatched_charges: List[ChargeItem] = list(charges)  # 复制列表

    # 按项目编码建立索引，加速匹配
    charges_by_code: Dict[str, List[ChargeItem]] = defaultdict(list)
    for charge in unmatched_charges:
        charges_by_code[charge.item_code].append(charge)

    for order in orders:
        matched = False
        remaining_charges: List[ChargeItem] = []

        # 策略1: 通过 order_id 关联字段匹配
        result, unmatched_charges = exact_match_by_id(order, unmatched_charges)
        if result:
            match_results.append(result)
            matched = True
            logger.info(f"订单匹配(ID): {order.order_id} -> {result.charge_id}")
            continue

        # 策略2: 通过 item_code 精确匹配
        result, unmatched_charges = exact_match_by_code(order, unmatched_charges)
        if result:
            match_results.append(result)
            matched = True
            logger.info(f"订单匹配(编码): {order.order_id} -> {result.charge_id}")
            continue

        # 策略3: 时间窗口匹配
        result, unmatched_charges = time_window_match(order, unmatched_charges)
        if result:
            match_results.append(result)
            matched = True
            logger.info(f"订单匹配(时间窗口): {order.order_id} -> {result.charge_id}")
            continue

        if not matched:
            unmatched_orders.append(order)

    return match_results, unmatched_orders, unmatched_charges


def match_all_patients(
    patient_data_dict: Dict[str, PatientData]
) -> Tuple[List[MatchResult], MatchingStatistics]:
    """
    对所有患者数据进行匹配

    参数:
        patient_data_dict: {patient_id: PatientData}

    返回:
        (所有匹配结果列表, 匹配统计信息)
    """
    all_match_results: List[MatchResult] = []
    stats = MatchingStatistics()

    for patient_id, patient_data in patient_data_dict.items():
        logger.info(f"开始匹配患者 {patient_id} 的数据: {len(patient_data.orders)} 条医嘱, {len(patient_data.charges)} 条计费")

        stats.total_orders += len(patient_data.orders)
        stats.total_charges += len(patient_data.charges)

        # 执行匹配
        match_results, unmatched_orders, unmatched_charges = match_patient_orders(
            patient_data.orders,
            patient_data.charges
        )

        # 统计各类匹配
        for result in match_results:
            all_match_results.append(result)
            if result.match_type == MatchType.EXACT_CODE:
                stats.matched_by_code += 1
            elif result.match_type == MatchType.EXACT_ID:
                stats.matched_by_id += 1
            elif result.match_type == MatchType.TIME_WINDOW:
                stats.matched_by_time_window += 1

        stats.unmatched_orders += len(unmatched_orders)
        stats.unmatched_charges += len(unmatched_charges)

        # 更新患者数据
        patient_data.match_results = match_results

        logger.info(f"患者 {patient_id} 匹配完成: {len(match_results)} 匹配, {len(unmatched_orders)} 未匹配医嘱, {len(unmatched_charges)} 未匹配计费")

    # 计算总体匹配率
    stats.calculate_rate()
    logger.info(f"总体匹配统计: 匹配率 {stats.match_rate}%, 匹配 {stats.matched_by_code + stats.matched_by_id + stats.matched_by_time_window} 条")

    return all_match_results, stats


def get_match_coverage(
    match_results: List[MatchResult],
    total_orders: int,
    total_charges: int
) -> Dict[str, float]:
    """
    获取匹配覆盖率统计

    参数:
        match_results: 匹配结果列表
        total_orders: 总医嘱数
        total_charges: 总计费数

    返回:
        覆盖率统计字典
    """
    matched_order_ids = set(r.order_id for r in match_results)
    matched_charge_ids = set(r.charge_id for r in match_results)

    return {
        "order_coverage": round(len(matched_order_ids) / total_orders * 100, 2) if total_orders > 0 else 0.0,
        "charge_coverage": round(len(matched_charge_ids) / total_charges * 100, 2) if total_charges > 0 else 0.0,
        "matched_orders": len(matched_order_ids),
        "matched_charges": len(matched_charge_ids),
        "total_orders": total_orders,
        "total_charges": total_charges,
    }


class MatcherEngine:
    """匹配引擎类：整合所有匹配策略"""

    def __init__(self, time_window_days: int = 7):
        self.time_window_days = time_window_days
        self.match_results: List[MatchResult] = []
        self.statistics = MatchingStatistics()

    def match(self, patient_data_dict: Dict[str, PatientData]) -> List[MatchResult]:
        """
        执行匹配

        参数:
            patient_data_dict: 患者数据字典

        返回:
            匹配结果列表
        """
        self.match_results, self.statistics = match_all_patients(patient_data_dict)
        return self.match_results

    def get_unmatched_orders(self, patient_data_dict: Dict[str, PatientData]) -> List[OrderRecord]:
        """获取所有未匹配医嘱"""
        unmatched = []
        for patient_data in patient_data_dict.values():
            matched_order_ids = set(r.order_id for r in patient_data.match_results)
            for order in patient_data.orders:
                if order.order_id not in matched_order_ids:
                    unmatched.append(order)
        return unmatched

    def get_unmatched_charges(self, patient_data_dict: Dict[str, PatientData]) -> List[ChargeItem]:
        """获取所有未匹配计费"""
        unmatched = []
        for patient_data in patient_data_dict.values():
            matched_charge_ids = set(r.charge_id for r in patient_data.match_results)
            for charge in patient_data.charges:
                if charge.item_id not in matched_charge_ids:
                    unmatched.append(charge)
        return unmatched

    def get_statistics(self) -> MatchingStatistics:
        """获取匹配统计"""
        return self.statistics