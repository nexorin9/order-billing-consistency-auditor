"""
数据导入模块
实现医嘱数据和计费数据的CSV导入功能
"""

import csv
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from .models import OrderRecord, ChargeItem, PatientData


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 必需的CSV列定义
ORDER_REQUIRED_COLUMNS = [
    "order_id", "patient_id", "order_time", "dept",
    "order_type", "item_code", "item_name"
]

ORDER_OPTIONAL_COLUMNS = [
    "dosage", "dosage_unit", "frequency", "unit", "price", "total_price"
]

CHARGE_REQUIRED_COLUMNS = [
    "item_id", "patient_id", "charge_time", "item_code",
    "item_name", "unit_price", "quantity", "total_cost"
]

CHARGE_OPTIONAL_COLUMNS = [
    "order_id", "dept", "operator"
]

# 支持的日期格式列表
DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H",
    "%Y-%m-%d",
    "%Y/%m/%d %H:%M:%S",
    "%Y/%m/%d %H:%M",
    "%Y/%m/%d",
    "%Y%m%d",
    "%Y%m%d%H%M%S",
]


def parse_date(date_str: str) -> Optional[datetime]:
    """
    解析日期字符串为datetime对象
    支持多种常见日期格式
    """
    if not date_str or date_str.strip() == "":
        return None

    date_str = date_str.strip()

    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    logger.warning(f"无法解析日期: {date_str}")
    return None


def clean_string(value: Any) -> str:
    """清洗字符串：去除首尾空格"""
    if value is None:
        return ""
    return str(value).strip()


def parse_float(value: Any, default: float = 0.0) -> float:
    """解析浮点数"""
    if value is None or str(value).strip() == "":
        return default
    try:
        return float(str(value).strip())
    except (ValueError, TypeError):
        return default


def validate_order_columns(headers: List[str]) -> Tuple[bool, List[str]]:
    """
    验证医嘱CSV列名是否合法
    返回: (是否通过, 缺失的必需列)
    """
    headers_lower = [h.lower().strip() for h in headers]
    missing = []
    for col in ORDER_REQUIRED_COLUMNS:
        if col.lower() not in headers_lower:
            missing.append(col)
    return len(missing) == 0, missing


def validate_charge_columns(headers: List[str]) -> Tuple[bool, List[str]]:
    """
    验证计费CSV列名是否合法
    返回: (是否通过, 缺失的必需列)
    """
    headers_lower = [h.lower().strip() for h in headers]
    missing = []
    for col in CHARGE_REQUIRED_COLUMNS:
        if col.lower() not in headers_lower:
            missing.append(col)
    return len(missing) == 0, missing


def normalize_headers(headers: List[str]) -> Dict[str, int]:
    """
    将CSV headers标准化为小写映射
    返回: {normalized_name: column_index}
    """
    return {h.lower().strip(): i for i, h in enumerate(headers)}


