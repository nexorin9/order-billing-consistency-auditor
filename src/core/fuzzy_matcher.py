"""
医嘱-计费语义匹配引擎
实现基于名称相似度的模糊匹配算法
"""

import logging
import re
from typing import List, Dict, Tuple, Optional, Set
from collections import defaultdict

from .models import (
    OrderRecord, ChargeItem, MatchResult, MatchType,
    PatientData
)

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# 医院常用项目名称别名映射表
HOSPITAL_ITEM_ALIASES: Dict[str, Set[str]] = {
    # 检查类
    "CT": {"CT", "计算机断层扫描", "CT扫描", "电子计算机断层扫描", "X线计算机体层摄影"},
    "MRI": {"MRI", "磁共振", "磁共振成像", "核磁共振", "磁共振检查", "MR", "核磁"},
    "B超": {"B超", "B型超声", "B型超声波", "超声检查", "彩超", "彩色多普勒", "二维超声"},
    "X光": {"X光", "X线", "X射线", "胸片", "胸片检查", "X-PLAN"},
    "心电图": {"心电图", "ECG", "心电", "常规心电图", "十二导联心电图"},
    "脑电图": {"脑电图", "EEG", "脑电波", "动态脑电图"},
    "动态心电图": {"动态心电图", "HOLTER", "24小时动态心电图", "心脏HOLTER"},

    # 检验类
    "血常规": {"血常规", "CBC", "全血细胞计数", "血液分析", "血细胞分析"},
    "尿常规": {"尿常规", "尿液分析", "尿分析", "UA", "尿液常规"},
    "生化": {"生化", "生化全套", "肝肾功能", "血脂血糖", "血液生化"},
    "血糖": {"血糖", "GLU", "空腹血糖", "餐后血糖", "随机血糖", "血葡萄糖"},
    "血脂": {"血脂", "TG", "CHOL", "HDL", "LDL", "总胆固醇", "甘油三酯"},
    "肝功能": {"肝功能", "ALT", "AST", "GGT", "ALP", "谷丙转氨酶", "谷草转氨酶"},
    "肾功能": {"肾功能", "BUN", "Cr", "尿素氮", "肌酐", "尿酸", "UA"},
    "凝血": {"凝血", "PT", "APTT", "TT", "FIB", "凝血酶原时间", "凝血功能"},
    "血型": {"血型", "ABO", "RH", "ABO血型", "Rh血型"},
    "乙肝": {"乙肝", "HBsAg", "HBsAb", "HBcAb", "乙肝表面抗原", "乙肝两对半", "乙型肝炎"},
    "丙肝": {"丙肝", "HCV", "丙型肝炎", "HCV抗体"},
    "梅毒": {"梅毒", "TP", "TPPA", "RPR", "梅毒抗体"},
    "艾滋病": {"艾滋病", "HIV", "人免疫缺陷病毒", "抗HIV", "AIDS"},
    "肿瘤标志物": {"肿瘤标志物", "AFP", "CEA", "CA125", "CA199", "PSA", "癌胚抗原", "甲胎蛋白"},
    "甲状腺功能": {"甲状腺功能", "T3", "T4", "TSH", "FT3", "FT4", "甲功"},
    "糖化血红蛋白": {"糖化血红蛋白", "HbA1c", "GHB", "糖化"},
    "血沉": {"血沉", "ESR", "红细胞沉降率"},
    "C反应蛋白": {"C反应蛋白", "CRP", "超敏C反应蛋白", "hsCRP"},

    # 治疗类
    "输液": {"输液", "静脉输液", "静滴", "点滴", "挂水", "静脉滴注"},
    "注射": {"注射", "肌注", "肌肉注射", "皮下注射", "皮内注射"},
    "换药": {"换药", "伤口换药", "外科换药", "敷料更换"},
    "拆线": {"拆线", "伤口拆线", "外科拆线"},
    "吸氧": {"吸氧", "氧气吸入", "持续吸氧", "面罩吸氧"},
    "雾化": {"雾化", "雾化吸入", "超声波雾化", "雾化治疗"},
    "理疗": {"理疗", "物理治疗", "康复理疗", "电疗"},
    "针灸": {"针灸", "针刺", "艾灸", "中医针灸"},
    "推拿": {"推拿", "按摩", "中医推拿"},

    # 药品类
    "抗生素": {"抗生素", "抗菌药物", "消炎药", "抗菌素"},
    "止痛药": {"止痛药", "镇痛药", "止疼药", "镇痛剂"},
    "降压药": {"降压药", "降血压药", "抗高血压药", "血压药"},
    "降糖药": {"降糖药", "降血糖药", "抗糖尿病药", "糖尿病药", "口服降糖药"},
    "降脂药": {"降脂药", "调脂药", "降血脂药", "他汀类"},
    "激素": {"激素", "糖皮质激素", "类固醇", "皮质激素"},
    "中药": {"中药", "中成药", "中药饮片", "中医药"},
    "西药": {"西药", "化学药品", "化学药"},
    "针剂": {"针剂", "注射剂", "针水", "注射用药"},
    "口服药": {"口服药", "口服制剂", "片剂", "胶囊", "口服片"},

    # 手术/操作类
    "手术": {"手术", "外科手术", "手术治疗", "开刀"},
    "麻醉": {"麻醉", "全麻", "局麻", "全身麻醉", "局部麻醉", "椎管内麻醉"},
    "胃镜": {"胃镜", "电子胃镜", "无痛胃镜", "胃镜检查", "纤维胃镜"},
    "肠镜": {"肠镜", "电子肠镜", "无痛肠镜", "结肠镜", "肠镜检查", "纤维结肠镜"},
    "支气管镜": {"支气管镜", "纤支镜", "气管镜", "电子支气管镜"},
    "宫腔镜": {"宫腔镜", "腹腔镜", "宫腔镜检查"},
    "关节镜": {"关节镜", "关节镜检查", "关节镜手术"},

    # 护理类
    "护理": {"护理", "基础护理", "一级护理", "二级护理", "三级护理", "特级护理"},
    "导尿": {"导尿", "留置导尿", "导尿术"},
    "灌肠": {"灌肠", "清洁灌肠", "保留灌肠", "灌肠治疗"},
    "洗胃": {"洗胃", "胃肠减压", "胃管置入"},
    "吸痰": {"吸痰", "吸痰护理", "气道护理"},

    # 其他常见
    "床位费": {"床位费", "住院床位", "病房费", "床位"},
    "诊察费": {"诊察费", "诊金", "挂号费", "门诊诊察", "急诊诊察"},
    "化验费": {"化验费", "检验费", "实验室检查", "化验"},
    "检查费": {"检查费", "体检费", "检查项目"},
    "治疗费": {"治疗费", "治疗项目", "治疗服务"},
    "材料费": {"材料费", "卫生材料", "医用材料", "消耗材料"},
    "手术费": {"手术费", "手术操作", "手术服务"},
    "麻醉费": {"麻醉费", "麻醉服务", "麻醉操作"},
}


