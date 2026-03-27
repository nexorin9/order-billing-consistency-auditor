"""
示例数据生成脚本
生成用于测试的医嘱和计费示例数据

生成内容：
- 50条正常医嘱记录（含正确匹配的计费）
- 10条异常医嘱记录（开了没计）
- 10条异常计费记录（计了没开）
- 5条量不匹配记录
- 5条码不匹配记录
"""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

# 项目目录
PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# 基础日期（作为参考点）
BASE_DATE = datetime(2026, 3, 15)

# 科室列表
DEPTS = ["内科", "外科", "儿科", "妇产科", "骨科", "神经科", "心内科", "呼吸科", "消化科", "急诊科"]

# 医嘱类型
ORDER_TYPES = ["药品", "检查", "检验", "治疗", "手术", "护理"]

# 常见医嘱项目（编码、名称、默认剂量、默认单位、默认单价）
ORDER_ITEMS = [
    # 检查类
    ("C0001", "CT头部平扫", 1.0, "次", 350.0),
    ("C0002", "CT胸部平扫", 1.0, "次", 400.0),
    ("C0003", "CT腹部平扫", 1.0, "次", 420.0),
    ("C0004", "MRI头部", 1.0, "次", 680.0),
    ("C0005", "MRI脊椎", 1.0, "次", 720.0),
    ("C0006", "B超腹部", 1.0, "次", 120.0),
    ("C0007", "B超心脏", 1.0, "次", 150.0),
    ("C0008", "心电图", 1.0, "次", 30.0),
    ("C0009", "X光胸片", 1.0, "次", 60.0),
    ("C0010", "X光腹片", 1.0, "次", 55.0),
    # 检验类
    ("L0001", "血常规", 1.0, "次", 25.0),
    ("L0002", "尿常规", 1.0, "次", 20.0),
    ("L0003", "生化全套", 1.0, "次", 180.0),
    ("L0004", "肝功能", 1.0, "次", 60.0),
    ("L0005", "肾功能", 1.0, "次", 50.0),
    ("L0006", "血糖", 1.0, "次", 15.0),
    ("L0007", "血脂", 1.0, "次", 45.0),
    ("L0008", "凝血功能", 1.0, "次", 80.0),
    # 药品类
    ("D0001", "注射用头孢", 1.0, "支", 35.0),
    ("D0002", "葡萄糖注射液", 1.0, "瓶", 8.0),
    ("D0003", "氯化钠注射液", 1.0, "瓶", 6.0),
    ("D0004", "阿司匹林", 1.0, "盒", 18.0),
    ("D0005", "布洛芬", 1.0, "盒", 15.0),
    # 治疗类
    ("T0001", "静脉输液", 1.0, "次", 15.0),
    ("T0002", "肌肉注射", 1.0, "次", 5.0),
    ("T0003", "换药", 1.0, "次", 25.0),
    ("T0004", "雾化吸入", 1.0, "次", 20.0),
    ("T0005", "吸氧", 1.0, "小时", 8.0),
]

# 频次
FREQUENCIES = ["qd", "bid", "tid", "qid", "prn", "st"]


def random_date(days_range=30, hours_range=12):
    """生成随机日期"""
    days = random.randint(0, days_range)
    hours = random.randint(0, hours_range)
    return BASE_DATE + timedelta(days=days, hours=hours)


def generate_order_id(order_type, index):
    """生成医嘱ID"""
    prefix_map = {"药品": "D", "检查": "C", "检验": "L", "治疗": "T", "手术": "O", "护理": "N"}
    prefix = prefix_map.get(order_type, "X")
    return f"ORD{prefix}{index:05d}"


def generate_charge_id(item_type, index):
    """生成计费ID"""
    prefix_map = {"检查": "C", "检验": "L", "药品": "D", "治疗": "T", "手术": "O", "护理": "N"}
    prefix = prefix_map.get(item_type, "X")
    return f"CHG{prefix}{index:05d}"


def generate_patient_id(index):
    """生成患者ID"""
    return f"P{index:06d}"


