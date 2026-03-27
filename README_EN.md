# Order-Billing Consistency Auditor

Automatically compares HIS (Hospital Information System) order data with medical insurance billing details to detect "saying one thing but doing another" billing anomalies (ordered but not charged, charged but not ordered, quantity mismatch, code mismatch), generating audit reports to help hospitals discover billing loopholes and reduce insurance deductions.

## Features

### Core Features

- **Exact Matching**: Based on precise matching of order codes and billing codes
- **Fuzzy Matching**: Intelligent fuzzy matching based on name similarity, supporting common hospital alias mappings
- **Anomaly Detection**: Four major categories of anomaly detection rules
  - Ordered but not charged: Order exists but no matching charge
  - Charged but not ordered: Charge exists but no matching order
  - Quantity mismatch: Order dosage inconsistent with billing quantity
  - Code mismatch: Order and charge use different codes
- **Time Logic Detection**: Anomalies such as charges before order time, post-discharge supplemental charges, etc.
- **LLM-Assisted Analysis**: Optional LLM anomaly explanation (requires API Key)
- **Diversified Reports**: Supports JSON and Markdown format output

### Tech Stack

- **Python**: Data processing, rule engine, LLM integration
- **TypeScript/Node.js**: CLI interactive interface

## Installation Guide

### Python Dependencies

```bash
pip install -r requirements.txt
```

### Node.js Dependencies

```bash
npm install
```

### Compile TypeScript

```bash
npm run build
```

## Usage

### Quick Start (Using Sample Data)

```bash
# Windows
.\scripts\run-demo.ps1

# Linux/Mac
./scripts/run-demo.sh
```

### Audit Command

```bash
node dist/cli/index.js audit --orders data/orders.csv --charges data/charges.csv --output report.json
```

Parameter description:
- `--orders`: HIS order data CSV file path
- `--charges`: Medical insurance billing detail CSV file path
- `--output`: Output report path (optional, default: report.json)
- `--format`: Output format,可选 json/markdown (optional, default: json)
- `--llm`: Enable LLM anomaly analysis (optional, requires OPENAI_API_KEY environment variable)

### View Help

```bash
node dist/cli/index.js --help
```

## Input File Format

### Order Data CSV (orders.csv)

| Field | Type | Description |
|-------|------|-------------|
| order_id | string | Order ID |
| patient_id | string | Patient ID |
| order_time | datetime | Order time |
| dept | string | Department |
| order_type | string | Order type |
| item_code | string | Item code |
| item_name | string | Item name |
| dosage | number | Dosage |
| frequency | string | Frequency |

### Billing Detail CSV (charges.csv)

| Field | Type | Description |
|-------|------|-------------|
| item_id | string | Billing ID |
| patient_id | string | Patient ID |
| charge_time | datetime | Charge time |
| item_code | string | Item code |
| item_name | string | Item name |
| unit_price | number | Unit price |
| quantity | number | Quantity |
| total_cost | number | Total cost |
| order_id | string | Associated order ID (optional) |

