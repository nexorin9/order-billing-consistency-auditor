# generate-data.ps1 - 生成示例数据
# 生成用于测试的医嘱和计费示例数据

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

# 设置工作目录为项目根目录
Set-Location $ProjectRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "医嘱计费一致性审计器 - 生成示例数据" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查Python环境
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "错误: 未找到Python环境" -ForegroundColor Red
    exit 1
}

# 备份现有数据（如果存在）
$DataDir = "data"
$BackupDir = "$DataDir/backup_$(Get-Date -Format 'yyyyMMdd_HHmmss')"

if (Test-Path "$DataDir/*.csv") {
    Write-Host "检测到现有数据，正在备份..." -ForegroundColor Yellow
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
    Copy-Item "$DataDir/*.csv" $BackupDir -ErrorAction SilentlyContinue
    Write-Host "备份已保存到: $BackupDir" -ForegroundColor Green
    Write-Host ""
}

# 运行数据生成脚本
Write-Host "正在生成示例数据..." -ForegroundColor Cyan
python data/generate_sample_data.py

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "========================================" -ForegroundColor Green
    Write-Host "示例数据生成完成！" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "生成的数据文件:" -ForegroundColor Yellow
    Get-ChildItem "$DataDir/*.csv" | ForEach-Object {
        Write-Host "  - $($_.Name)" -ForegroundColor White
    }
} else {
    Write-Host ""
    Write-Host "示例数据生成失败" -ForegroundColor Red
    exit 1
}