def normalize_name(name: str) -> str:
    """
    标准化项目名称：去除空格、转换为小写、去除特殊字符

    参数:
        name: 原始项目名称

    返回:
        标准化后的名称
    """
    if not name:
        return ""
    # 转换为小写
    name = name.lower()
    # 去除常见分隔符和特殊字符，保留中文、英文、数字
    name = re.sub(r'[\s\-\_\.\,\、\。\，\(\)\（\）]', '', name)
    return name


def extract_keywords(name: str) -> Set[str]:
    """
    从名称中提取关键词

    参数:
        name: 项目名称

    返回:
        关键词集合
    """
    if not name:
        return set()

    # 标准化
    normalized = normalize_name(name)

    # 提取中文词（连续的中文字符）
    chinese_chars = re.findall(r'[\u4e00-\u9fff]+', name)

    # 提取英文词
    english_words = re.findall(r'[a-zA-Z]+', name)

    # 提取数字
    numbers = re.findall(r'\d+\.?\d*', name)

    keywords = set()

    # 添加英文单词（小写）
    for word in english_words:
        keywords.add(word.lower())

    # 添加数字
    for num in numbers:
        keywords.add(num)

    # 添加连续中文字符
    for chars in chinese_chars:
        if len(chars) >= 2:  # 至少2个字符
            keywords.add(chars)

    # 添加标准化后的全名
    if normalized:
        keywords.add(normalized)

    return keywords


