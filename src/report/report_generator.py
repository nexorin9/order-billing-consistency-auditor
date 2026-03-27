"""
审计报告生成器
实现结构化审计报告生成功能
"""

import json
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from ..core.models import (
    AuditReport, BatchAuditResult, Anomaly, AnomalyType,
    Severity, MatchResult, OrderRecord, ChargeItem
)


# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_summary_statistics(batch_result: BatchAuditResult) -> Dict[str, Any]:
    """
    生成汇总统计

    参数:
        batch_result: 批量审计结果

    返回:
        汇总统计字典
    """
    # 按严重程度统计异常
    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
    }

    # 按类型统计异常
    type_counts = {
        "order_without_charge": 0,
        "charge_without_order": 0,
        "quantity_mismatch": 0,
        "code_mismatch": 0,
        "time_anomaly": 0,
    }

    for report in batch_result.patient_reports:
        for anomaly in report.anomalies:
            severity_counts[anomaly.severity.value] += 1
            type_counts[anomaly.anomaly_type.value] += 1

    # 高危异常排行（按患者）
    patient_anomaly_count = {}
    for report in batch_result.patient_reports:
        critical_high_count = sum(
            1 for a in report.anomalies
            if a.severity in (Severity.CRITICAL, Severity.HIGH)
        )
        if critical_high_count > 0:
            patient_anomaly_count[report.patient_id] = critical_high_count

    top_patients = sorted(
        patient_anomaly_count.items(),
        key=lambda x: x[1],
        reverse=True
    )[:10]  # 取前10

    return {
        "total_patients": batch_result.total_patients,
        "total_orders": batch_result.total_orders,
        "total_charges": batch_result.total_charges,
        "total_matched": batch_result.total_matched,
        "total_anomalies": batch_result.total_anomalies,
        "overall_match_rate": batch_result.overall_match_rate,
        "overall_anomaly_rate": batch_result.overall_anomaly_rate,
        "severity_distribution": severity_counts,
        "type_distribution": type_counts,
        "top_patients_with_anomalies": [
            {"patient_id": pid, "critical_high_count": count}
            for pid, count in top_patients
        ],
        "generated_at": batch_result.generated_at.isoformat(),
    }


def generate_anomaly_list(anomalies: List[Anomaly]) -> List[Dict[str, Any]]:
    """
    生成异常清单

    参数:
        anomalies: 异常列表

    返回:
        异常清单字典列表
    """
    result = []
    for anomaly in anomalies:
        item = {
            "anomaly_type": anomaly.anomaly_type.value,
            "anomaly_type_description": _get_anomaly_type_description(anomaly.anomaly_type),
            "severity": anomaly.severity.value,
            "severity_label": _get_severity_label(anomaly.severity),
            "description": anomaly.description,
            "patient_id": anomaly.patient_id,
            "order_id": anomaly.order_id,
            "charge_id": anomaly.charge_id,
            "details": anomaly.details,
        }
        result.append(item)

    # 按严重程度排序
    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    result.sort(key=lambda x: severity_order.get(x["severity"], 4))

    return result


def _get_anomaly_type_description(anomaly_type: AnomalyType) -> str:
    """获取异常类型描述"""
    descriptions = {
        AnomalyType.ORDER_WITHOUT_CHARGE: "开了没计（医嘱存在但无匹配计费）",
        AnomalyType.CHARGE_WITHOUT_ORDER: "计了没开（计费存在但无匹配医嘱）",
        AnomalyType.QUANTITY_MISMATCH: "量不匹配（医嘱剂量与计费数量不一致）",
        AnomalyType.CODE_MISMATCH: "码不匹配（医嘱和计费用了不同编码）",
        AnomalyType.TIME_ANOMALY: "时间异常（计费时间早于医嘱时间或时间差过大）",
    }
    return descriptions.get(anomaly_type, "未知异常类型")


def _get_severity_label(severity: Severity) -> str:
    """获取严重程度标签"""
    labels = {
        Severity.LOW: "低",
        Severity.MEDIUM: "中",
        Severity.HIGH: "高",
        Severity.CRITICAL: "严重",
    }
    return labels.get(severity, "未知")