def generate_order_record(index, patient_id, order_time, dept):
    """生成单条医嘱记录"""
    item = random.choice(ORDER_ITEMS)
    order_type = "检验" if item[0].startswith("L") else "检查" if item[0].startswith("C") else "药品" if item[0].startswith("D") else "治疗"
    dosage = item[2] * random.choice([0.5, 1.0, 1.5, 2.0])
    total_price = item[4] * dosage

    return {
        "order_id": generate_order_id(order_type, index),
        "patient_id": patient_id,
        "order_time": order_time.strftime("%Y-%m-%d %H:%M:%S"),
        "dept": dept,
        "order_type": order_type,
        "item_code": item[0],
        "item_name": item[1],
        "dosage": dosage,
        "dosage_unit": item[3],
        "frequency": random.choice(FREQUENCIES),
        "unit": item[3],
        "price": item[4],
        "total_price": round(total_price, 2)
    }


def generate_charge_record(index, patient_id, charge_time, order_id, dept, item_code=None, item_name=None, quantity=None):
    """生成单条计费记录"""
    # 如果没有指定项目，随机选择一个
    if item_code is None:
        item = random.choice(ORDER_ITEMS)
        item_code = item[0]
        item_name = item[1]
    else:
        # 根据编码找名称
        for item in ORDER_ITEMS:
            if item[0] == item_code:
                item_name = item[1]
                break
        else:
            item_name = item_name or f"项目{item_code}"

    # 查找项目单价
    unit_price = 0.0
    for item in ORDER_ITEMS:
        if item[0] == item_code:
            unit_price = item[4]
            break
    else:
        unit_price = 50.0  # 默认单价

    if quantity is None:
        quantity = random.choice([0.5, 1.0, 1.5, 2.0])

    total_cost = round(unit_price * quantity, 2)

    return {
        "item_id": generate_charge_id("检查", index),
        "patient_id": patient_id,
        "charge_time": charge_time.strftime("%Y-%m-%d %H:%M:%S"),
        "item_code": item_code,
        "item_name": item_name,
        "unit_price": unit_price,
        "quantity": quantity,
        "total_cost": total_cost,
        "order_id": order_id if order_id else "",
        "dept": dept,
        "operator": f"操作员{random.randint(1, 10):02d}"
    }


def write_orders_csv(filename, orders):
    """写入医嘱CSV文件"""
    fieldnames = ["order_id", "patient_id", "order_time", "dept", "order_type",
                  "item_code", "item_name", "dosage", "dosage_unit", "frequency", "unit", "price", "total_price"]
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(orders)
    print(f"生成医嘱文件: {filename} ({len(orders)} 条记录)")


def write_charges_csv(filename, charges):
    """写入计费CSV文件"""
    fieldnames = ["item_id", "patient_id", "charge_time", "item_code", "item_name",
                  "unit_price", "quantity", "total_cost", "order_id", "dept", "operator"]
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(charges)
    print(f"生成计费文件: {filename} ({len(charges)} 条记录)")


def generate_normal_records():
    """生成50条正常医嘱记录（含正确匹配的计费）"""
    print("\n=== 生成正常记录 ===")
    orders = []
    charges = []
    order_counter = 1
    charge_counter = 1

    # 10个患者，每个5条医嘱
    for patient_idx in range(1, 11):
        patient_id = generate_patient_id(patient_idx)
        dept = random.choice(DEPTS)

        for _ in range(5):
            order_time = random_date(20, 10)
            order = generate_order_record(order_counter, patient_id, order_time, dept)
            orders.append(order)

            # 生成匹配的计费（时间在医嘱后0-2天）
            charge_time = order_time + timedelta(days=random.randint(0, 2), hours=random.randint(0, 12))
            charge = generate_charge_record(
                charge_counter, patient_id, charge_time,
                order["order_id"], dept,
                item_code=order["item_code"], item_name=order["item_name"],
                quantity=order["dosage"]
            )
            charges.append(charge)

            order_counter += 1
            charge_counter += 1

    return orders, charges


def generate_order_without_charge():
    """生成10条异常医嘱记录（开了没计）"""
    print("\n=== 生成开了没计异常记录 ===")
    orders = []
    order_counter = 501  # 避免与正常记录ID冲突

    for patient_idx in range(11, 16):  # 5个新患者
        patient_id = generate_patient_id(patient_idx)
        dept = random.choice(DEPTS)

        for _ in range(2):
            order_time = random_date(25, 8)
            order = generate_order_record(order_counter, patient_id, order_time, dept)
            orders.append(order)
            order_counter += 1

    return orders


