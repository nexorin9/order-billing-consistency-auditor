# 医嘱计费一致性审计器

自动比对 HIS 医嘱数据与医保计费明细，检测"说一套做一套"的计费异常（开了没计、计了没开、量不匹配、码不匹配），生成审计报告，帮助医院发现计费漏洞、减少医保扣款。

## 功能说明

### 核心功能

- **精确匹配**：基于医嘱编码和计费编码的精确匹配
- **模糊匹配**：基于名称相似度的智能模糊匹配，支持医院常用别名映射
- **异常检测**：四大类异常检测规则
  - 开了没计：医嘱存在但无匹配计费
  - 计了没开：计费存在但无匹配医嘱
  - 量不匹配：医嘱剂量与计费数量不一致
  - 码不匹配：医嘱和计费用了不同编码
- **时间逻辑检测**：计费时间早于医嘱时间、出院后补计费等异常
- **LLM 辅助分析**：可选的 LLM 异常解释（需要 API Key）
- **多样化报告**：支持 JSON 和 Markdown 格式输出

### 技术栈

- **Python**：数据处理、规则引擎、LLM 集成
- **TypeScript/Node.js**：CLI 交互界面

## 安装指南

### Python 依赖

```bash
pip install -r requirements.txt
```

### Node.js 依赖

```bash
npm install
```

### 编译 TypeScript

```bash
npm run build
```

## 使用方法

### 快速开始（使用示例数据）

```bash
# Windows
.\scripts\run-demo.ps1

# Linux/Mac
./scripts/run-demo.sh
```

### 审计命令

```bash
node dist/cli/index.js audit --orders data/orders.csv --charges data/charges.csv --output report.json
```

参数说明：
- `--orders`：HIS 医嘱数据 CSV 文件路径
- `--charges`：医保计费明细 CSV 文件路径
- `--output`：输出报告路径（可选，默认为 report.json）
- `--format`：输出格式，可选 json/markdown（可选，默认为 json）
- `--llm`：启用 LLM 异常分析（可选，需要 OPENAI_API_KEY 环境变量）

### 查看帮助

```bash
node dist/cli/index.js --help
```

## 输入文件格式

### 医嘱数据 CSV（orders.csv）

| 字段 | 类型 | 说明 |
|------|------|------|
| order_id | string | 医嘱ID |
| patient_id | string | 患者ID |
| order_time | datetime | 医嘱时间 |
| dept | string | 科室 |
| order_type | string | 医嘱类型 |
| item_code | string | 项目编码 |
| item_name | string | 项目名称 |
| dosage | number | 剂量 |
| frequency | string | 频率 |

### 计费明细 CSV（charges.csv）

| 字段 | 类型 | 说明 |
|------|------|------|
| item_id | string | 计费ID |
| patient_id | string | 患者ID |
| charge_time | datetime | 计费时间 |
| item_code | string | 项目编码 |
| item_name | string | 项目名称 |
| unit_price | number | 单价 |
| quantity | number | 数量 |
| total_cost | number | 总费用 |
| order_id | string | 关联医嘱ID（可选） |

## 输出报告示例

```json
{
  "summary": {
    "total_patients": 10,
    "total_orders": 50,
    "total_charges": 55,
    "matched_count": 45,
    "match_rate": 0.90,
    "anomalies_count": 12
  },
  "anomalies": [
    {
      "type": "ORDER_WITHOUT_CHARGE",
      "severity": "HIGH",
      "order_id": "ORD001",
      "description": "医嘱存在但无匹配计费"
    }
  ]
}
```

## 配置文件

系统配置文件为 `config.json`，包含以下配置项：

### 匹配配置 (matching)

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `time_window_days` | int | 7 | 时间窗口天数（精确匹配在此范围内查找） |
| `fuzzy_similarity_threshold` | float | 0.7 | 模糊匹配相似度阈值（0-1） |
| `enable_fuzzy_match` | bool | true | 是否启用模糊匹配 |

### 规则配置 (rules)

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `quantity_tolerance` | float | 0.05 | 数量不匹配容差（5%） |
| `max_gap_days` | int | 30 | 医嘱与计费最大时间间隔（天） |
| `discharge_gap_days` | int | 7 | 出院后补计费最大天数 |
| `enabled_rules` | array | 全部启用 | 启用的规则列表 |

### 报告配置 (output)

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `format` | string | json | 输出格式（json/markdown） |
| `output_dir` | string | ./output | 输出目录 |

