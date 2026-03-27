"""
医嘱计费一致性审计器 - 主入口
实现完整审计流程：加载数据 → 匹配 → 规则检测 → 报告生成
"""

import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

# 添加项目根目录到路径（使 src 成为可识别的包）
_project_root = Path(__file__).parent.parent
sys.path.insert(0, str(_project_root))

from src.core.data_loader import load_all_patient_data
from src.core.matcher import MatcherEngine, match_all_patients
from src.core.fuzzy_matcher import fuzzy_match_all_patients
from src.core.rules import create_default_rules, create_rules_with_config, RuleEngine
from src.core.time_rules import create_time_rules, create_time_rules_with_config
from src.core.mapping_table import load_custom_mapping
from src.core.models import (
    PatientData, MatchResult, Anomaly, AuditReport,
    BatchAuditResult, OrderRecord, ChargeItem
)
from src.report.report_generator import (
    ReportGenerator, generate_patient_report,
    export_report_to_json, export_report_to_markdown
)


# 配置日志
def setup_logging(log_level: str = "INFO", log_file: Optional[str] = None):
    """配置日志输出"""
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    handlers = [logging.StreamHandler(sys.stdout)]

    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format=log_format,
        handlers=handlers
    )

    return logging.getLogger(__name__)


# 默认配置
DEFAULT_CONFIG = {
    "matching": {
        "time_window_days": 7,
        "fuzzy_similarity_threshold": 0.7,
        "enable_fuzzy_match": True,
    },
    "rules": {
        "quantity_tolerance": 0.05,
        "max_gap_days": 30,
        "discharge_gap_days": 7,
        "enabled_rules": [
            "OrderWithoutChargeRule",
            "ChargeWithoutOrderRule",
            "QuantityMismatchRule",
            "CodeMismatchRule",
            "ChargeBeforeOrderRule",
            "LargeTimeGapRule",
            "RetroactiveChargeRule",
        ]
    },
    "output": {
        "format": "json",
        "output_dir": "./output",
    },
    "logging": {
        "level": "INFO",
    },
    "cache": {
        "enabled": True,
        "cache_dir": "./cache",
    }
}


class AuditConfig:
    """审计配置管理"""

    def __init__(self, config_path: Optional[str] = None):
        self.config = DEFAULT_CONFIG.copy()

        if config_path and os.path.exists(config_path):
            self.load_from_file(config_path)

    def load_from_file(self, config_path: str):
        """从JSON文件加载配置"""
        with open(config_path, "r", encoding="utf-8") as f:
            user_config = json.load(f)

        # 深度合并配置
        self._merge_config(self.config, user_config)

    def _merge_config(self, base: Dict, updates: Dict):
        """深度合并配置"""
        for key, value in updates.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value

    def get(self, *keys: str, default=None) -> Any:
        """获取嵌套配置值"""
        result = self.config
        for key in keys:
            if isinstance(result, dict) and key in result:
                result = result[key]
            else:
                return default
        return result

    def to_dict(self) -> Dict:
        """导出为字典"""
        return self.config.copy()


class ProgressTracker:
    """进度追踪器"""

    def __init__(self, total_steps: int, description: str = "进度"):
        self.total_steps = total_steps
        self.current_step = 0
        self.description = description
        self.start_time = datetime.now()

    def update(self, step_name: str, increment: int = 1):
        """更新进度"""
        self.current_step += increment
        elapsed = (datetime.now() - self.start_time).total_seconds()
        progress_pct = (self.current_step / self.total_steps) * 100 if self.total_steps > 0 else 0

        bar_length = 30
        filled = int(bar_length * self.current_step / self.total_steps) if self.total_steps > 0 else 0
        bar = "█" * filled + "░" * (bar_length - filled)

        print(
            f"\r{self.description}: [{bar}] {progress_pct:.1f}% "
            f"({self.current_step}/{self.total_steps}) - {step_name} - {elapsed:.1f}s",
            end="",
            flush=True
        )

    def finish(self):
        """完成进度条"""
        self.current_step = self.total_steps
        elapsed = (datetime.now() - self.start_time).total_seconds()
        print(f"\n完成! 总耗时: {elapsed:.2f}秒")


