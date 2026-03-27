"""
LLM叙述性分析模块
调用LLM生成异常解释和改进建议（需要API Key，无Key时使用规则引擎本地分析）
"""

import os
import logging
from typing import Optional, Dict, Any, Callable, List
from datetime import datetime
from dotenv import load_dotenv

from ..core.models import (
    Anomaly, AnomalyType, Severity, AuditReport, BatchAuditResult
)

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 获取API Key
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
USE_LLM = bool(OPENAI_API_KEY)


class LocalAnalyzer:
    """
    本地规则分析器
    当没有API Key时使用本地规则生成叙述性分析
    """

    # 异常类型描述映射
    ANOMALY_DESCRIPTIONS = {
        AnomalyType.ORDER_WITHOUT_CHARGE: {
            "pattern": "医嘱项目在HIS系统中开具，但医保计费系统中没有对应的计费记录",
            "possible_reasons": [
                "医护人员忘记计费",
                "计费系统与HIS系统接口故障",
                "医保目录对照关系缺失",
                "计费时间窗口过期",
            ],
            "suggestions": [
                "检查计费系统接口是否正常",
                "核对医保目录对照表",
                "加强对医护人员的计费培训",
                "建立医嘱-计费联动机制",
            ],
        },
        AnomalyType.CHARGE_WITHOUT_ORDER: {
            "pattern": "医保计费系统中存在计费记录，但HIS系统中没有对应的医嘱",
            "possible_reasons": [
                "手工计费未同步到HIS",
                "计费系统数据来源异常",
                "退费操作未完整执行",
                "历史数据迁移问题",
            ],
            "suggestions": [
                "核查手工计费的合法性",
                "检查计费数据来源",
                "完善退费操作流程",
                "核对数据迁移记录",
            ],
        },
        AnomalyType.QUANTITY_MISMATCH: {
            "pattern": "医嘱剂量与计费数量存在不一致",
            "possible_reasons": [
                "剂量单位换算错误",
                "计费数量录入错误",
                "医嘱频次理解不一致",
                "药品规格与计费规格不匹配",
            ],
            "suggestions": [
                "核对剂量单位是否一致",
                "检查计费数量计算逻辑",
                "明确医嘱频次与计费数量的关系",
                "统一药品规格对照",
            ],
        },
        AnomalyType.CODE_MISMATCH: {
            "pattern": "医嘱和计费使用了不同的项目编码",
            "possible_reasons": [
                "医保目录编码映射错误",
                "本地编码与国家编码版本不一致",
                "计费时选错了医保目录项",
                "项目名称相似但编码不同",
            ],
            "suggestions": [
                "更新并核对医保目录对照表",
                "使用国家医保编码作为标准",
                "建立编码映射校验机制",
                "定期核查编码一致性",
            ],
        },
        AnomalyType.TIME_ANOMALY: {
            "pattern": "医嘱时间与计费时间存在逻辑异常",
            "possible_reasons": [
                "计费时间早于医嘱时间（时间倒置）",
                "医嘱与计费时间差过大",
                "出院后补计费",
                "系统时间同步问题",
            ],
            "suggestions": [
                "检查系统时间设置",
                "建立计费时间校验规则",
                "规范出院计费流程",
                "加强计费时间节点管控",
            ],
        },
    }

    # 严重程度影响描述
    SEVERITY_IMPACT = {
        Severity.CRITICAL: "可能导致医保拒付或违规处罚",
        Severity.HIGH: "可能造成医院经济损失",
        Severity.MEDIUM: "需要进一步核查确认",
        Severity.LOW: "建议关注但暂不处理",
    }

    def analyze_anomaly(self, anomaly: Anomaly, context: Optional[Dict[str, Any]] = None) -> str:
        """
        本地规则分析异常

        参数:
            anomaly: 异常对象
            context: 上下文信息（可选）

        返回:
            分析叙述字符串
        """
        anomaly_info = self.ANOMALY_DESCRIPTIONS.get(
            anomaly.anomaly_type,
            {
                "pattern": "未知异常类型",
                "possible_reasons": ["未知原因"],
                "suggestions": ["请人工核查"],
            }
        )

        severity_impact = self.SEVERITY_IMPACT.get(
            anomaly.severity,
            "影响程度未知"
        )

        # 构建分析叙述
        analysis_parts = []

        # 异常概述
        analysis_parts.append(f"【异常概述】{anomaly_info['pattern']}")

        # 严重程度
        severity_label = self._get_severity_label(anomaly.severity)
        analysis_parts.append(f"【严重程度】{severity_label} - {severity_impact}")

        # 可能原因
        analysis_parts.append("【可能原因】")
        for i, reason in enumerate(anomaly_info["possible_reasons"], 1):
            analysis_parts.append(f"  {i}. {reason}")

        # 关联信息
        if context:
            if "order" in context and context["order"]:
                order = context["order"]
                analysis_parts.append(
                    f"【医嘱信息】项目: {order.get('item_name', 'N/A')} ({order.get('item_code', 'N/A')}), "
                    f"剂量: {order.get('dosage', 'N/A')}, 时间: {order.get('order_time', 'N/A')}"
                )
            if "charge" in context and context["charge"]:
                charge = context["charge"]
                analysis_parts.append(
                    f"【计费信息】项目: {charge.get('item_name', 'N/A')} ({charge.get('item_code', 'N/A')}), "
                    f"数量: {charge.get('quantity', 'N/A')}, 时间: {charge.get('charge_time', 'N/A')}"
                )

        # 建议措施
        analysis_parts.append("【建议措施】")
        for i, suggestion in enumerate(anomaly_info["suggestions"], 1):
            analysis_parts.append(f"  {i}. {suggestion}")

        return "\n".join(analysis_parts)

    def generate_improvement_suggestions(self, audit_report: AuditReport) -> str:
        """
        生成本地改进建议

        参数:
            audit_report: 审计报告

        返回:
            改进建议字符串
        """
        suggestions = []

        # 统计各类型异常数量
        anomaly_counts = {}
        for anomaly in audit_report.anomalies:
            atype = anomaly.anomaly_type.value
            anomaly_counts[atype] = anomaly_counts.get(atype, 0) + 1

        # 高危异常
        critical_high = [
            a for a in audit_report.anomalies
            if a.severity in (Severity.CRITICAL, Severity.HIGH)
        ]

        suggestions.append("【总体评价】")
        match_rate = audit_report.match_rate
        if match_rate >= 95:
            suggestions.append("  医嘱计费匹配率较高，整体运行良好。")
        elif match_rate >= 80:
            suggestions.append("  医嘱计费匹配率一般，建议关注异常情况。")
        else:
            suggestions.append("  医嘱计费匹配率较低，需要重点整改。")

        suggestions.append("")

        # 高危异常处理
        if critical_high:
            suggestions.append("【高危异常处理（CRITICAL/HIGH）】")
            suggestions.append(f"  共发现 {len(critical_high)} 个高危异常，需要优先处理：")
            for anomaly in critical_high[:5]:  # 最多显示5个
                suggestions.append(f"  - {anomaly.description}")
            if len(critical_high) > 5:
                suggestions.append(f"  ... 还有 {len(critical_high) - 5} 个高危异常")
            suggestions.append("")

        # 按类型分析
        suggestions.append("【分类改进建议】")

        for atype, count in sorted(anomaly_counts.items(), key=lambda x: x[1], reverse=True):
            if atype in self.ANOMALY_DESCRIPTIONS:
                info = self.ANOMALY_DESCRIPTIONS[atype]
                suggestions.append(f"  {info['pattern']} (共{count}例)")
                suggestions.append(f"    首要建议: {info['suggestions'][0]}")
                suggestions.append("")

        # 总体建议
        suggestions.append("【下一步工作】")
        suggestions.append("  1. 优先处理高危异常（CRITICAL/HIGH级别）")
        suggestions.append("  2. 完善计费系统与HIS系统的数据同步机制")
        suggestions.append("  3. 加强对医护人员的计费规范化培训")
        suggestions.append("  4. 定期核查医保目录对照表的准确性")
        suggestions.append("  5. 建议建立计费异常预警机制")

        return "\n".join(suggestions)

    def generate_batch_suggestions(self, batch_result: BatchAuditResult) -> str:
        """
        生成批量审计的改进建议

        参数:
            batch_result: 批量审计结果

        返回:
            批量改进建议字符串
        """
        suggestions = []

        suggestions.append(f"【批量审计概览】")
        suggestions.append(f"  审计患者数: {batch_result.total_patients}")
        suggestions.append(f"  总医嘱数: {batch_result.total_orders}")
        suggestions.append(f"  总计费数: {batch_result.total_charges}")
        suggestions.append(f"  匹配率: {batch_result.overall_match_rate}%")
        suggestions.append(f"  异常率: {batch_result.overall_anomaly_rate}%")
        suggestions.append("")

        # 统计严重程度分布
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for report in batch_result.patient_reports:
            for anomaly in report.anomalies:
                severity_counts[anomaly.severity.value] += 1

        suggestions.append("【异常严重程度分布】")
        suggestions.append(f"  严重(Critical): {severity_counts['critical']}")
        suggestions.append(f"  高(High): {severity_counts['high']}")
        suggestions.append(f"  中(Medium): {severity_counts['medium']}")
        suggestions.append(f"  低(Low): {severity_counts['low']}")
        suggestions.append("")

        # 高危患者
        high_risk_patients = []
        for report in batch_result.patient_reports:
            critical_high_count = sum(
                1 for a in report.anomalies
                if a.severity in (Severity.CRITICAL, Severity.HIGH)
            )
            if critical_high_count >= 3:  # 3个及以上高危异常的患者
                high_risk_patients.append((report.patient_id, critical_high_count))

        if high_risk_patients:
            suggestions.append("【高风险患者（高危异常≥3）】")
            for patient_id, count in sorted(high_risk_patients, key=lambda x: x[1], reverse=True)[:10]:
                suggestions.append(f"  患者 {patient_id}: {count} 个高危异常")
            suggestions.append("")

        # 总体建议
        suggestions.append("【批量处理建议】")
        if severity_counts['critical'] > 0:
            suggestions.append("  1. 立即处理所有CRITICAL级别异常")
        if severity_counts['high'] > 0:
            suggestions.append("  2. 本周内处理所有HIGH级别异常")
        suggestions.append("  3. 建立异常处理跟踪机制")
        suggestions.append("  4. 定期生成审计报告，持续监控")

        return "\n".join(suggestions)

    @staticmethod
    def _get_severity_label(severity: Severity) -> str:
        """获取严重程度标签"""
        labels = {
            Severity.LOW: "低(Low)",
            Severity.MEDIUM: "中(Medium)",
            Severity.HIGH: "高(High)",
            Severity.CRITICAL: "严重(Critical)",
        }
        return labels.get(severity, "未知")