### 日志配置 (logging)

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `level` | string | INFO | 日志级别（DEBUG/INFO/WARNING/ERROR） |

### 缓存配置 (cache)

| 配置项 | 类型 | 默认值 | 说明 |
|--------|------|--------|------|
| `enabled` | bool | true | 是否启用缓存 |
| `cache_dir` | string | ./cache | 缓存目录 |

## 项目结构

```
order-billing-consistency-auditor/
├── src/
│   ├── core/                    # 核心引擎
│   │   ├── models.py           # 数据模型
│   │   ├── data_loader.py      # 数据导入
│   │   ├── matcher.py          # 精确匹配
│   │   ├── fuzzy_matcher.py    # 模糊匹配
│   │   ├── rules.py            # 异常检测规则
│   │   ├── time_rules.py       # 时间逻辑规则
│   │   └── mapping_table.py    # 编码映射表
│   ├── report/                  # 报告生成
│   │   ├── report_generator.py # 报告生成器
│   │   └── llm_analyzer.py     # LLM分析（可选）
│   └── cli/                     # CLI界面
│       ├── index.ts            # CLI入口
│       ├── colors.ts           # 彩色输出
│       ├── python_bridge.ts    # Python桥接
│       └── commands/           # 子命令
├── data/                        # 示例数据
│   ├── orders_combined.csv     # 合并医嘱数据
│   └── charges_combined.csv    # 合并计费数据
├── scripts/                     # 运行脚本
│   ├── run-demo.ps1            # 演示脚本(Windows)
│   ├── run-demo.sh             # 演示脚本(Linux/Mac)
│   ├── generate-data.ps1       # 数据生成(Windows)
│   └── audit-all.ps1           # 批量审计(Windows)
├── config.json                  # 系统配置
├── requirements.txt             # Python依赖
├── package.json                # Node.js依赖
└── tsconfig.json               # TypeScript配置
```

## CLI命令详解

### audit - 审计命令（主要功能）

```bash
node dist/cli/index.js audit --orders <医嘱CSV> --charges <计费CSV> [选项]
```

选项：
- `--orders, -o <path>`：医嘱数据CSV文件路径（必填）
- `--charges, -c <path>`：计费数据CSV文件路径（必填）
- `--output, -w <path>`：输出报告路径（不含扩展名）
- `--format, -f <format>`：输出格式，可选 `json`/`markdown`/`both`（默认: json）
- `--config <path>`：配置文件路径（默认: config.json）
- `--no-cache`：禁用缓存
- `--log-level <level>`：日志级别（默认: INFO）

示例：
```bash
# 基础审计
node dist/cli/index.js audit -o data/orders.csv -c data/charges.csv

# 输出Markdown格式报告
node dist/cli/index.js audit -o data/orders.csv -c data/charges.csv -f markdown -w my-report

# 使用自定义配置
node dist/cli/index.js audit -o data/orders.csv -c data/charges.csv --config my-config.json
```

### match - 单独运行匹配

```bash
node dist/cli/index.js match --orders <医嘱CSV> --charges <计费CSV> [选项]
```

选项：
- `--orders, -o <path>`：医嘱数据CSV文件路径（必填）
- `--charges, -c <path>`：计费数据CSV文件路径（必填）
- `--output, -w <path>`：输出文件路径

示例：
```bash
node dist/cli/index.js match -o data/orders.csv -c data/charges.csv -w match-result.json
```

### rules - 单独运行规则检查

```bash
node dist/cli/index.js rules --data <匹配结果JSON> [选项]
```

选项：
- `--data, -d <path>`：匹配结果JSON文件路径
- `--output, -w <path>`：输出文件路径

### report - 生成报告

```bash
node dist/cli/index.js report --input <数据JSON> [选项]
```

选项：
- `--input, -i <path>`：审计数据JSON文件路径
- `--format, -f <format>`：报告格式（默认: json）
- `--output, -w <path>`：输出文件路径

### demo - 使用示例数据演示

```bash
node dist/cli/index.js demo
```

直接使用内置示例数据运行完整审计流程。

## 常见问题

**Q: 匹配率较低怎么办？**
A: 检查医嘱和计费数据的项目编码是否一致，或尝试调整相似度阈值（修改 config.json）。

**Q: LLM 分析需要 API Key 吗？**
A: LLM 分析是可选功能，不需要 API Key 时会使用本地规则分析作为降级方案。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