def load_orders_from_csv(csv_path: str) -> List[OrderRecord]:
    """
    从CSV文件加载HIS医嘱数据

    参数:
        csv_path: CSV文件路径

    返回:
        OrderRecord列表

    CSV格式要求（必需列）:
        order_id, patient_id, order_time, dept, order_type, item_code, item_name
    可选列:
        dosage, dosage_unit, frequency, unit, price, total_price

    示例:
        order_id,patient_id,order_time,dept,order_type,item_code,item_name,dosage
        ORD001,P001,2024-01-15 10:30:00,内科,药品,C001,阿莫西林胶囊,0.5
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"医嘱CSV文件不存在: {csv_path}")

    orders: List[OrderRecord] = []
    errors: List[str] = []

    logger.info(f"开始加载医嘱数据: {csv_path}")

    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        headers = next(reader, None)

        if not headers:
            raise ValueError("CSV文件为空或格式错误")

        header_map = normalize_headers(headers)

        # 验证必需列
        valid, missing = validate_order_columns(headers)
        if not valid:
            raise ValueError(f"医嘱CSV缺少必需列: {', '.join(missing)}")

        for row_num, row in enumerate(reader, start=2):
            try:
                # 获取必需字段
                order_id = clean_string(row[header_map["order_id"]])
                patient_id = clean_string(row[header_map["patient_id"]])
                order_time_str = clean_string(row[header_map["order_time"]])
                dept = clean_string(row[header_map["dept"]])
                order_type = clean_string(row[header_map["order_type"]])
                item_code = clean_string(row[header_map["item_code"]])
                item_name = clean_string(row[header_map["item_name"]])

                # 解析日期
                order_time = parse_date(order_time_str)
                if order_time is None:
                    errors.append(f"行{row_num}: 无法解析医嘱时间 '{order_time_str}'")
                    continue

                # 获取可选字段
                dosage = parse_float(row[header_map["dosage"]]) if "dosage" in header_map else 0.0
                dosage_unit = clean_string(row[header_map["dosage_unit"]]) if "dosage_unit" in header_map else ""
                frequency = clean_string(row[header_map["frequency"]]) if "frequency" in header_map else ""
                unit = clean_string(row[header_map["unit"]]) if "unit" in header_map else ""
                price = parse_float(row[header_map["price"]]) if "price" in header_map else 0.0
                total_price = parse_float(row[header_map["total_price"]]) if "total_price" in header_map else 0.0

                order = OrderRecord(
                    order_id=order_id,
                    patient_id=patient_id,
                    order_time=order_time,
                    dept=dept,
                    order_type=order_type,
                    item_code=item_code,
                    item_name=item_name,
                    dosage=dosage,
                    dosage_unit=dosage_unit,
                    frequency=frequency,
                    unit=unit,
                    price=price,
                    total_price=total_price,
                )
                orders.append(order)

            except IndexError:
                errors.append(f"行{row_num}: 列数不匹配")
            except Exception as e:
                errors.append(f"行{row_num}: {str(e)}")

    if errors:
        logger.warning(f"加载医嘱数据时出现 {len(errors)} 个错误:")
        for err in errors[:10]:  # 只显示前10个错误
            logger.warning(f"  {err}")
        if len(errors) > 10:
            logger.warning(f"  ... 还有 {len(errors) - 10} 个错误")

    logger.info(f"成功加载 {len(orders)} 条医嘱记录")
    return orders


def load_charges_from_csv(csv_path: str) -> List[ChargeItem]:
    """
    从CSV文件加载医保计费明细数据

    参数:
        csv_path: CSV文件路径

    返回:
        ChargeItem列表

    CSV格式要求（必需列）:
        item_id, patient_id, charge_time, item_code, item_name, unit_price, quantity, total_cost
    可选列:
        order_id, dept, operator

    示例:
        item_id,patient_id,charge_time,item_code,item_name,unit_price,quantity,total_cost
        CHG001,P001,2024-01-15 10:35:00,C001,阿莫西林胶囊,0.5,1,0.5
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"计费CSV文件不存在: {csv_path}")

    charges: List[ChargeItem] = []
    errors: List[str] = []

    logger.info(f"开始加载计费数据: {csv_path}")

    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        headers = next(reader, None)

        if not headers:
            raise ValueError("CSV文件为空或格式错误")

        header_map = normalize_headers(headers)

        # 验证必需列
        valid, missing = validate_charge_columns(headers)
        if not valid:
            raise ValueError(f"计费CSV缺少必需列: {', '.join(missing)}")

        for row_num, row in enumerate(reader, start=2):
            try:
                # 获取必需字段
                item_id = clean_string(row[header_map["item_id"]])
                patient_id = clean_string(row[header_map["patient_id"]])
                charge_time_str = clean_string(row[header_map["charge_time"]])
                item_code = clean_string(row[header_map["item_code"]])
                item_name = clean_string(row[header_map["item_name"]])
                unit_price = parse_float(row[header_map["unit_price"]])
                quantity = parse_float(row[header_map["quantity"]])
                total_cost = parse_float(row[header_map["total_cost"]])

                # 解析日期
                charge_time = parse_date(charge_time_str)
                if charge_time is None:
                    errors.append(f"行{row_num}: 无法解析计费时间 '{charge_time_str}'")
                    continue

                # 获取可选字段
                order_id = clean_string(row[header_map["order_id"]]) if "order_id" in header_map else None
                dept = clean_string(row[header_map["dept"]]) if "dept" in header_map else ""
                operator = clean_string(row[header_map["operator"]]) if "operator" in header_map else ""

                charge = ChargeItem(
                    item_id=item_id,
                    patient_id=patient_id,
                    charge_time=charge_time,
                    item_code=item_code,
                    item_name=item_name,
                    unit_price=unit_price,
                    quantity=quantity,
                    total_cost=total_cost,
                    order_id=order_id if order_id else None,
                    dept=dept,
                    operator=operator,
                )
                charges.append(charge)

            except IndexError:
                errors.append(f"行{row_num}: 列数不匹配")
            except Exception as e:
                errors.append(f"行{row_num}: {str(e)}")

    if errors:
        logger.warning(f"加载计费数据时出现 {len(errors)} 个错误:")
        for err in errors[:10]:
            logger.warning(f"  {err}")
        if len(errors) > 10:
            logger.warning(f"  ... 还有 {len(errors) - 10} 个错误")

    logger.info(f"成功加载 {len(charges)} 条计费记录")
    return charges