def generate_charge_without_order():
    """生成10条异常计费记录（计了没开）"""
    print("\n=== 生成计了没开异常记录 ===")
    charges = []
    charge_counter = 501  # 避免与正常记录ID冲突

    for patient_idx in range(16, 21):  # 5个新患者
        patient_id = generate_patient_id(patient_idx)
        dept = random.choice(DEPTS)

        for _ in range(2):
            charge_time = random_date(22, 10)
            # 计费有order_id但医嘱不存在（通过不匹配的ID）
            charge = generate_charge_record(
                charge_counter, patient_id, charge_time,
                f"ORD_NONEXIST{charge_counter:05d}", dept  # 不存在的医嘱ID
            )
            charges.append(charge)
            charge_counter += 1

    return charges


def generate_quantity_mismatch():
    """生成5条量不匹配记录"""
    print("\n=== 生成量不匹配异常记录 ===")
    orders = []
    charges = []
    order_counter = 601
    charge_counter = 601

    for patient_idx in range(21, 23):  # 2个新患者
        patient_id = generate_patient_id(patient_idx)
        dept = random.choice(DEPTS)

        for _ in range(2):
            order_time = random_date(18, 6)
            order = generate_order_record(order_counter, patient_id, order_time, dept)
            orders.append(order)

            # 计费数量与医嘱剂量不一致（差异超过20%）
            mismatch_quantity = order["dosage"] * random.choice([0.3, 0.5, 2.5, 3.0])
            charge_time = order_time + timedelta(hours=random.randint(1, 24))
            charge = generate_charge_record(
                charge_counter, patient_id, charge_time,
                order["order_id"], dept,
                item_code=order["item_code"], item_name=order["item_name"],
                quantity=mismatch_quantity
            )
            charges.append(charge)

            order_counter += 1
            charge_counter += 1

    # 添加1条额外的量不匹配（订单计费都有但数量差异明显）
    patient_id = generate_patient_id(23)
    dept = random.choice(DEPTS)
    order_time = random_date(15, 8)
    order = generate_order_record(order_counter, patient_id, order_time, dept)
    orders.append(order)

    mismatch_quantity = order["dosage"] * 0.25  # 只计了25%
    charge_time = order_time + timedelta(hours=random.randint(1, 12))
    charge = generate_charge_record(
        charge_counter, patient_id, charge_time,
        order["order_id"], dept,
        item_code=order["item_code"], item_name=order["item_name"],
        quantity=mismatch_quantity
    )
    charges.append(charge)

    return orders, charges


def generate_code_mismatch():
    """生成5条码不匹配记录"""
    print("\n=== 生成码不匹配异常记录 ===")
    orders = []
    charges = []
    order_counter = 701
    charge_counter = 701

    # CT相关编码不匹配
    ct_items = [item for item in ORDER_ITEMS if item[0].startswith("C")]
    other_items = [item for item in ORDER_ITEMS if not item[0].startswith("C")]

    for patient_idx in range(24, 27):  # 3个新患者
        patient_id = generate_patient_id(patient_idx)
        dept = random.choice(DEPTS)

        for _ in range(2):
            order_time = random_date(12, 10)

            # 医嘱用CT项目
            order_item = random.choice(ct_items)
            order = {
                "order_id": generate_order_id("检查", order_counter),
                "patient_id": patient_id,
                "order_time": order_time.strftime("%Y-%m-%d %H:%M:%S"),
                "dept": dept,
                "order_type": "检查",
                "item_code": order_item[0],
                "item_name": order_item[1],
                "dosage": order_item[2],
                "dosage_unit": order_item[3],
                "frequency": random.choice(FREQUENCIES),
                "unit": order_item[3],
                "price": order_item[4],
                "total_price": order_item[4]
            }
            orders.append(order)

            # 计费用不同的编码（但名称相似）
            charge_item = random.choice(ct_items)
            while charge_item[0] == order_item[0]:
                charge_item = random.choice(ct_items)

            charge_time = order_time + timedelta(hours=random.randint(1, 12))
            charge = generate_charge_record(
                charge_counter, patient_id, charge_time,
                order["order_id"], dept,
                item_code=charge_item[0], item_name=charge_item[1],
                quantity=order["dosage"]
            )
            charges.append(charge)

            order_counter += 1
            charge_counter += 1

    # 再加2条检验类编码不匹配
    lab_items = [item for item in ORDER_ITEMS if item[0].startswith("L")]
    for _ in range(2):
        patient_id = generate_patient_id(27)
        dept = random.choice(DEPTS)
        order_time = random_date(10, 8)

        order_item = random.choice(lab_items)
        order = {
            "order_id": generate_order_id("检验", order_counter),
            "patient_id": patient_id,
            "order_time": order_time.strftime("%Y-%m-%d %H:%M:%S"),
            "dept": dept,
            "order_type": "检验",
            "item_code": order_item[0],
            "item_name": order_item[1],
            "dosage": order_item[2],
            "dosage_unit": order_item[3],
            "frequency": random.choice(FREQUENCIES),
            "unit": order_item[3],
            "price": order_item[4],
            "total_price": order_item[4]
        }
        orders.append(order)

        # 计费编码不同
        charge_item = random.choice(lab_items)
        while charge_item[0] == order_item[0]:
            charge_item = random.choice(lab_items)

        charge_time = order_time + timedelta(hours=random.randint(1, 12))
        charge = generate_charge_record(
            charge_counter, patient_id, charge_time,
            order["order_id"], dept,
            item_code=charge_item[0], item_name=charge_item[1],
            quantity=order["dosage"]
        )
        charges.append(charge)

        order_counter += 1
        charge_counter += 1

    return orders, charges