def levenshtein_distance(s1: str, s2: str) -> int:
    """
    计算两个字符串的编辑距离（Levenshtein Distance）

    参数:
        s1: 字符串1
        s2: 字符串2

    返回:
        编辑距离
    """
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def levenshtein_similarity(s1: str, s2: str) -> float:
    """
    计算两个字符串的编辑距离相似度

    参数:
        s1: 字符串1
        s2: 字符串2

    返回:
        相似度 (0.0-1.0)
    """
    if not s1 and not s2:
        return 1.0
    if not s1 or not s2:
        return 0.0

    max_len = max(len(s1), len(s2))
    distance = levenshtein_distance(s1, s2)
    return 1.0 - (distance / max_len)


def keyword_similarity(name1: str, name2: str) -> float:
    """
    基于关键词重叠的相似度计算

    参数:
        name1: 名称1
        name2: 名称2

    返回:
        关键词相似度 (0.0-1.0)
    """
    keywords1 = extract_keywords(name1)
    keywords2 = extract_keywords(name2)

    if not keywords1 or not keywords2:
        return 0.0

    # 计算交集
    intersection = keywords1 & keywords2
    union = keywords1 | keywords2

    if not union:
        return 0.0

    return len(intersection) / len(union)


def get_alias_group(name: str) -> Optional[str]:
    """
    获取名称所属的别名组

    参数:
        name: 项目名称

    返回:
        别名组的主名称（如果存在），否则返回None
    """
    normalized = normalize_name(name)

    for main_name, aliases in HOSPITAL_ITEM_ALIASES.items():
        # 检查是否直接是主名称
        if normalize_name(main_name) == normalized:
            return main_name

        # 检查是否在别名集合中
        for alias in aliases:
            if normalize_name(alias) == normalized:
                return main_name

    return None


def name_similarity(order_name: str, charge_name: str) -> Tuple[float, str]:
    """
    综合计算医嘱名称与计费名称的相似度

    使用Levenshtein距离 + 关键词匹配 + 别名映射的综合算法

    参数:
        order_name: 医嘱项目名称
        charge_name: 计费项目名称

    返回:
        (相似度, 匹配原因)
    """
    # 标准化名称
    order_norm = normalize_name(order_name)
    charge_norm = normalize_name(charge_name)

    # 完全相同
    if order_norm == charge_norm:
        return 1.0, "名称完全一致"

    # 检查别名组
    order_group = get_alias_group(order_name)
    charge_group = get_alias_group(charge_name)

    # 如果在同一别名组，认为高度相似
    if order_group and charge_group and order_group == charge_group:
        return 0.95, f"同属别名组: {order_group}"

    # Levenshtein 相似度
    lev_sim = levenshtein_similarity(order_norm, charge_norm)

    # 关键词相似度
    kw_sim = keyword_similarity(order_name, charge_name)

    # 综合相似度（加权平均）
    # 关键词匹配权重更高，因为它更能反映语义
    combined_sim = lev_sim * 0.4 + kw_sim * 0.6

    # 如果包含共同的关键中文词，提升相似度
    order_keywords = extract_keywords(order_name)
    charge_keywords = extract_keywords(charge_name)

    # 检查是否有较长的共同关键词（至少4个字符的中文或完整的英文词）
    common_meaningful = False
    for kw1 in order_keywords:
        for kw2 in charge_keywords:
            if len(kw1) >= 4 and len(kw2) >= 4:
                if kw1 == kw2 or levenshtein_distance(kw1, kw2) <= 1:
                    common_meaningful = True
                    break

    if common_meaningful:
        combined_sim = max(combined_sim, 0.75)

    # 如果别名组匹配（跨组但同义）
    if order_group and charge_group:
        combined_sim = max(combined_sim, 0.8)

    # 限制在有效范围内
    combined_sim = min(1.0, max(0.0, combined_sim))

    return combined_sim, f"名称相似度: Levenshtein={lev_sim:.2f}, 关键词={kw_sim:.2f}"