class LLMAnalyzer:
    """
    LLM分析器
    使用OpenAI API进行异常分析和生成改进建议
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        初始化LLM分析器

        参数:
            api_key: OpenAI API Key（可选）
        """
        self.api_key = api_key or OPENAI_API_KEY
        self.client = None
        self._init_client()

    def _init_client(self):
        """初始化OpenAI客户端"""
        if not self.api_key:
            logger.warning("未设置 OPENAI_API_KEY，将使用本地分析")
            return

        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
            logger.info("OpenAI客户端初始化成功")
        except ImportError:
            logger.warning("未安装 openai 库，将使用本地分析")
            self.client = None

    def _build_anomaly_prompt(self, anomaly: Anomaly, context: Optional[Dict[str, Any]] = None) -> str:
        """
        构建异常分析提示

        参数:
            anomaly: 异常对象
            context: 上下文信息

        返回:
            提示字符串
        """
        anomaly_type_map = {
            AnomalyType.ORDER_WITHOUT_CHARGE: "开了没计（医嘱存在但无匹配计费）",
            AnomalyType.CHARGE_WITHOUT_ORDER: "计了没开（计费存在但无匹配医嘱）",
            AnomalyType.QUANTITY_MISMATCH: "量不匹配（医嘱剂量与计费数量不一致）",
            AnomalyType.CODE_MISMATCH: "码不匹配（医嘱和计费用了不同编码）",
            AnomalyType.TIME_ANOMALY: "时间异常（计费时间早于医嘱时间或时间差过大）",
        }

        severity_map = {
            Severity.LOW: "低",
            Severity.MEDIUM: "中",
            Severity.HIGH: "高",
            Severity.CRITICAL: "严重",
        }

        prompt = f"""你是一位医院医保管理专家，擅长分析医嘱计费异常。

请分析以下计费异常：

【异常类型】{anomaly_type_map.get(anomaly.anomaly_type, '未知')}
【严重程度】{severity_map.get(anomaly.severity, '未知')}
【异常描述】{anomaly.description}
"""
        if anomaly.order_id:
            prompt += f"【医嘱ID】{anomaly.order_id}\n"
        if anomaly.charge_id:
            prompt += f"【计费ID】{anomaly.charge_id}\n"
        if anomaly.patient_id:
            prompt += f"【患者ID】{anomaly.patient_id}\n"

        if context:
            if "order" in context and context["order"]:
                order = context["order"]
                prompt += f"\n【医嘱详情】\n"
                prompt += f"  项目名称: {order.get('item_name', 'N/A')}\n"
                prompt += f"  项目编码: {order.get('item_code', 'N/A')}\n"
                prompt += f"  剂量: {order.get('dosage', 'N/A')}\n"
                prompt += f"  频次: {order.get('frequency', 'N/A')}\n"
                prompt += f"  科室: {order.get('dept', 'N/A')}\n"
            if "charge" in context and context["charge"]:
                charge = context["charge"]
                prompt += f"\n【计费详情】\n"
                prompt += f"  项目名称: {charge.get('item_name', 'N/A')}\n"
                prompt += f"  项目编码: {charge.get('item_code', 'N/A')}\n"
                prompt += f"  数量: {charge.get('quantity', 'N/A')}\n"
                prompt += f"  单价: {charge.get('unit_price', 'N/A')}\n"
                prompt += f"  总费用: {charge.get('total_cost', 'N/A')}\n"

        prompt += """
请从以下角度进行分析：
1. 异常产生的主要原因
2. 可能存在的合规风险
3. 医院可能面临的经济损失
4. 具体改进建议

请用简洁专业的语言回复，控制在200字以内。
"""

        return prompt

    def _build_suggestion_prompt(self, audit_report: AuditReport) -> str:
        """
        构建改进建议提示

        参数:
            audit_report: 审计报告

        返回:
            提示字符串
        """
        # 统计异常
        anomaly_counts = {}
        for anomaly in audit_report.anomalies:
            atype = anomaly.anomaly_type.value
            anomaly_counts[atype] = anomaly_counts.get(atype, 0) + 1

        prompt = f"""你是一位医院医保管理专家，擅长医嘱计费管理和合规审计。

请为以下医嘱计费审计报告生成改进建议：

【患者ID】{audit_report.patient_id}
【总医嘱数】{audit_report.total_orders}
【总计费数】{audit_report.total_charges}
【匹配率】{audit_report.match_rate}%
【异常数】{len(audit_report.anomalies)}
【异常率】{audit_report.anomaly_rate}%

【异常类型分布】
"""
        for atype, count in anomaly_counts.items():
            prompt += f"  - {atype}: {count}例\n"

        # 高危异常
        critical_high = [
            f"{a.description} (严重程度: {a.severity.value})"
            for a in audit_report.anomalies
            if a.severity in (Severity.CRITICAL, Severity.HIGH)
        ]
        if critical_high:
            prompt += f"\n【高危异常】\n"
            for desc in critical_high[:5]:
                prompt += f"  - {desc}\n"

        prompt += """
请从以下角度生成改进建议：
1. 异常产生的系统性原因
2. 流程改进建议
3. 制度完善建议
4. 人员培训建议
5. 系统建设建议

请用简洁专业的语言回复，控制在300字以内。
"""

        return prompt

    def analyze_anomaly_with_llm(
        self,
        anomaly: Anomaly,
        context: Optional[Dict[str, Any]] = None,
        stream_callback: Optional[Callable[[str], None]] = None
    ) -> str:
        """
        使用LLM分析异常

        参数:
            anomaly: 异常对象
            context: 上下文信息
            stream_callback: 流式输出回调函数

        返回:
            分析结果字符串
        """
        if not self.client:
            local_analyzer = LocalAnalyzer()
            result = local_analyzer.analyze_anomaly(anomaly, context)
            if stream_callback:
                stream_callback(result)
            return result

        try:
            prompt = self._build_anomaly_prompt(anomaly, context)

            if stream_callback:
                # 流式输出
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "你是一位专业的医院医保管理专家。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    stream=True
                )
                full_content = []
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        full_content.append(content)
                        stream_callback(content)
                return "".join(full_content)
            else:
                # 非流式输出
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "你是一位专业的医院医保管理专家。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7
                )
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"LLM分析失败: {e}")
            local_analyzer = LocalAnalyzer()
            result = local_analyzer.analyze_anomaly(anomaly, context)
            if stream_callback:
                stream_callback(result)
            return result

    def generate_improvement_suggestions(
        self,
        audit_report: AuditReport,
        stream_callback: Optional[Callable[[str], None]] = None
    ) -> str:
        """
        使用LLM生成改进建议

        参数:
            audit_report: 审计报告
            stream_callback: 流式输出回调函数

        返回:
            改进建议字符串
        """
        if not self.client:
            local_analyzer = LocalAnalyzer()
            result = local_analyzer.generate_improvement_suggestions(audit_report)
            if stream_callback:
                stream_callback(result)
            return result

        try:
            prompt = self._build_suggestion_prompt(audit_report)

            if stream_callback:
                # 流式输出
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "你是一位专业的医院医保管理专家。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    stream=True
                )
                full_content = []
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        full_content.append(content)
                        stream_callback(content)
                return "".join(full_content)
            else:
                # 非流式输出
                response = self.client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "你是一位专业的医院医保管理专家。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7
                )
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"LLM建议生成失败: {e}")
            local_analyzer = LocalAnalyzer()
            result = local_analyzer.generate_improvement_suggestions(audit_report)
            if stream_callback:
                stream_callback(result)
            return result