def generate_data_readme():
    """生成数据说明文档"""
    content = """# 示例数据说明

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
"""
    readme_path = DATA_DIR / "README.md"
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"生成数据说明: {readme_path}")


def main():
    """主函数：生成所有示例数据"""
    print("=" * 50)
    print("医嘱计费一致性审计器 - 示例数据生成")
    print("=" * 50)

    all_orders = []
    all_charges = []

    # 1. 生成正常记录
    normal_orders, normal_charges = generate_normal_records()
    all_orders.extend(normal_orders)
    all_charges.extend(normal_charges)

    # 2. 生成开了没计异常
    no_charge_orders = generate_order_without_charge()
    all_orders.extend(no_charge_orders)

    # 3. 生成计了没开异常
    no_order_charges = generate_charge_without_order()
    all_charges.extend(no_order_charges)

    # 4. 生成量不匹配异常
    qm_orders, qm_charges = generate_quantity_mismatch()
    all_orders.extend(qm_orders)
    all_charges.extend(qm_charges)

    # 5. 生成码不匹配异常
    cm_orders, cm_charges = generate_code_mismatch()
    all_orders.extend(cm_orders)
    all_charges.extend(cm_charges)

    # 写入单独的文件
    print("\n=== 写入CSV文件 ===")
    write_orders_csv(DATA_DIR / "orders_normal.csv", normal_orders)
    write_charges_csv(DATA_DIR / "charges_normal.csv", normal_charges)
    write_orders_csv(DATA_DIR / "orders_no_charge.csv", no_charge_orders)
    write_charges_csv(DATA_DIR / "charges_no_order.csv", no_order_charges)
    write_orders_csv(DATA_DIR / "orders_quantity_mismatch.csv", qm_orders)
    write_charges_csv(DATA_DIR / "charges_quantity_mismatch.csv", qm_charges)
    write_orders_csv(DATA_DIR / "orders_code_mismatch.csv", cm_orders)
    write_charges_csv(DATA_DIR / "charges_code_mismatch.csv", cm_charges)

    # 写入合并文件（方便测试）
    all_orders_combined = normal_orders + no_charge_orders + qm_orders + cm_orders
    all_charges_combined = normal_charges + no_order_charges + qm_charges + cm_charges
    write_orders_csv(DATA_DIR / "orders_combined.csv", all_orders_combined)
    write_charges_csv(DATA_DIR / "charges_combined.csv", all_charges_combined)

    # 生成数据说明
    generate_data_readme()

    # 统计
    print("\n" + "=" * 50)
    print("生成统计")
    print("=" * 50)
    print(f"医嘱记录总数: {len(all_orders_combined)}")
    print(f"计费记录总数: {len(all_charges_combined)}")
    print(f"  - 正常匹配: {len(normal_orders)} 条")
    print(f"  - 开了没计: {len(no_charge_orders)} 条")
    print(f"  - 计了没开: {len(no_order_charges)} 条")
    print(f"  - 量不匹配: {len(qm_orders)} 条")
    print(f"  - 码不匹配: {len(cm_orders)} 条")
    print("\n示例数据生成完成！")


if __name__ == "__main__":
    random.seed(42)  # 设置随机种子，确保可重复
    main()