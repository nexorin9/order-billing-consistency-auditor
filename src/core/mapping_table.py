"""
医嘱-计费编码映射表管理
实现医嘱编码与计费编码的映射表管理功能
"""

import csv
import logging
from datetime import datetime
from typing import Dict, List, Tuple, Optional, Set, Any
from collections import defaultdict
from pathlib import Path

from .models import OrderRecord, ChargeItem, MatchResult, MatchType

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 默认映射表：医嘱编码 -> 计费编码
DEFAULT_ORDER_TO_CHARGE_MAPPING: Dict[str, str] = {
    # 检查类
    "CT001": "CT01",      # CT检查
    "CT002": "CT02",      # CT增强
    "MRI001": "MRI01",    # MRI检查
    "MRI002": "MRI02",    # MRI增强
    "B超001": "B超01",    # B超检查
    "X光001": "X光01",    # X光检查
    "心电001": "心电01",  # 心电图

    # 检验类
    "血常001": "血常01",  # 血常规
    "尿常001": "尿常01",  # 尿常规
    "生化001": "生化01",  # 生化全套
    "血糖001": "血糖01",  # 血糖
    "血脂001": "血脂01",  # 血脂
    "肝功001": "肝功01",  # 肝功能
    "肾功001": "肾功01",  # 肾功能
    "凝血001": "凝血01",  # 凝血功能

    # 治疗类
    "输液001": "输液01",  # 静脉输液
    "注射001": "注射01",  # 注射
    "换药001": "换药01",  # 换药
    "拆线001": "拆线01",  # 拆线
    "吸氧001": "吸氧01",  # 吸氧
    "雾化001": "雾化01",  # 雾化

    # 护理类
    "护理001": "护理01",  # 护理
    "导尿001": "导尿01",  # 导尿
    "灌肠001": "灌肠01",  # 灌肠

    # 手术/操作类
    "胃镜001": "胃镜01",  # 胃镜
    "肠镜001": "肠镜01",  # 肠镜
    "手术001": "手术01",  # 手术
    "麻醉001": "麻醉01",  # 麻醉
}

# 反向映射表：计费编码 -> 医嘱编码
DEFAULT_CHARGE_TO_ORDER_MAPPING: Dict[str, str] = {
    v: k for k, v in DEFAULT_ORDER_TO_CHARGE_MAPPING.items()
}


class MappingVersion:
    """映射表版本信息"""

    def __init__(
        self,
        version: str,
        created_at: datetime,
        description: str = "",
        author: str = "system"
    ):
        self.version = version
        self.created_at = created_at
        self.description = description
        self.author = author

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "description": self.description,
            "author": self.author,
        }


class MappingTable:
    """
    医嘱-计费编码映射表
    管理医嘱编码与计费编码之间的映射关系
    """

    def __init__(
        self,
        order_to_charge: Optional[Dict[str, str]] = None,
        charge_to_order: Optional[Dict[str, str]] = None
    ):
        # 医嘱编码 -> 计费编码
        self.order_to_charge: Dict[str, str] = order_to_charge or dict(DEFAULT_ORDER_TO_CHARGE_MAPPING)
        # 计费编码 -> 医嘱编码
        self.charge_to_order: Dict[str, str] = charge_to_order or dict(DEFAULT_CHARGE_TO_ORDER_MAPPING)
        # 版本历史
        self.version_history: List[MappingVersion] = []
        # 当前版本
        self.current_version: Optional[MappingVersion] = None
        # 学习到的推荐映射
        self.learned_mappings: Dict[str, str] = {}

        # 初始化默认版本
        self._init_default_version()

    def _init_default_version(self):
        """初始化默认版本"""
        default_version = MappingVersion(
            version="1.0.0",
            created_at=datetime.now(),
            description="系统默认映射表",
            author="system"
        )
        self.version_history.append(default_version)
        self.current_version = default_version

    def get_charge_code(self, order_code: str) -> Optional[str]:
        """
        根据医嘱编码获取计费编码

        参数:
            order_code: 医嘱编码

        返回:
            计费编码（如果存在），否则返回None
        """
        return self.order_to_charge.get(order_code)

    def get_order_code(self, charge_code: str) -> Optional[str]:
        """
        根据计费编码获取医嘱编码

        参数:
            charge_code: 计费编码

        返回:
            医嘱编码（如果存在），否则返回None
        """
        return self.charge_to_order.get(charge_code)

    def add_mapping(self, order_code: str, charge_code: str, source: str = "manual"):
        """
        添加新的映射关系

        参数:
            order_code: 医嘱编码
            charge_code: 计费编码
            source: 来源（manual/custom/learned）
        """
        self.order_to_charge[order_code] = charge_code
        self.charge_to_order[charge_code] = order_code
        logger.info(f"添加映射: 医嘱{order_code} <-> 计费{charge_code} (来源: {source})")

    def remove_mapping(self, order_code: str) -> bool:
        """
        删除映射关系

        参数:
            order_code: 医嘱编码

        返回:
            是否成功删除
        """
        if order_code in self.order_to_charge:
            charge_code = self.order_to_charge[order_code]
            del self.order_to_charge[order_code]
            if charge_code in self.charge_to_order:
                del self.charge_to_order[charge_code]
            logger.info(f"删除映射: 医嘱{order_code}")
            return True
        return False

    def is_mapped(self, order_code: str) -> bool:
        """检查医嘱编码是否有映射"""
        return order_code in self.order_to_charge

    def is_charge_mapped(self, charge_code: str) -> bool:
        """检查计费编码是否有映射"""
        return charge_code in self.charge_to_order

    def get_all_mappings(self) -> List[Tuple[str, str]]:
        """获取所有映射关系"""
        return [(k, v) for k, v in self.order_to_charge.items()]

    def get_mapping_count(self) -> int:
        """获取映射数量"""
        return len(self.order_to_charge)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "order_to_charge": self.order_to_charge,
            "charge_to_order": self.charge_to_order,
            "current_version": self.current_version.to_dict() if self.current_version else None,
            "mapping_count": self.get_mapping_count(),
            "learned_mappings_count": len(self.learned_mappings),
        }