class ResultCache:
    """结果缓存"""

    def __init__(self, cache_dir: str = "./cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.enabled = True

    def get_cache_path(self, key: str) -> Path:
        """获取缓存文件路径"""
        return self.cache_dir / f"{key}.json"

    def save(self, key: str, data: Dict) -> bool:
        """保存缓存"""
        if not self.enabled:
            return False

        try:
            cache_path = self.get_cache_path(key)
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2, default=str)
            logging.info(f"缓存已保存: {cache_path}")
            return True
        except Exception as e:
            logging.warning(f"缓存保存失败: {e}")
            return False

    def load(self, key: str) -> Optional[Dict]:
        """加载缓存"""
        if not self.enabled:
            return None

        cache_path = self.get_cache_path(key)
        if not cache_path.exists():
            return None

        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            logging.info(f"缓存已加载: {cache_path}")
            return data
        except Exception as e:
            logging.warning(f"缓存加载失败: {e}")
            return None

    def clear(self):
        """清除所有缓存"""
        for cache_file in self.cache_dir.glob("*.json"):
            cache_file.unlink()
        logging.info("缓存已清除")


class AuditEngine:
    """审计引擎 - 整合所有模块的主流程"""

    def __init__(self, config: Optional[AuditConfig] = None):
        self.config = config or AuditConfig()
        self.cache = ResultCache(
            self.config.get("cache", "cache_dir", default="./cache")
        )
        self.cache.enabled = self.config.get("cache", "enabled", default=True)

        self.patient_data_dict: Dict[str, PatientData] = {}
        self.match_results: List[MatchResult] = []
        self.anomalies: List[Anomaly] = []
        self.rule_engine: Optional[RuleEngine] = None
        self.batch_result: Optional[BatchAuditResult] = None

    def load_data(self, orders_csv: str, charges_csv: str, use_cache: bool = True) -> Dict[str, PatientData]:
        """加载医嘱和计费数据"""
        logger = logging.getLogger(__name__)
        logger.info("=" * 60)
        logger.info("步骤 1/4: 加载数据")
        logger.info("=" * 60)

        # 尝试从缓存加载
        if use_cache:
            cached_data = self.cache.load("patient_data")
            if cached_data:
                logger.info("从缓存加载患者数据")
                # 重建PatientData对象
                from src.core.data_loader import create_patient_data
                from src.core.models import OrderRecord, ChargeItem
                from datetime import datetime

                self.patient_data_dict = {}
                for pid, pdata in cached_data.items():
                    orders = [
                        OrderRecord(
                            order_id=o["order_id"],
                            patient_id=o["patient_id"],
                            order_time=datetime.fromisoformat(o["order_time"]),
                            dept=o["dept"],
                            order_type=o["order_type"],
                            item_code=o["item_code"],
                            item_name=o["item_name"],
                            dosage=o.get("dosage", 0.0),
                            dosage_unit=o.get("dosage_unit", ""),
                            frequency=o.get("frequency", ""),
                        )
                        for o in pdata.get("orders", [])
                    ]
                    charges = [
                        ChargeItem(
                            item_id=c["item_id"],
                            patient_id=c["patient_id"],
                            charge_time=datetime.fromisoformat(c["charge_time"]),
                            item_code=c["item_code"],
                            item_name=c["item_name"],
                            unit_price=c["unit_price"],
                            quantity=c["quantity"],
                            total_cost=c["total_cost"],
                            order_id=c.get("order_id"),
                        )
                        for c in pdata.get("charges", [])
                    ]
                    self.patient_data_dict[pid] = create_patient_data(pid, orders, charges)

                logger.info(f"成功从缓存加载 {len(self.patient_data_dict)} 位患者数据")
                return self.patient_data_dict

        # 从CSV文件加载
        logger.info(f"加载医嘱数据: {orders_csv}")
        logger.info(f"加载计费数据: {charges_csv}")

        self.patient_data_dict = load_all_patient_data(orders_csv, charges_csv)

        # 保存到缓存
        if use_cache:
            cache_data = {
                pid: {
                    "orders": [o.to_dict() for o in pdata.orders],
                    "charges": [c.to_dict() for c in pdata.charges],
                }
                for pid, pdata in self.patient_data_dict.items()
            }
            self.cache.save("patient_data", cache_data)

        logger.info(f"成功加载 {len(self.patient_data_dict)} 位患者数据")
        return self.patient_data_dict

    def run_matching(self) -> List[MatchResult]:
        """执行匹配流程"""
        logger = logging.getLogger(__name__)
        logger.info("=" * 60)
        logger.info("步骤 2/4: 执行匹配")
        logger.info("=" * 60)

        # 精确匹配
        logger.info("执行精确匹配...")
        matcher = MatcherEngine(
            time_window_days=self.config.get("matching", "time_window_days", default=7)
        )
        exact_results = matcher.match(self.patient_data_dict)
        exact_stats = matcher.get_statistics()
        logger.info(f"精确匹配完成: 匹配 {len(exact_results)} 条")
        logger.info(f"  - 编码匹配: {exact_stats.matched_by_code}")
        logger.info(f"  - ID匹配: {exact_stats.matched_by_id}")
        logger.info(f"  - 时间窗口匹配: {exact_stats.matched_by_time_window}")

        self.match_results = exact_results

        # 模糊匹配（可选）
        if self.config.get("matching", "enable_fuzzy_match", default=True):
            logger.info("执行模糊匹配...")
            threshold = self.config.get("matching", "fuzzy_similarity_threshold", default=0.7)
            fuzzy_results, fuzzy_stats = fuzzy_match_all_patients(
                self.patient_data_dict,
                similarity_threshold=threshold
            )
            logger.info(f"模糊匹配完成: 新增 {len(fuzzy_results)} 条")
            logger.info(f"  - 高相似度: {fuzzy_stats.high_similarity_matches}")
            logger.info(f"  - 低相似度: {fuzzy_stats.low_similarity_matches}")
            logger.info(f"  - 别名匹配: {fuzzy_stats.alias_matches}")

            self.match_results.extend(fuzzy_results)

        # 汇总统计
        total_match_rate = (len(self.match_results) / sum(
            len(p.orders) for p in self.patient_data_dict.values()
        ) * 100) if self.patient_data_dict else 0

        logger.info(f"匹配总计: {len(self.match_results)} 条, 匹配率: {total_match_rate:.2f}%")

        return self.match_results

    def run_rule_detection(self) -> List[Anomaly]:
        """执行规则检测"""
        logger = logging.getLogger(__name__)
        logger.info("=" * 60)
        logger.info("步骤 3/4: 规则检测")
        logger.info("=" * 60)

        # 创建规则引擎
        self.rule_engine = RuleEngine()

        # 注册基础规则
        base_rules = create_rules_with_config(
            quantity_tolerance=self.config.get("rules", "quantity_tolerance", default=0.05)
        )
        for rule in base_rules.get_all_rules():
            self.rule_engine.register_rule(
                rule,
                enabled=(rule.name in self.config.get("rules", "enabled_rules", default=[]))
            )

        # 注册时间规则
        time_rules = create_time_rules_with_config(
            max_gap_days=self.config.get("rules", "max_gap_days", default=30),
            discharge_gap_days=self.config.get("rules", "discharge_gap_days", default=7)
        )
        for rule in time_rules:
            self.rule_engine.register_rule(
                rule,
                enabled=(rule.name in self.config.get("rules", "enabled_rules", default=[]))
            )

        logger.info(f"已注册 {len(self.rule_engine.get_all_rules())} 条规则")
        logger.info(f"启用规则: {[r.name for r in self.rule_engine.get_enabled_rules()]}")

        # 按患者执行规则
        all_anomalies: List[Anomaly] = []

        for patient_id, patient_data in self.patient_data_dict.items():
            # 获取该患者的匹配结果
            patient_matches = [
                m for m in self.match_results
                if (m.order_record and m.order_record.patient_id == patient_id) or
                   (m.charge_item and m.charge_item.patient_id == patient_id)
            ]

            # 执行规则检测
            patient_anomalies = self.rule_engine.execute(patient_data, patient_matches)
            all_anomalies.extend(patient_anomalies)

            logger.info(f"患者 {patient_id}: 检测到 {len(patient_anomalies)} 个异常")

        self.anomalies = all_anomalies

        # 统计汇总
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for anomaly in self.anomalies:
            severity_counts[anomaly.severity.value] += 1

        logger.info(f"规则检测完成: 共检测到 {len(self.anomalies)} 个异常")
        logger.info(f"  - 严重(Critical): {severity_counts['critical']}")
        logger.info(f"  - 高(High): {severity_counts['high']}")
        logger.info(f"  - 中(Medium): {severity_counts['medium']}")
        logger.info(f"  - 低(Low): {severity_counts['low']}")

        return self.anomalies

    def generate_report(
        self,
        output_path: Optional[str] = None,
        output_format: str = "json"
    ) -> BatchAuditResult:
        """生成审计报告"""
        logger = logging.getLogger(__name__)
        logger.info("=" * 60)
        logger.info("步骤 4/4: 生成报告")
        logger.info("=" * 60)

        # 生成每个患者的报告
        patient_reports: List[AuditReport] = []

        for patient_id, patient_data in self.patient_data_dict.items():
            # 获取该患者的匹配结果和异常
            patient_matches = [
                m for m in self.match_results
                if (m.order_record and m.order_record.patient_id == patient_id) or
                   (m.charge_item and m.charge_item.patient_id == patient_id)
            ]
            patient_anomalies = [a for a in self.anomalies if a.patient_id == patient_id]

            # 生成患者报告
            report = generate_patient_report(
                patient_id=patient_id,
                orders=patient_data.orders,
                charges=patient_data.charges,
                match_results=patient_matches,
                anomalies=patient_anomalies
            )
            patient_reports.append(report)

        # 生成批量报告
        report_generator = ReportGenerator()
        self.batch_result = report_generator.generate(patient_reports)

        # 打印摘要
        report_generator.print_summary()

        # 导出报告
        if output_path:
            self._export_report(output_path, output_format)
        else:
            output_dir = Path(self.config.get("output", "output_dir", default="./output"))
            output_dir.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            default_path = str(output_dir / f"audit_report_{timestamp}")

            self._export_report(default_path, output_format)

        return self.batch_result

    def _export_report(self, output_path: str, output_format: str):
        """导出报告到文件"""
        logger = logging.getLogger(__name__)

        # 确保输出目录存在
        output_dir = Path(output_path).parent
        if output_dir and not output_dir.exists():
            output_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"创建输出目录: {output_dir}")

        if output_format == "json":
            export_report_to_json(self.batch_result, f"{output_path}.json")
            logger.info(f"JSON报告已导出: {output_path}.json")
        elif output_format == "markdown":
            export_report_to_markdown(self.batch_result, f"{output_path}.md")
            logger.info(f"Markdown报告已导出: {output_path}.md")
        else:
            # 同时导出两种格式
            export_report_to_json(self.batch_result, f"{output_path}.json")
            export_report_to_markdown(self.batch_result, f"{output_path}.md")
            logger.info(f"报告已导出: {output_path}.json 和 {output_path}.md")

    def run_full_audit(
        self,
        orders_csv: str,
        charges_csv: str,
        output_path: Optional[str] = None,
        output_format: str = "json",
        use_cache: bool = True
    ) -> BatchAuditResult:
        """运行完整审计流程"""
        logger = logging.getLogger(__name__)

        logger.info("医嘱计费一致性审计器 - 开始运行")
        logger.info(f"医嘱数据: {orders_csv}")
        logger.info(f"计费数据: {charges_csv}")
        logger.info(f"输出格式: {output_format}")

        # 创建进度跟踪器
        progress = ProgressTracker(4, "审计进度")

        # 步骤1: 加载数据
        progress.update("加载数据")
        self.load_data(orders_csv, charges_csv, use_cache=use_cache)

        # 步骤2: 执行匹配
        progress.update("执行匹配")
        self.run_matching()

        # 步骤3: 规则检测
        progress.update("规则检测")
        self.run_rule_detection()

        # 步骤4: 生成报告
        progress.update("生成报告")
        result = self.generate_report(output_path, output_format)

        progress.finish()

        logger.info("=" * 60)
        logger.info("审计完成!")
        logger.info("=" * 60)

        return result


