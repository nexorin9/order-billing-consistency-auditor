#!/bin/bash
# generate-data.sh - 生成示例数据
# 生成用于测试的医嘱和计费示例数据

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 切换到项目根目录
cd "$PROJECT_ROOT"

echo "========================================"
echo "医嘱计费一致性审计器 - 生成示例数据"
echo "========================================"
echo ""

# 检查Python环境
if ! command -v python &> /dev/null; then
    echo "错误: 未找到Python环境"
    exit 1
fi

# 备份现有数据（如果存在）
DATA_DIR="data"
BACKUP_DIR="$DATA_DIR/backup_$(date +'%Y%m%d_%H%M%S')"

if ls "$DATA_DIR"/*.csv &> /dev/null; then
    echo "检测到现有数据，正在备份..."
    mkdir -p "$BACKUP_DIR"
    cp "$DATA_DIR"/*.csv "$BACKUP_DIR/" 2>/dev/null || true
    echo "备份已保存到: $BACKUP_DIR"
    echo ""
fi

# 运行数据生成脚本
echo "正在生成示例数据..."
python data/generate_sample_data.py

if [ $? -eq 0 ]; then
    echo ""
    echo "========================================"
    echo "示例数据生成完成！"
    echo "========================================"
    echo ""
    echo "生成的数据文件:"
    ls -1 "$DATA_DIR"/*.csv
else
    echo ""
    echo "示例数据生成失败"
    exit 1
fi