def generate_patient_report(
    patient_id: str,
    orders: List[OrderRecord],
    charges: List[ChargeItem],
    match_results: List[MatchResult],
    anomalies: List[Anomaly]
) -> AuditReport:
    """
    生成单个患者的审计报告

    参数:
        patient_id: 患者ID
        orders: 医嘱列表
        charges: 计费列表
        match_results: 匹配结果列表
        anomalies: 异常列表

    返回:
        审计报告
    """
    # 计算统计
    total_orders = len(orders)
    total_charges = len(charges)
    matched_count = len(match_results)
    unmatched_orders = total_orders - matched_count
    unmatched_charges = total_charges - matched_count

    # 创建报告
    report = AuditReport(
        patient_id=patient_id,
        total_orders=total_orders,
        total_charges=total_charges,
        matched_count=matched_count,
        unmatched_orders=unmatched_orders,
        unmatched_charges=unmatched_charges,
        anomalies=anomalies,
        patient_orders=orders,
        patient_charges=charges,
        match_results=match_results,
    )

    return report


def generate_batch_report(
    all_patient_results: List[AuditReport]
) -> BatchAuditResult:
    """
    生成批量报告

    参数:
        all_patient_results: 所有患者报告列表

    返回:
        批量审计结果
    """
    batch_result = BatchAuditResult()

    for report in all_patient_results:
        batch_result.add_patient_report(report)

    return batch_result


def export_report_to_json(
    batch_result: BatchAuditResult,
    output_path: str
) -> None:
    """
    报告导出为JSON格式

    参数:
        batch_result: 批量审计结果
        output_path: 输出文件路径
    """
    report_data = batch_result.to_dict()
    report_data["summary"] = generate_summary_statistics(batch_result)
    report_data["anomaly_list"] = generate_anomaly_list(
        [a for r in batch_result.patient_reports for a in r.anomalies]
    )

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)

    logger.info(f"JSON报告已导出: {output_path}")


