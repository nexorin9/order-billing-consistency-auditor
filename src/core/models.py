"""
核心数据模型定义
定义医嘱记录、计费明细、匹配结果等核心数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any


class MatchType(Enum):
    """匹配类型枚举"""
    EXACT_CODE = "exact_code"           # 通过编码精确匹配
    EXACT_ID = "exact_id"               # 通过ID关联匹配
    TIME_WINDOW = "time_window"         # 时间窗口内匹配
    FUZZY_NAME = "fuzzy_name"           # 名称模糊匹配
    MAPPED = "mapped"                   # 通过映射表匹配
    UNMATCHED = "unmatched"             # 未匹配


class AnomalyType(Enum):
    """异常类型枚举"""
    ORDER_WITHOUT_CHARGE = "order_without_charge"  # 开了没计
    CHARGE_WITHOUT_ORDER = "charge_without_order"  # 计了没开
    QUANTITY_MISMATCH = "quantity_mismatch"        # 量不匹配
    CODE_MISMATCH = "code_mismatch"                # 码不匹配
    TIME_ANOMALY = "time_anomaly"                  # 时间异常


class Severity(Enum):
    """严重程度枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class OrderRecord:
    """
    医嘱记录
    表示HIS系统中的医嘱数据
    """
    order_id: str                           # 医嘱ID
    patient_id: str                         # 患者ID
    order_time: datetime                    # 医嘱时间
    dept: str                               # 科室
    order_type: str                         # 医嘱类型（药品/检查/检验等）
    item_code: str                          # 项目编码
    item_name: str                          # 项目名称
    dosage: float                           # 剂量
    dosage_unit: str = ""                   # 剂量单位
    frequency: str = ""                     # 频次
    unit: str = ""                          # 单位
    price: float = 0.0                     # 单价
    total_price: float = 0.0                # 总价

    def __post_init__(self):
        """数据验证"""
        if not self.order_id:
            raise ValueError("order_id不能为空")
        if not self.patient_id:
            raise ValueError("patient_id不能为空")
        if not isinstance(self.order_time, datetime):
            raise ValueError("order_time必须是datetime对象")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "order_id": self.order_id,
            "patient_id": self.patient_id,
            "order_time": self.order_time.isoformat(),
            "dept": self.dept,
            "order_type": self.order_type,
            "item_code": self.item_code,
            "item_name": self.item_name,
            "dosage": self.dosage,
            "dosage_unit": self.dosage_unit,
            "frequency": self.frequency,
            "unit": self.unit,
            "price": self.price,
            "total_price": self.total_price,
        }


@dataclass
class ChargeItem:
    """
    计费明细
    表示医保/医院计费系统中的计费记录
    """
    item_id: str                            # 计费ID
    patient_id: str                         # 患者ID
    charge_time: datetime                   # 计费时间
    item_code: str                          # 项目编码
    item_name: str                          # 项目名称
    unit_price: float                       # 单价
    quantity: float                         # 数量
    total_cost: float                       # 总费用
    order_id: Optional[str] = None          # 关联医嘱ID（如果有）
    dept: str = ""                          # 执行科室
    operator: str = ""                      # 操作人

    def __post_init__(self):
        """数据验证"""
        if not self.item_id:
            raise ValueError("item_id不能为空")
        if not self.patient_id:
            raise ValueError("patient_id不能为空")
        if not isinstance(self.charge_time, datetime):
            raise ValueError("charge_time必须是datetime对象")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "item_id": self.item_id,
            "patient_id": self.patient_id,
            "charge_time": self.charge_time.isoformat(),
            "item_code": self.item_code,
            "item_name": self.item_name,
            "unit_price": self.unit_price,
            "quantity": self.quantity,
            "total_cost": self.total_cost,
            "order_id": self.order_id,
            "dept": self.dept,
            "operator": self.operator,
        }


@dataclass
class MatchResult:
    """
    匹配结果
    表示医嘱与计费的匹配情况
    """
    order_id: str                            # 医嘱ID
    charge_id: str                           # 计费ID
    match_type: MatchType                    # 匹配类型
    confidence: float                        # 置信度 (0.0-1.0)
    match_reason: str = ""                   # 匹配原因
    order_record: Optional[OrderRecord] = None  # 关联的医嘱记录
    charge_item: Optional[ChargeItem] = None     # 关联的计费记录

    def __post_init__(self):
        """数据验证"""
        if not self.order_id:
            raise ValueError("order_id不能为空")
        if not self.charge_id:
            raise ValueError("charge_id不能为空")
        if not isinstance(self.match_type, MatchType):
            raise ValueError("match_type必须是MatchType枚举")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence必须在0.0-1.0之间")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "order_id": self.order_id,
            "charge_id": self.charge_id,
            "match_type": self.match_type.value,
            "confidence": self.confidence,
            "match_reason": self.match_reason,
        }