# 默认分析器实例
_default_analyzer: Optional[LLMAnalyzer] = None


def get_analyzer() -> LLMAnalyzer:
    """
    获取默认分析器实例

    返回:
        LLMAnalyzer实例（根据是否有API Key选择LLM或本地分析）
    """
    global _default_analyzer
    if _default_analyzer is None:
        _default_analyzer = LLMAnalyzer()
    return _default_analyzer


def analyze_anomaly_with_llm(
    anomaly: Anomaly,
    context: Optional[Dict[str, Any]] = None,
    stream_callback: Optional[Callable[[str], None]] = None
) -> str:
    """
    分析异常的便捷函数

    参数:
        anomaly: 异常对象
        context: 上下文信息
        stream_callback: 流式输出回调函数

    返回:
        分析结果字符串
    """
    analyzer = get_analyzer()
    return analyzer.analyze_anomaly_with_llm(anomaly, context, stream_callback)


def generate_improvement_suggestions(
    audit_report: AuditReport,
    stream_callback: Optional[Callable[[str], None]] = None
) -> str:
    """
    生成改进建议的便捷函数

    参数:
        audit_report: 审计报告
        stream_callback: 流式输出回调函数

    返回:
        改进建议字符串
    """
    analyzer = get_analyzer()
    return analyzer.generate_improvement_suggestions(audit_report, stream_callback)


def generate_batch_suggestions(
    batch_result: BatchAuditResult,
    stream_callback: Optional[Callable[[str], None]] = None
) -> str:
    """
    生成批量审计改进建议的便捷函数

    参数:
        batch_result: 批量审计结果
        stream_callback: 流式输出回调函数

    返回:
        改进建议字符串
    """
    local_analyzer = LocalAnalyzer()
    result = local_analyzer.generate_batch_suggestions(batch_result)
    if stream_callback:
        stream_callback(result)
    return result