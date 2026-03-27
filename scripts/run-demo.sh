#!/bin/bash
# run-demo.sh - 运行演示命令
# 使用示例数据演示完整的审计流程

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 切换到项目根目录
cd "$PROJECT_ROOT"

echo "========================================"
echo "医嘱计费一致性审计器 - 演示模式"
echo "========================================"
echo ""

# 检查Python环境
if ! command -v python &> /dev/null; then
    echo "错误: 未找到Python环境"
    exit 1
fi

# 检查数据文件是否存在
ORDERS_FILE="data/orders_combined.csv"
CHARGES_FILE="data/charges_combined.csv"

if [ ! -f "$ORDERS_FILE" ]; then
    echo "正在生成示例数据..."
    python data/generate_sample_data.py
    if [ $? -ne 0 ]; then
        echo "生成示例数据失败"
        exit 1
    fi
fi

if [ ! -f "$ORDERS_FILE" ] || [ ! -f "$CHARGES_FILE" ]; then
    echo "错误: 示例数据文件不存在"
    echo "请先运行: bash scripts/generate-data.sh"
    exit 1
fi

echo "医嘱数据: $ORDERS_FILE"
echo "计费数据: $CHARGES_FILE"
echo ""

# 运行审计
echo "开始审计..."
echo ""

python -m src.main --orders "$ORDERS_FILE" --charges "$CHARGES_FILE" --format both

if [ $? -eq 0 ]; then
    echo ""
    echo "========================================"
    echo "演示完成！"
    echo "========================================"
    echo "报告已生成在 output/ 目录下"
else
    echo ""
    echo "演示运行失败"
    exit 1
fi