def main():
    """命令行入口"""
    import argparse

    parser = argparse.ArgumentParser(
        description="医嘱计费一致性审计器 - 自动比对HIS医嘱数据与医保计费明细"
    )
    parser.add_argument(
        "--orders", "-o",
        required=True,
        help="医嘱数据CSV文件路径"
    )
    parser.add_argument(
        "--charges", "-c",
        required=True,
        help="计费数据CSV文件路径"
    )
    parser.add_argument(
        "--output", "-w",
        help="输出报告路径（不含扩展名）"
    )
    parser.add_argument(
        "--format", "-f",
        choices=["json", "markdown", "both"],
        default="json",
        help="输出报告格式（默认: json）"
    )
    parser.add_argument(
        "--config", "-cfg",
        help="配置文件路径"
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="禁用缓存"
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="日志级别（默认: INFO）"
    )

    args = parser.parse_args()

    # 设置日志
    setup_logging(log_level=args.log_level)

    # 加载配置
    config = AuditConfig(config_path=args.config)

    # 创建审计引擎
    engine = AuditEngine(config=config)

    # 运行审计
    output_format = args.format
    result = engine.run_full_audit(
        orders_csv=args.orders,
        charges_csv=args.charges,
        output_path=args.output,
        output_format=output_format,
        use_cache=not args.no_cache
    )

    # 输出最终结果摘要
    print("\n" + "=" * 60)
    print("审计结果摘要")
    print("=" * 60)
    print(f"总患者数: {result.total_patients}")
    print(f"总医嘱数: {result.total_orders}")
    print(f"总计费数: {result.total_charges}")
    print(f"匹配成功: {result.total_matched}")
    print(f"匹配率: {result.overall_match_rate}%")
    print(f"检测异常: {result.total_anomalies}")
    print(f"异常率: {result.overall_anomaly_rate}%")
    print("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())
