# run-demo.ps1 - 运行演示命令
# 使用示例数据演示完整的审计流程

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

# 设置工作目录为项目根目录
Set-Location $ProjectRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "医嘱计费一致性审计器 - 演示模式" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查Python环境
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "错误: 未找到Python环境" -ForegroundColor Red
    exit 1
}

# 检查数据文件是否存在
$OrdersFile = "data/orders_combined.csv"
$ChargesFile = "data/charges_combined.csv"

if (-not (Test-Path $OrdersFile)) {
    Write-Host "正在生成示例数据..." -ForegroundColor Yellow
    python data/generate_sample_data.py
    if ($LASTEXITCODE -ne 0) {
        Write-Host "生成示例数据失败" -ForegroundColor Red
        exit 1
    }
}

if (-not (Test-Path $OrdersFile) -or -not (Test-Path $ChargesFile)) {
    Write-Host "错误: 示例数据文件不存在" -ForegroundColor Red
    Write-Host "请先运行: .\scripts\generate-data.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "医嘱数据: $OrdersFile" -ForegroundColor Green
Write-Host "计费数据: $ChargesFile" -ForegroundColor Green
Write-Host ""

# 运行审计
Write-Host "开始审计..." -ForegroundColor Cyan
Write-Host ""

python -m src.main --orders $OrdersFile --charges $ChargesFile --format both

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "演示完成！" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "报告已生成在 output/ 目录下" -ForegroundColor Yellow
} else {
    Write-Host ""
    Write-Host "演示运行失败" -ForegroundColor Red
    exit 1
}