## Output Report Example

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
      "description": "Order exists but no matching charge"
    }
  ]
}
```

## Configuration File

The system configuration file is `config.json`, containing the following configuration items:

### Matching Configuration (matching)

| Config Item | Type | Default | Description |
|-------------|------|---------|-------------|
| `time_window_days` | int | 7 | Time window days (exact matching looks within this range) |
| `fuzzy_similarity_threshold` | float | 0.7 | Fuzzy match similarity threshold (0-1) |
| `enable_fuzzy_match` | bool | true | Whether to enable fuzzy matching |

### Rules Configuration (rules)

| Config Item | Type | Default | Description |
|-------------|------|---------|-------------|
| `quantity_tolerance` | float | 0.05 | Quantity mismatch tolerance (5%) |
| `max_gap_days` | int | 30 | Maximum time interval between order and charge (days) |
| `discharge_gap_days` | int | 7 | Maximum days for post-discharge supplemental charges |
| `enabled_rules` | array | all enabled | List of enabled rules |

### Report Configuration (output)

| Config Item | Type | Default | Description |
|-------------|------|---------|-------------|
| `format` | string | json | Output format (json/markdown) |
| `output_dir` | string | ./output | Output directory |

### Logging Configuration (logging)

| Config Item | Type | Default | Description |
|-------------|------|---------|-------------|
| `level` | string | INFO | Log level (DEBUG/INFO/WARNING/ERROR) |

### Cache Configuration (cache)

| Config Item | Type | Default | Description |
|-------------|------|---------|-------------|
| `enabled` | bool | true | Whether to enable cache |
| `cache_dir` | string | ./cache | Cache directory |

## Project Structure

```
order-billing-consistency-auditor/
├── src/
│   ├── core/                    # Core engine
│   │   ├── models.py           # Data models
│   │   ├── data_loader.py      # Data import
│   │   ├── matcher.py          # Exact matching
│   │   ├── fuzzy_matcher.py    # Fuzzy matching
│   │   ├── rules.py            # Anomaly detection rules
│   │   ├── time_rules.py       # Time logic rules
│   │   └── mapping_table.py    # Code mapping table
│   ├── report/                  # Report generation
│   │   ├── report_generator.py # Report generator
│   │   └── llm_analyzer.py     # LLM analysis (optional)
│   └── cli/                     # CLI interface
│       ├── index.ts            # CLI entry point
│       ├── colors.ts           # Colored output
│       ├── python_bridge.ts    # Python bridge
│       └── commands/           # Subcommands
├── data/                        # Sample data
│   ├── orders_combined.csv     # Combined order data
│   └── charges_combined.csv    # Combined billing data
├── scripts/                     # Run scripts
│   ├── run-demo.ps1            # Demo script (Windows)
│   ├── run-demo.sh             # Demo script (Linux/Mac)
│   ├── generate-data.ps1       # Data generation (Windows)
│   └── audit-all.ps1           # Batch audit (Windows)
├── config.json                  # System configuration
├── requirements.txt             # Python dependencies
├── package.json                # Node.js dependencies
└── tsconfig.json               # TypeScript configuration
```

## CLI Commands Details

### audit - Audit Command (Main Function)

```bash
node dist/cli/index.js audit --orders <ordersCSV> --charges <chargesCSV> [options]
```

Options:
- `--orders, -o <path>`: Order data CSV file path (required)
- `--charges, -c <path>`: Billing data CSV file path (required)
- `--output, -w <path>`: Output report path (without extension)
- `--format, -f <format>`: Output format,可选 `json`/`markdown`/`both` (default: json)
- `--config <path>`: Configuration file path (default: config.json)
- `--no-cache`: Disable cache
- `--log-level <level>`: Log level (default: INFO)

Examples:
```bash
# Basic audit
node dist/cli/index.js audit -o data/orders.csv -c data/charges.csv

# Output Markdown format report
node dist/cli/index.js audit -o data/orders.csv -c data/charges.csv -f markdown -w my-report

# Use custom configuration
node dist/cli/index.js audit -o data/orders.csv -c data/charges.csv --config my-config.json
```

### match - Run Matching Separately

```bash
node dist/cli/index.js match --orders <ordersCSV> --charges <chargesCSV> [options]
```

Options:
- `--orders, -o <path>`: Order data CSV file path (required)
- `--charges, -c <path>`: Billing data CSV file path (required)
- `--output, -w <path>`: Output file path

Example:
```bash
node dist/cli/index.js match -o data/orders.csv -c data/charges.csv -w match-result.json
```

### rules - Run Rules Check Separately

```bash
node dist/cli/index.js rules --data <matchResultJSON> [options]
```

Options:
- `--data, -d <path>`: Match result JSON file path
- `--output, -w <path>`: Output file path

### report - Generate Report

```bash
node dist/cli/index.js report --input <dataJSON> [options]
```

Options:
- `--input, -i <path>`: Audit data JSON file path
- `--format, -f <format>`: Report format (default: json)
- `--output, -w <path>`: Output file path

### demo - Demo with Sample Data

```bash
node dist/cli/index.js demo
```

Runs the complete audit process directly using built-in sample data.

## FAQ

**Q: What if the match rate is low?**
A: Check if the item codes in order and billing data are consistent, or try adjusting the similarity threshold (modify config.json).

**Q: Does LLM analysis require an API Key?**
A: LLM analysis is an optional feature; when no API Key is available, local rule analysis is used as a fallback.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
