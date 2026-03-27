# 示例数据说明

## 数据概述

本目录包含用于测试医嘱计费一致性审计器的示例数据。

## 文件列表

| 文件名 | 说明 | 记录数 |
|--------|------|--------|
| orders_normal.csv | 正常医嘱记录 | 50条 |
| charges_normal.csv | 正常计费记录 | 50条 |
| orders_no_charge.csv | 开了没计（异常医嘱） | 10条 |
| charges_no_order.csv | 计了没开（异常计费） | 10条 |
| orders_quantity_mismatch.csv | 量不匹配（异常） | 5条 |
| charges_quantity_mismatch.csv | 量不匹配（异常） | 5条 |
| orders_code_mismatch.csv | 码不匹配（异常） | 5条 |
| charges_code_mismatch.csv | 码不匹配（异常） | 5条 |

## 数据结构

### 医嘱记录 (orders_*.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| order_id | 字符串 | 医嘱唯一标识 |
| patient_id | 字符串 | 患者ID |
| order_time | 日期时间 | 医嘱下达时间 |
| dept | 字符串 | 科室 |
| order_type | 字符串 | 医嘱类型（药品/检查/检验/治疗/手术/护理） |
| item_code | 字符串 | 项目编码 |
| item_name | 字符串 | 项目名称 |
| dosage | 浮点数 | 剂量 |
| dosage_unit | 字符串 | 剂量单位 |
| frequency | 字符串 | 用药频次 |
| unit | 字符串 | 单位 |
| price | 浮点数 | 单价 |
| total_price | 浮点数 | 总价 |

### 计费记录 (charges_*.csv)

| 字段 | 类型 | 说明 |
|------|------|------|
| item_id | 字符串 | 计费项目ID |
| patient_id | 字符串 | 患者ID |
| charge_time | 日期时间 | 计费时间 |
| item_code | 字符串 | 项目编码 |
| item_name | 字符串 | 项目名称 |
| unit_price | 浮点数 | 单价 |
| quantity | 浮点数 | 数量 |
| total_cost | 浮点数 | 总费用 |
| order_id | 字符串 | 关联医嘱ID（可为空） |
| dept | 字符串 | 执行科室 |
| operator | 字符串 | 操作员 |

## 异常类型说明

### 开了没计 (Order Without Charge)
- 医嘱已下达，但计费记录中无对应项目
- 患者ID范围: P000011 - P000015

### 计了没开 (Charge Without Order)
- 计费记录存在，但无对应医嘱
- 患者ID范围: P000016 - P000020

### 量不匹配 (Quantity Mismatch)
- 医嘱剂量与计费数量不一致（差异超过20%）
- 患者ID范围: P000021 - P000023

### 码不匹配 (Code Mismatch)
- 医嘱和计费用的编码不同（如CT头部 vs CT胸部）
- 患者ID范围: P000024 - P000027

## 使用方法

```bash
# 运行审计
python -m src.main audit --orders data/orders_combined.csv --charges data/charges_combined.csv --output report.json

# 或使用CLI
npx billing-audit audit --orders data/orders_combined.csv --charges data/charges_combined.csv
```

## 注意事项

- 所有数据均为模拟数据，仅供测试使用
- 患者ID命名规则: P + 6位序号
- 医嘱ID命名规则: ORD + 类型前缀 + 5位序号
- 计费ID命名规则: CHG + 类型前缀 + 5位序号
