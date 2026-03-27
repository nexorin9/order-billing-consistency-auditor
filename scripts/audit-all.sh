#!/bin/bash
# audit-all.sh - 批量审计脚本
# 对data目录下所有医嘱和计费文件进行审计

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 切换到项目根目录
cd "$PROJECT_ROOT"

echo "========================================"
echo "医嘱计费一致性审计器 - 批量审计模式"
echo "========================================"
echo ""

# 检查Python环境
if ! command -v python &> /dev/null; then
    echo "错误: 未找到Python环境"
    exit 1
fi

# 创建输出目录
OUTPUT_DIR="output"
mkdir -p "$OUTPUT_DIR"

# 获取所有医嘱文件
ORDER_FILES=(data/orders*.csv)
CHARGE_FILES=(data/charges*.csv)

if [ ${#ORDER_FILES[@]} -eq 0 ] || [ ${#CHARGE_FILES[@]} -eq 0 ]; then
    echo "错误: 未找到数据文件"
    echo "请先运行: bash scripts/generate-data.sh"
    exit 1
fi

echo "找到 ${#ORDER_FILES[@]} 个医嘱文件和 ${#CHARGE_FILES[@]} 个计费文件"
echo ""

# 批量审计函数
invoke_batch_audit() {
    local orders_file="$1"
    local charges_file="$2"
    local output_name="$3"

    echo "----------------------------------------"
    echo "审计: $output_name"
    echo "医嘱: $orders_file"
    echo "计费: $charges_file"
    echo "----------------------------------------"

    local output_path="$OUTPUT_DIR/audit_$output_name"

    python -m src.main --orders "$orders_file" --charges "$charges_file" --output "$output_path" --format both

    if [ $? -eq 0 ]; then
        echo "完成: $output_path"
    else
        echo "失败: $output_name"
    fi
    echo ""
}

# 审计合并文件（主测试）
if [ -f "data/orders_combined.csv" ] && [ -f "data/charges_combined.csv" ]; then
    invoke_batch_audit "data/orders_combined.csv" "data/charges_combined.csv" "combined"
fi

# 审计各类异常文件
if [ -f "data/orders_no_charge.csv" ] && [ -f "data/charges_combined.csv" ]; then
    invoke_batch_audit "data/orders_no_charge.csv" "data/charges_combined.csv" "no_charge"
fi

if [ -f "data/orders_combined.csv" ] && [ -f "data/charges_no_order.csv" ]; then
    invoke_batch_audit "data/orders_combined.csv" "data/charges_no_order.csv" "no_order"
fi

if [ -f "data/orders_quantity_mismatch.csv" ] && [ -f "data/charges_combined.csv" ]; then
    invoke_batch_audit "data/orders_quantity_mismatch.csv" "data/charges_combined.csv" "quantity_mismatch"
fi

if [ -f "data/orders_code_mismatch.csv" ] && [ -f "data/charges_combined.csv" ]; then
    invoke_batch_audit "data/orders_code_mismatch.csv" "data/charges_combined.csv" "code_mismatch"
fi

# 审计正常文件
if [ -f "data/orders_normal.csv" ] && [ -f "data/charges_normal.csv" ]; then
    invoke_batch_audit "data/orders_normal.csv" "data/charges_normal.csv" "normal"
fi

echo "========================================"
echo "批量审计完成！"
echo "========================================"
echo ""
echo "所有报告已保存到: $OUTPUT_DIR/"
ls -1 "$OUTPUT_DIR"/*.json 2>/dev/null || echo "无JSON报告"