@dataclass
class Anomaly:
    """
    异常记录
    表示检测出的计费异常
    """
    anomaly_type: AnomalyType                # 异常类型
    order_id: Optional[str] = None           # 关联医嘱ID
    charge_id: Optional[str] = None            # 关联计费ID
    description: str = ""                    # 异常描述
    severity: Severity = Severity.LOW        # 严重程度
    details: Dict[str, Any] = field(default_factory=dict)  # 详细信息
    patient_id: Optional[str] = None         # 患者ID

    def __post_init__(self):
        """数据验证"""
        if not isinstance(self.anomaly_type, AnomalyType):
            raise ValueError("anomaly_type必须是AnomalyType枚举")
        if not isinstance(self.severity, Severity):
            raise ValueError("severity必须是Severity枚举")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "anomaly_type": self.anomaly_type.value,
            "order_id": self.order_id,
            "charge_id": self.charge_id,
            "description": self.description,
            "severity": self.severity.value,
            "details": self.details,
            "patient_id": self.patient_id,
        }

    @property
    def severity_score(self) -> int:
        """获取严重程度分数（用于排序）"""
        severity_map = {
            Severity.LOW: 1,
            Severity.MEDIUM: 2,
            Severity.HIGH: 3,
            Severity.CRITICAL: 4
        }
        return severity_map.get(self.severity, 0)


@dataclass
class PatientData:
    """
    患者数据聚合
    用于按患者ID分组管理数据
    """
    patient_id: str
    orders: List[OrderRecord] = field(default_factory=list)
    charges: List[ChargeItem] = field(default_factory=list)
    match_results: List[MatchResult] = field(default_factory=list)
    anomalies: List[Anomaly] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "patient_id": self.patient_id,
            "order_count": len(self.orders),
            "charge_count": len(self.charges),
            "matched_count": len(self.match_results),
            "anomaly_count": len(self.anomalies),
        }


@dataclass
class AuditReport:
    """
    审计报告
    汇总整个审计结果
    """
    patient_id: str                          # 患者ID
    total_orders: int = 0                   # 总医嘱数
    total_charges: int = 0                   # 总计费数
    matched_count: int = 0                    # 匹配成功数
    unmatched_orders: int = 0                # 未匹配医嘱数
    unmatched_charges: int = 0               # 未匹配计费数
    anomalies: List[Anomaly] = field(default_factory=list)
    patient_orders: List[OrderRecord] = field(default_factory=list)
    patient_charges: List[ChargeItem] = field(default_factory=list)
    match_results: List[MatchResult] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self):
        """数据验证"""
        if not self.patient_id:
            raise ValueError("patient_id不能为空")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "patient_id": self.patient_id,
            "total_orders": self.total_orders,
            "total_charges": self.total_charges,
            "matched_count": self.matched_count,
            "unmatched_orders": self.unmatched_orders,
            "unmatched_charges": self.unmatched_charges,
            "anomaly_count": len(self.anomalies),
            "anomalies": [a.to_dict() for a in self.anomalies],
            "generated_at": self.generated_at.isoformat(),
        }

    @property
    def match_rate(self) -> float:
        """计算匹配率"""
        if self.total_orders == 0:
            return 0.0
        return round(self.matched_count / self.total_orders * 100, 2)

    @property
    def anomaly_rate(self) -> float:
        """计算异常率"""
        if self.total_orders == 0:
            return 0.0
        return round(len(self.anomalies) / self.total_orders * 100, 2)


@dataclass
class BatchAuditResult:
    """
    批量审计结果
    包含多个患者的审计结果汇总
    """
    total_patients: int = 0
    total_orders: int = 0
    total_charges: int = 0
    total_matched: int = 0
    total_anomalies: int = 0
    patient_reports: List[AuditReport] = field(default_factory=list)
    generated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "total_patients": self.total_patients,
            "total_orders": self.total_orders,
            "total_charges": self.total_charges,
            "total_matched": self.total_matched,
            "total_anomalies": self.total_anomalies,
            "overall_match_rate": self.overall_match_rate,
            "overall_anomaly_rate": self.overall_anomaly_rate,
            "patient_reports": [p.to_dict() for p in self.patient_reports],
            "generated_at": self.generated_at.isoformat(),
        }

    @property
    def overall_match_rate(self) -> float:
        """整体匹配率"""
        if self.total_orders == 0:
            return 0.0
        return round(self.total_matched / self.total_orders * 100, 2)

    @property
    def overall_anomaly_rate(self) -> float:
        """整体异常率"""
        if self.total_orders == 0:
            return 0.0
        return round(self.total_anomalies / self.total_orders * 100, 2)

    def add_patient_report(self, report: AuditReport):
        """添加患者报告并更新汇总统计"""
        self.patient_reports.append(report)
        self.total_patients += 1
        self.total_orders += report.total_orders
        self.total_charges += report.total_charges
        self.total_matched += report.matched_count
        self.total_anomalies += len(report.anomalies)