def group_orders_by_patient(orders: List[OrderRecord]) -> Dict[str, List[OrderRecord]]:
    """
    按患者ID分组医嘱记录

    参数:
        orders: 医嘱记录列表

    返回:
        {patient_id: [OrderRecord列表]}
    """
    grouped: Dict[str, List[OrderRecord]] = {}
    for order in orders:
        if order.patient_id not in grouped:
            grouped[order.patient_id] = []
        grouped[order.patient_id].append(order)

    logger.info(f"医嘱数据按患者分组: {len(grouped)} 位患者")
    return grouped


def group_charges_by_patient(charges: List[ChargeItem]) -> Dict[str, List[ChargeItem]]:
    """
    按患者ID分组计费记录

    参数:
        charges: 计费记录列表

    返回:
        {patient_id: [ChargeItem列表]}
    """
    grouped: Dict[str, List[ChargeItem]] = {}
    for charge in charges:
        if charge.patient_id not in grouped:
            grouped[charge.patient_id] = []
        grouped[charge.patient_id].append(charge)

    logger.info(f"计费数据按患者分组: {len(grouped)} 位患者")
    return grouped


def create_patient_data(
    patient_id: str,
    orders: List[OrderRecord],
    charges: List[ChargeItem]
) -> PatientData:
    """
    为指定患者创建PatientData对象

    参数:
        patient_id: 患者ID
        orders: 该患者的医嘱记录
        charges: 该患者的计费记录

    返回:
        PatientData对象
    """
    return PatientData(
        patient_id=patient_id,
        orders=orders,
        charges=charges,
        match_results=[],
        anomalies=[],
    )


def load_all_patient_data(
    orders_csv: str,
    charges_csv: str
) -> Dict[str, PatientData]:
    """
    加载并整合所有患者数据

    参数:
        orders_csv: 医嘱CSV文件路径
        charges_csv: 计费CSV文件路径

    返回:
        {patient_id: PatientData}
    """
    # 加载数据
    orders = load_orders_from_csv(orders_csv)
    charges = load_charges_from_csv(charges_csv)

    # 按患者分组
    orders_by_patient = group_orders_by_patient(orders)
    charges_by_patient = group_charges_by_patient(charges)

    # 合并所有患者ID
    all_patient_ids = set(orders_by_patient.keys()) | set(charges_by_patient.keys())

    # 创建PatientData字典
    patient_data: Dict[str, PatientData] = {}
    for pid in all_patient_ids:
        patient_orders = orders_by_patient.get(pid, [])
        patient_charges = charges_by_patient.get(pid, [])
        patient_data[pid] = create_patient_data(pid, patient_orders, patient_charges)

    logger.info(f"共加载 {len(patient_data)} 位患者的数据")
    return patient_data