def export_report_to_markdown(
    batch_result: BatchAuditResult,
    output_path: str
) -> None:
    """
    报告导出为Markdown格式

    参数:
        batch_result: 批量审计结果
        output_path: 输出文件路径
    """
    lines = []

    # 标题
    lines.append("# 医嘱计费一致性审计报告\n")
    lines.append(f"**生成时间**: {batch_result.generated_at.strftime('%Y-%m-%d %H:%M:%S')}\n")

    # 汇总统计
    summary = generate_summary_statistics(batch_result)
    lines.append("## 汇总统计\n")
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 总患者数 | {summary['total_patients']} |")
    lines.append(f"| 总医嘱数 | {summary['total_orders']} |")
    lines.append(f"| 总计费数 | {summary['total_charges']} |")
    lines.append(f"| 匹配成功数 | {summary['total_matched']} |")
    lines.append(f"| 总异常数 | {summary['total_anomalies']} |")
    lines.append(f"| 整体匹配率 | {summary['overall_match_rate']}% |")
    lines.append(f"| 整体异常率 | {summary['overall_anomaly_rate']}% |")
    lines.append("\n")

    # 异常分布
    lines.append("### 异常严重程度分布\n")
    lines.append("| 严重程度 | 数量 |")
    lines.append("|------|------|")
    sev_dist = summary["severity_distribution"]
    lines.append(f"| 严重(Critical) | {sev_dist['critical']} |")
    lines.append(f"| 高(High) | {sev_dist['high']} |")
    lines.append(f"| 中(Medium) | {sev_dist['medium']} |")
    lines.append(f"| 低(Low) | {sev_dist['low']} |")
    lines.append("\n")

    # 异常类型分布
    lines.append("### 异常类型分布\n")
    lines.append("| 异常类型 | 数量 |")
    lines.append("|------|------|")
    type_dist = summary["type_distribution"]
    type_names = {
        "order_without_charge": "开了没计",
        "charge_without_order": "计了没开",
        "quantity_mismatch": "量不匹配",
        "code_mismatch": "码不匹配",
        "time_anomaly": "时间异常",
    }
    for type_key, count in type_dist.items():
        if count > 0:
            type_name = type_names.get(type_key, type_key)
            lines.append(f"| {type_name} | {count} |")
    lines.append("\n")

    # 高危异常患者排行
    if summary["top_patients_with_anomalies"]:
        lines.append("### 高危异常患者排行（Critical/High）\n")
        lines.append("| 排名 | 患者ID | 高危异常数 |")
        lines.append("|------|--------|------|")
        for i, item in enumerate(summary["top_patients_with_anomalies"], 1):
            lines.append(f"| {i} | {item['patient_id']} | {item['critical_high_count']} |")
        lines.append("\n")

    # 详细异常清单
    lines.append("## 异常清单\n")
    all_anomalies = generate_anomaly_list(
        [a for r in batch_result.patient_reports for a in r.anomalies]
    )

    if all_anomalies:
        for i, anomaly in enumerate(all_anomalies, 1):
            lines.append(f"### {i}. [{anomaly['severity_label']}] {anomaly['anomaly_type_description']}\n")
            lines.append(f"- **患者ID**: {anomaly['patient_id']}")
            lines.append(f"- **描述**: {anomaly['description']}")
            if anomaly['order_id']:
                lines.append(f"- **医嘱ID**: {anomaly['order_id']}")
            if anomaly['charge_id']:
                lines.append(f"- **计费ID**: {anomaly['charge_id']}")
            lines.append(f"- **严重程度**: {anomaly['severity_label']}")
            lines.append("\n")
    else:
        lines.append("*未检测到异常*\n")

    # 按患者详表
    lines.append("## 患者明细\n")
    for report in batch_result.patient_reports:
        lines.append(f"### 患者: {report.patient_id}\n")
        lines.append(f"- 医嘱数: {report.total_orders}")
        lines.append(f"- 计费数: {report.total_charges}")
        lines.append(f"- 匹配数: {report.matched_count}")
        lines.append(f"- 匹配率: {report.match_rate}%")
        lines.append(f"- 异常数: {len(report.anomalies)}")
        if report.anomalies:
            lines.append("\n**该患者异常:**\n")
            for anomaly in report.anomalies:
                lines.append(
                    f"- [{anomaly.severity.value}] {anomaly.description}"
                )
        lines.append("\n")

    with open(output_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    logger.info(f"Markdown报告已导出: {output_path}")


class ReportGenerator:
    """
    报告生成器类
    整合所有报告生成功能
    """

    def __init__(self):
        self.batch_result: Optional[BatchAuditResult] = None

    def generate(
        self,
        all_patient_results: List[AuditReport]
    ) -> BatchAuditResult:
        """
        生成批量报告

        参数:
            all_patient_results: 所有患者报告列表

        返回:
            批量审计结果
        """
        self.batch_result = generate_batch_report(all_patient_results)
        return self.batch_result

    def export_json(self, output_path: str) -> None:
        """导出为JSON"""
        if self.batch_result is None:
            raise ValueError("请先调用 generate() 方法生成报告")
        export_report_to_json(self.batch_result, output_path)

    def export_markdown(self, output_path: str) -> None:
        """导出为Markdown"""
        if self.batch_result is None:
            raise ValueError("请先调用 generate() 方法生成报告")
        export_report_to_markdown(self.batch_result, output_path)

    def get_summary(self) -> Dict[str, Any]:
        """获取汇总统计"""
        if self.batch_result is None:
            raise ValueError("请先调用 generate() 方法生成报告")
        return generate_summary_statistics(self.batch_result)

    def get_anomaly_list(self) -> List[Dict[str, Any]]:
        """获取异常清单"""
        if self.batch_result is None:
            raise ValueError("请先调用 generate() 方法生成报告")
        return generate_anomaly_list(
            [a for r in self.batch_result.patient_reports for a in r.anomalies]
        )

    def print_summary(self) -> None:
        """打印汇总统计到控制台"""
        if self.batch_result is None:
            raise ValueError("请先调用 generate() 方法生成报告")

        summary = self.get_summary()

        print("\n" + "=" * 60)
        print("医嘱计费一致性审计 - 汇总统计")
        print("=" * 60)
        print(f"总患者数: {summary['total_patients']}")
        print(f"总医嘱数: {summary['total_orders']}")
        print(f"总计费数: {summary['total_charges']}")
        print(f"匹配成功数: {summary['total_matched']}")
        print(f"总异常数: {summary['total_anomalies']}")
        print(f"整体匹配率: {summary['overall_match_rate']}%")
        print(f"整体异常率: {summary['overall_anomaly_rate']}%")

        print("\n异常严重程度分布:")
        sev = summary["severity_distribution"]
        print(f"  严重(Critical): {sev['critical']}")
        print(f"  高(High): {sev['high']}")
        print(f"  中(Medium): {sev['medium']}")
        print(f"  低(Low): {sev['low']}")

        print("\n异常类型分布:")
        type_dist = summary["type_distribution"]
        type_names = {
            "order_without_charge": "开了没计",
            "charge_without_order": "计了没开",
            "quantity_mismatch": "量不匹配",
            "code_mismatch": "码不匹配",
            "time_anomaly": "时间异常",
        }
        for type_key, count in type_dist.items():
            if count > 0:
                type_name = type_names.get(type_key, type_key)
                print(f"  {type_name}: {count}")

        print("\n高危异常患者排行（Critical/High）:")
        for i, item in enumerate(summary["top_patients_with_anomalies"][:5], 1):
            print(f"  {i}. 患者 {item['patient_id']}: {item['critical_high_count']} 个")

        print("=" * 60 + "\n")
