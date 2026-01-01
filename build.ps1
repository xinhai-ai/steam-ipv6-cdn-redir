# Steam CDN Redir 打包脚本 (PowerShell)
# 编码: UTF-8

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Steam CDN Redir 打包脚本" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查证书文件
$certFiles = @("ca.crt", "ca.key", "ca.cnf")
$missingFiles = @()

foreach ($file in $certFiles) {
    if (-not (Test-Path $file)) {
        $missingFiles += $file
    }
}

if ($missingFiles.Count -gt 0) {
    Write-Host "[错误] 找不到以下证书文件：" -ForegroundColor Red
    foreach ($file in $missingFiles) {
        Write-Host "  - $file" -ForegroundColor Red
    }
    Write-Host "请确保证书文件在当前目录。" -ForegroundColor Red
    Read-Host "按回车键退出"
    exit 1
}

Write-Host "[1/4] 检查证书文件... " -NoNewline
Write-Host "完成" -ForegroundColor Green
Write-Host ""

# 检查 PyInstaller
Write-Host "[2/4] 检查 PyInstaller... " -NoNewline
try {
    python -c "import PyInstaller" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "未安装"
    }
    Write-Host "已安装" -ForegroundColor Green
} catch {
    Write-Host "未安装" -ForegroundColor Yellow
    Write-Host "正在安装 PyInstaller..." -ForegroundColor Yellow
    pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[错误] 安装 PyInstaller 失败！" -ForegroundColor Red
        Read-Host "按回车键退出"
        exit 1
    }
    Write-Host "安装完成" -ForegroundColor Green
}
Write-Host ""

# 清理旧文件
Write-Host "[3/4] 清理旧文件... " -NoNewline
if (Test-Path "dist") {
    Remove-Item "dist" -Recurse -Force
}
if (Test-Path "build") {
    Remove-Item "build" -Recurse -Force
}
Write-Host "完成" -ForegroundColor Green
Write-Host ""

# 开始打包
Write-Host "[4/4] 开始打包..." -ForegroundColor Cyan
Write-Host "这可能需要几分钟时间，请耐心等待..." -ForegroundColor Yellow
Write-Host ""

pyinstaller steam_cdn_redir.spec

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "[错误] 打包失败！" -ForegroundColor Red
    Write-Host "请查看上方错误信息。" -ForegroundColor Red
    Read-Host "按回车键退出"
    exit 1
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "打包完成！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "可执行文件位置: " -NoNewline
Write-Host "dist\SteamCDNRedir.exe" -ForegroundColor Cyan
Write-Host ""
Write-Host "运行说明：" -ForegroundColor Yellow
Write-Host "1. 以管理员身份运行 SteamCDNRedir.exe"
Write-Host "2. 配置文件会自动在 exe 同目录生成"
Write-Host "3. 需要允许防火墙规则"
Write-Host ""

# 询问是否打开输出目录
$openDir = Read-Host "是否打开输出目录？(Y/N)"
if ($openDir -eq "Y" -or $openDir -eq "y") {
    explorer "dist"
}

Write-Host ""
Write-Host "按回车键退出..."
Read-Host