def fuzzy_match_by_name(
    order: OrderRecord,
    charges: List[ChargeItem],
    threshold: float = 0.7
) -> Tuple[Optional[MatchResult], List[ChargeItem]]:
    """
    通过名称相似度模糊匹配

    参数:
        order: 医嘱记录
        charges: 可用的计费列表
        threshold: 相似度阈值（默认0.7）

    返回:
        (匹配结果, 剩余未匹配计费列表)
    """
    best_match: Optional[Tuple[ChargeItem, float, str]] = None

    for charge in charges:
        similarity, reason = name_similarity(order.item_name, charge.item_name)

        if similarity >= threshold:
            if best_match is None or similarity > best_match[1]:
                best_match = (charge, similarity, reason)

    if best_match:
        charge, similarity, reason = best_match

        # 确定置信度等级
        if similarity >= 0.8:
            confidence = similarity  # 0.8-0.99
        else:
            confidence = similarity  # 0.7-0.79

        # 找到匹配的charge在原列表中的位置
        charge_idx = charges.index(charge)
        remaining_charges = charges[:charge_idx] + charges[charge_idx + 1:]

        match_result = MatchResult(
            order_id=order.order_id,
            charge_id=charge.item_id,
            match_type=MatchType.FUZZY_NAME,
            confidence=round(confidence, 2),
            match_reason=f"名称模糊匹配({similarity:.2f}): {order.item_name} <-> {charge.item_name}",
            order_record=order,
            charge_item=charge,
        )

        logger.debug(f"模糊匹配: 医嘱{order.order_id}({order.item_name}) <-> 计费{charge.item_id}({charge.item_name}), 相似度={similarity:.2f}")

        return match_result, remaining_charges

    return None, charges


def fuzzy_match_with_alias(
    order: OrderRecord,
    charges: List[ChargeItem]
) -> Tuple[Optional[MatchResult], List[ChargeItem]]:
    """
    使用别名映射表进行模糊匹配

    参数:
        order: 医嘱记录
        charges: 可用的计费列表

    返回:
        (匹配结果, 剩余未匹配计费列表)
    """
    # 获取医嘱的别名组
    order_group = get_alias_group(order.item_name)

    if not order_group:
        return None, charges

    unmatched_charges = []

    for charge in charges:
        charge_group = get_alias_group(charge.item_name)

        if charge_group == order_group:
            # 找到别名组匹配
            match_result = MatchResult(
                order_id=order.order_id,
                charge_id=charge.item_id,
                match_type=MatchType.FUZZY_NAME,
                confidence=0.85,
                match_reason=f"别名组匹配: {order.item_name}({order_group}) <-> {charge.item_name}({charge_group})",
                order_record=order,
                charge_item=charge,
            )

            logger.debug(f"别名匹配: 医嘱{order.order_id} <-> 计费{charge.item_id}")

            return match_result, unmatched_charges + charges[charges.index(charge) + 1:]

        unmatched_charges.append(charge)

    return None, charges


class FuzzyMatcherStatistics:
    """模糊匹配统计信息"""

    def __init__(self):
        self.total_fuzzy_matches: int = 0
        self.high_similarity_matches: int = 0  # 0.8-0.99
        self.low_similarity_matches: int = 0    # 0.6-0.79
        self.alias_matches: int = 0
        self.match_rate: float = 0.0

    def calculate_rate(self, total_unmatched: int):
        """计算模糊匹配率"""
        if total_unmatched > 0:
            self.match_rate = round(self.total_fuzzy_matches / total_unmatched * 100, 2)

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "total_fuzzy_matches": self.total_fuzzy_matches,
            "high_similarity_matches": self.high_similarity_matches,
            "low_similarity_matches": self.low_similarity_matches,
            "alias_matches": self.alias_matches,
            "match_rate": self.match_rate,
        }


