"""
报告生成模块
"""

from .report_generator import (
    ReportGenerator,
    generate_summary_statistics,
    generate_anomaly_list,
    generate_patient_report,
    generate_batch_report,
    export_report_to_json,
    export_report_to_markdown,
)

from .llm_analyzer import (
    LLMAnalyzer,
    LocalAnalyzer,
    get_analyzer,
    analyze_anomaly_with_llm,
    generate_improvement_suggestions,
    generate_batch_suggestions,
)