def load_custom_mapping(csv_path: str) -> MappingTable:
    """
    从CSV文件导入自定义映射表

    CSV格式：
    order_code,charge_code,description
    CT001,CT01,CT检查
    MRI001,MRI01,MRI检查

    参数:
        csv_path: CSV文件路径

    返回:
        加载了自定义映射的MappingTable对象
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"映射表文件不存在: {csv_path}")

    order_to_charge: Dict[str, str] = {}
    charge_to_order: Dict[str, str] = {}
    learned_mappings: Dict[str, str] = {}

    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            order_code = row.get('order_code', '').strip()
            charge_code = row.get('charge_code', '').strip()

            if order_code and charge_code:
                order_to_charge[order_code] = charge_code
                charge_to_order[charge_code] = order_code

                # 检查是否有来源标记
                source = row.get('source', '').strip().lower()
                if source == 'learned':
                    learned_mappings[order_code] = charge_code

    mapping_table = MappingTable(order_to_charge, charge_to_order)
    mapping_table.learned_mappings = learned_mappings

    # 添加版本信息
    version = MappingVersion(
        version=f"custom_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        created_at=datetime.now(),
        description=f"从CSV导入: {csv_path}",
        author="custom"
    )
    mapping_table.version_history.append(version)
    mapping_table.current_version = version

    logger.info(f"从CSV加载映射表: {len(order_to_charge)} 条映射")
    return mapping_table


def save_mapping(mapping: MappingTable, csv_path: str, include_learned: bool = False):
    """
    将映射表导出为CSV文件

    参数:
        mapping: MappingTable对象
        csv_path: 输出CSV文件路径
        include_learned: 是否包含学习到的映射
    """
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        # 写入表头
        writer.writerow(['order_code', 'charge_code', 'source', 'description'])

        # 写入内置映射
        for order_code, charge_code in DEFAULT_ORDER_TO_CHARGE_MAPPING.items():
            writer.writerow([order_code, charge_code, 'default', '系统内置映射'])

        # 写入自定义映射（新增的）
        for order_code, charge_code in mapping.order_to_charge.items():
            if order_code not in DEFAULT_ORDER_TO_CHARGE_MAPPING:
                source = 'learned' if order_code in mapping.learned_mappings else 'custom'
                writer.writerow([order_code, charge_code, source, '用户自定义/学习'])

        # 可选：包含学习到的映射
        if include_learned:
            for order_code, charge_code in mapping.learned_mappings.items():
                if order_code not in mapping.order_to_charge:
                    writer.writerow([order_code, charge_code, 'learned', '自动学习推荐'])

    logger.info(f"映射表已保存到: {csv_path}")


def learn_mappings_from_results(
    match_results: List[MatchResult],
    min_confidence: float = 0.9
) -> Dict[str, str]:
    """
    从匹配结果中自动学习映射关系

    基于高置信度的匹配结果，学习医嘱编码与计费编码的对应关系

    参数:
        match_results: 匹配结果列表
        min_confidence: 最小置信度阈值

    返回:
        学习到的映射字典 {order_code: charge_code}
    """
    # 统计医嘱编码和计费编码的共现关系
    code_pair_count: Dict[Tuple[str, str], int] = defaultdict(int)

    for result in match_results:
        if result.confidence >= min_confidence and result.order_record and result.charge_item:
            order_code = result.order_record.item_code
            charge_code = result.charge_item.item_code

            if order_code and charge_code and order_code != charge_code:
                code_pair_count[(order_code, charge_code)] += 1

    # 选择出现次数最多的映射关系
    learned_mappings: Dict[str, str] = {}
    order_code_counts: Dict[str, int] = defaultdict(int)

    # 按出现次数排序
    sorted_pairs = sorted(code_pair_count.items(), key=lambda x: x[1], reverse=True)

    for (order_code, charge_code), count in sorted_pairs:
        # 如果这个医嘱编码还没有被映射，且计费编码也没有被占用
        if order_code not in learned_mappings and charge_code not in learned_mappings.values():
            # 至少出现2次才认为是可靠的映射
            if count >= 2:
                learned_mappings[order_code] = charge_code
                order_code_counts[order_code] = count

    logger.info(f"从 {len(match_results)} 条匹配结果中学习到 {len(learned_mappings)} 条新映射")
    for order_code, charge_code in learned_mappings.items():
        logger.debug(f"  医嘱{order_code} -> 计费{charge_code} (出现{order_code_counts[order_code]}次)")

    return learned_mappings


def learn_mappings_from_data(
    orders: List[OrderRecord],
    charges: List[ChargeItem],
    time_window_days: int = 7
) -> Dict[str, str]:
    """
    从原始数据中学习映射关系

    通过时间窗口和名称相似度来推断可能的编码映射

    参数:
        orders: 医嘱列表
        charges: 计费列表
        time_window_days: 时间窗口天数

    返回:
        学习到的映射字典
    """
    from datetime import timedelta

    # 按患者分组
    orders_by_patient: Dict[str, List[OrderRecord]] = defaultdict(list)
    charges_by_patient: Dict[str, List[ChargeItem]] = defaultdict(list)

    for order in orders:
        orders_by_patient[order.patient_id].append(order)

    for charge in charges:
        charges_by_patient[charge.patient_id].append(charge)

    # 学习到的映射
    learned_mappings: Dict[str, str] = {}
    code_name_pairs: Dict[str, List[Tuple[str, str]]] = defaultdict(list)  # order_code -> [(charge_code, name_similarity)]

    for patient_id, patient_orders in orders_by_patient.items():
        patient_charges = charges_by_patient.get(patient_id, [])

        for order in patient_orders:
            for charge in patient_charges:
                # 检查时间窗口
                time_diff = charge.charge_time - order.order_time
                if timedelta(0) <= time_diff <= timedelta(days=time_window_days):
                    # 名称相似度检查
                    name_sim = _simple_name_similarity(order.item_name, charge.item_name)
                    if name_sim >= 0.7:
                        code_name_pairs[order.item_code].append((charge.item_code, name_sim))

    # 汇总：选择相似度最高的计费编码
    for order_code, pairs in code_name_pairs.items():
        if pairs:
            # 按相似度排序
            pairs.sort(key=lambda x: x[1], reverse=True)
            best_charge_code, best_sim = pairs[0]
            # 检查是否唯一
            same_code_count = sum(1 for pc, _ in pairs if pc == best_charge_code)
            if same_code_count >= 2 and best_sim >= 0.8:
                learned_mappings[order_code] = best_charge_code

    logger.info(f"从数据中学习到 {len(learned_mappings)} 条潜在映射")
    return learned_mappings


def _simple_name_similarity(name1: str, name2: str) -> float:
    """
    简单的名称相似度计算

    参数:
        name1: 名称1
        name2: 名称2

    返回:
        相似度 (0.0-1.0)
    """
    import re

    if not name1 or not name2:
        return 0.0

    # 标准化：去除空格、转小写
    n1 = re.sub(r'[\s\-\_]', '', name1.lower())
    n2 = re.sub(r'[\s\-\_]', '', name2.lower())

    if n1 == n2:
        return 1.0

    # 提取中文词
    chars1 = set(re.findall(r'[\u4e00-\u9fff]+', name1))
    chars2 = set(re.findall(r'[\u4e00-\u9fff]+', name2))

    if chars1 and chars2:
        intersection = chars1 & chars2
        union = chars1 | chars2
        return len(intersection) / len(union) if union else 0.0

    return 0.0


class MappingTableManager:
    """
    映射表管理器
    负责加载、保存和管理映射表
    """

    def __init__(self):
        self.mapping_tables: Dict[str, MappingTable] = {}
        self.active_table: Optional[MappingTable] = None
        self.custom_mapping_path: Optional[str] = None

    def load_default(self) -> MappingTable:
        """加载默认映射表"""
        table = MappingTable()
        self.mapping_tables["default"] = table
        self.active_table = table
        logger.info("已加载默认映射表")
        return table

    def load_custom(self, csv_path: str) -> MappingTable:
        """
        加载自定义映射表

        参数:
            csv_path: CSV文件路径

        返回:
            MappingTable对象
        """
        table = load_custom_mapping(csv_path)
        self.mapping_tables["custom"] = table
        self.active_table = table
        self.custom_mapping_path = csv_path
        logger.info(f"已加载自定义映射表: {csv_path}")
        return table

    def save_current(self, csv_path: Optional[str] = None) -> bool:
        """
        保存当前映射表

        参数:
            csv_path: 输出路径（如果为None，使用加载时的路径）

        返回:
            是否成功保存
        """
        if not self.active_table:
            logger.warning("没有活动的映射表")
            return False

        save_path = csv_path or self.custom_mapping_path
        if not save_path:
            logger.warning("没有指定保存路径")
            return False

        save_mapping(self.active_table, save_path)
        return True

    def learn_and_apply(
        self,
        match_results: List[MatchResult],
        min_confidence: float = 0.9
    ) -> int:
        """
        从匹配结果学习新映射并应用到当前映射表

        参数:
            match_results: 匹配结果
            min_confidence: 最小置信度

        返回:
            学习到的新映射数量
        """
        if not self.active_table:
            self.load_default()

        learned = learn_mappings_from_results(match_results, min_confidence)

        added_count = 0
        for order_code, charge_code in learned.items():
            if not self.active_table.is_mapped(order_code):
                self.active_table.add_mapping(order_code, charge_code, source="learned")
                self.active_table.learned_mappings[order_code] = charge_code
                added_count += 1

        logger.info(f"学习了 {added_count} 条新映射并应用到当前映射表")
        return added_count

    def add_manual_mapping(self, order_code: str, charge_code: str) -> bool:
        """
        添加手动映射

        参数:
            order_code: 医嘱编码
            charge_code: 计费编码

        返回:
            是否成功
        """
        if not self.active_table:
            self.load_default()

        self.active_table.add_mapping(order_code, charge_code, source="manual")
        return True

    def get_active_table(self) -> Optional[MappingTable]:
        """获取当前活动的映射表"""
        return self.active_table

    def get_version_info(self) -> List[Dict[str, Any]]:
        """获取版本历史"""
        if not self.active_table:
            return []
        return [v.to_dict() for v in self.active_table.version_history]


# 全局映射表管理器实例
_mapping_manager: Optional[MappingTableManager] = None


def get_mapping_manager() -> MappingTableManager:
    """获取全局映射表管理器实例"""
    global _mapping_manager
    if _mapping_manager is None:
        _mapping_manager = MappingTableManager()
        _mapping_manager.load_default()
    return _mapping_manager


def match_by_mapping(
    order: OrderRecord,
    charges: List[ChargeItem],
    mapping_table: Optional[MappingTable] = None
) -> Tuple[Optional[MatchResult], List[ChargeItem]]:
    """
    通过映射表进行匹配

    参数:
        order: 医嘱记录
        charges: 可用的计费列表
        mapping_table: 映射表（如果为None，使用全局默认）

    返回:
        (匹配结果, 剩余未匹配计费列表)
    """
    if mapping_table is None:
        mapping_table = get_mapping_manager().get_active_table()
        if mapping_table is None:
            return None, charges

    # 获取映射的计费编码
    mapped_charge_code = mapping_table.get_charge_code(order.item_code)

    if not mapped_charge_code:
        return None, charges

    # 在计费列表中查找匹配的编码
    unmatched_charges = []
    for charge in charges:
        if charge.item_code == mapped_charge_code:
            # 找到映射匹配
            match_result = MatchResult(
                order_id=order.order_id,
                charge_id=charge.item_id,
                match_type=MatchType.MAPPED,
                confidence=0.95,
                match_reason=f"映射表匹配: 医嘱编码{order.item_code} -> 计费编码{charge.item_code}",
                order_record=order,
                charge_item=charge,
            )
            logger.debug(f"映射匹配: 医嘱{order.order_id} <-> 计费{charge.item_id}")
            return match_result, unmatched_charges + charges[charges.index(charge) + 1:]

        unmatched_charges.append(charge)

    return None, charges
