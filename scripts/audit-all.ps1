# audit-all.ps1 - 批量审计脚本
# 对data目录下所有医嘱和计费文件进行审计

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot

# 设置工作目录为项目根目录
Set-Location $ProjectRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "医嘱计费一致性审计器 - 批量审计模式" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查Python环境
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "错误: 未找到Python环境" -ForegroundColor Red
    exit 1
}

# 创建输出目录
$OutputDir = "output"
if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
}

# 获取所有医嘱文件
$OrderFiles = Get-ChildItem "data/orders*.csv" -ErrorAction SilentlyContinue
$ChargeFiles = Get-ChildItem "data/charges*.csv" -ErrorAction SilentlyContinue

if ($OrderFiles.Count -eq 0 -or $ChargeFiles.Count -eq 0) {
    Write-Host "错误: 未找到数据文件" -ForegroundColor Red
    Write-Host "请先运行: .\scripts\generate-data.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "找到 $($OrderFiles.Count) 个医嘱文件和 $($ChargeFiles.Count) 个计费文件" -ForegroundColor Green
Write-Host ""

# 批量审计函数
function Invoke-BatchAudit {
    param (
        [string]$OrdersFile,
        [string]$ChargesFile,
        [string]$OutputName
    )

    Write-Host "----------------------------------------" -ForegroundColor Yellow
    Write-Host "审计: $OutputName" -ForegroundColor Cyan
    Write-Host "医嘱: $OrdersFile" -ForegroundColor Gray
    Write-Host "计费: $ChargesFile" -ForegroundColor Gray
    Write-Host "----------------------------------------" -ForegroundColor Yellow

    $OutputPath = "$OutputDir/audit_$OutputName"

    python -m src.main --orders $OrdersFile --charges $ChargesFile --output $OutputPath --format both

    if ($LASTEXITCODE -eq 0) {
        Write-Host "完成: $OutputPath" -ForegroundColor Green
    } else {
        Write-Host "失败: $OutputName" -ForegroundColor Red
    }
    Write-Host ""
}

# 审计合并文件（主测试）
if (Test-Path "data/orders_combined.csv" -and Test-Path "data/charges_combined.csv") {
    Invoke-BatchAudit -OrdersFile "data/orders_combined.csv" -ChargesFile "data/charges_combined.csv" -OutputName "combined"
}

# 审计各类异常文件
$TestCases = @(
    @{ Orders = "data/orders_no_charge.csv"; Charges = "data/charges_combined.csv"; Name = "no_charge" },
    @{ Orders = "data/orders_combined.csv"; Charges = "data/charges_no_order.csv"; Name = "no_order" },
    @{ Orders = "data/orders_quantity_mismatch.csv"; Charges = "data/charges_combined.csv"; Name = "quantity_mismatch" },
    @{ Orders = "data/orders_code_mismatch.csv"; Charges = "data/charges_combined.csv"; Name = "code_mismatch" }
)

foreach ($TestCase in $TestCases) {
    if (Test-Path $TestCase.Orders -and Test-Path $TestCase.Charges) {
        Invoke-BatchAudit -OrdersFile $TestCase.Orders -ChargesFile $TestCase.Charges -OutputName $TestCase.Name
    }
}

# 审计正常文件
if (Test-Path "data/orders_normal.csv" -and Test-Path "data/charges_normal.csv") {
    Invoke-BatchAudit -OrdersFile "data/orders_normal.csv" -ChargesFile "data/charges_normal.csv" -OutputName "normal"
}

Write-Host "========================================" -ForegroundColor Green
Write-Host "批量审计完成！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "所有报告已保存到: $OutputDir/" -ForegroundColor Yellow
Get-ChildItem "$OutputDir/*.json" | ForEach-Object {
    Write-Host "  - $($_.Name)" -ForegroundColor White
}