class FuzzyMatcherEngine:
    """模糊匹配引擎：整合名称相似度和别名映射"""

    def __init__(self, similarity_threshold: float = 0.7):
        self.similarity_threshold = similarity_threshold
        self.statistics = FuzzyMatcherStatistics()

    def match_patient_orders_fuzzy(
        self,
        orders: List[OrderRecord],
        charges: List[ChargeItem]
    ) -> Tuple[List[MatchResult], List[OrderRecord], List[ChargeItem]]:
        """
        对患者的医嘱和计费进行模糊匹配

        参数:
            orders: 医嘱列表
            charges: 计费列表

        返回:
            (模糊匹配结果列表, 未匹配医嘱列表, 未匹配计费列表)
        """
        fuzzy_match_results: List[MatchResult] = []
        unmatched_orders: List[OrderRecord] = []
        unmatched_charges: List[ChargeItem] = list(charges)

        for order in orders:
            matched = False

            # 策略1: 别名映射匹配（高优先级）
            result, unmatched_charges = fuzzy_match_with_alias(order, unmatched_charges)
            if result:
                fuzzy_match_results.append(result)
                matched = True
                self.statistics.alias_matches += 1
                logger.info(f"模糊匹配(别名): {order.order_id} -> {result.charge_id}")
            else:
                # 策略2: 名称相似度匹配
                result, unmatched_charges = fuzzy_match_by_name(
                    order, unmatched_charges, self.similarity_threshold
                )
                if result:
                    fuzzy_match_results.append(result)
                    matched = True
                    self.statistics.total_fuzzy_matches += 1

                    if result.confidence >= 0.8:
                        self.statistics.high_similarity_matches += 1
                    else:
                        self.statistics.low_similarity_matches += 1

                    logger.info(f"模糊匹配(相似度): {order.order_id} -> {result.charge_id}, 置信度={result.confidence}")

            if not matched:
                unmatched_orders.append(order)

        return fuzzy_match_results, unmatched_orders, unmatched_charges

    def get_statistics(self) -> FuzzyMatcherStatistics:
        """获取统计信息"""
        return self.statistics


def fuzzy_match_all_patients(
    patient_data_dict: Dict[str, PatientData],
    similarity_threshold: float = 0.7
) -> Tuple[List[MatchResult], FuzzyMatcherStatistics]:
    """
    对所有患者数据进行模糊匹配（用于精确匹配之后的二次匹配）

    参数:
        patient_data_dict: 患者数据字典
        similarity_threshold: 相似度阈值

    返回:
        (新增模糊匹配结果列表, 模糊匹配统计信息)
    """
    fuzzy_engine = FuzzyMatcherEngine(similarity_threshold)
    all_fuzzy_results: List[MatchResult] = []
    total_unmatched_for_fuzzy = 0

    for patient_id, patient_data in patient_data_dict.items():
        # 获取当前未匹配的医嘱
        matched_order_ids = set(r.order_id for r in patient_data.match_results)
        unmatched_orders = [o for o in patient_data.orders if o.order_id not in matched_order_ids]

        # 获取当前未匹配的计费
        matched_charge_ids = set(r.charge_id for r in patient_data.match_results)
        unmatched_charges = [c for c in patient_data.charges if c.item_id not in matched_charge_ids]

        total_unmatched_for_fuzzy += len(unmatched_orders)

        if unmatched_orders and unmatched_charges:
            logger.info(f"患者 {patient_id} 进行模糊匹配: {len(unmatched_orders)} 条未匹配医嘱, {len(unmatched_charges)} 条未匹配计费")

            fuzzy_results, _, _ = fuzzy_engine.match_patient_orders_fuzzy(
                unmatched_orders, unmatched_charges
            )

            # 添加到患者数据
            patient_data.match_results.extend(fuzzy_results)
            all_fuzzy_results.extend(fuzzy_results)

            logger.info(f"患者 {patient_id} 模糊匹配完成: 新增 {len(fuzzy_results)} 条匹配")

    # 计算统计
    stats = fuzzy_engine.get_statistics()
    stats.calculate_rate(total_unmatched_for_fuzzy)
    logger.info(f"模糊匹配统计: 总计 {stats.total_fuzzy_matches} 条, 高相似度 {stats.high_similarity_matches} 条, 别名匹配 {stats.alias_matches} 条, 匹配率 {stats.match_rate}%")

    return all_fuzzy_results, stats
