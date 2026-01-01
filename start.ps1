# Steam CDN 代理 - 自动编译并启动脚本 (PowerShell)
# 使用方法: 右键 -> 以管理员身份运行

# 设置控制台编码为 UTF-8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

# 设置错误处理
$ErrorActionPreference = "Stop"

# 颜色输出函数
function Write-ColorOutput {
    param(
        [string]$Message,
        [string]$Color = "White",
        [string]$Prefix = ""
    )

    $prefixColor = switch ($Prefix) {
        "[成功]" { "Green" }
        "[错误]" { "Red" }
        "[警告]" { "Yellow" }
        "[信息]" { "Cyan" }
        default { "White" }
    }

    if ($Prefix) {
        Write-Host $Prefix -ForegroundColor $prefixColor -NoNewline
        Write-Host " $Message" -ForegroundColor $Color
    } else {
        Write-Host $Message -ForegroundColor $Color
    }
}

# 显示标题
Write-Host ""
Write-Host "================================================" -ForegroundColor Cyan
Write-Host "   Steam CDN 代理 - 自动编译并启动" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""

# 检查管理员权限
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-ColorOutput "[警告]" "未以管理员身份运行" -Color Yellow
    Write-ColorOutput "[提示]" "程序需要管理员权限来修改 hosts 文件和监听 80/443 端口" -Color Yellow
    Write-Host ""

    $response = Read-Host "是否以管理员身份重新启动? (Y/N)"
    if ($response -eq 'Y' -or $response -eq 'y') {
        Start-Process powershell -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`"" -Verb RunAs
        exit
    }
    Write-ColorOutput "[继续]" "继续以普通权限运行..." -Color Yellow
    Write-Host ""
}

try {
    # ==================== 步骤 1: 编译 Go 程序 ====================
    Write-ColorOutput "[步骤 1/4]" "正在编译 Go 代理程序..." -Color Cyan
    Write-Host ""

    # 检查 Go 是否安装
    $goVersion = $null
    try {
        $goVersion = & go version 2>&1
    } catch {}

    if (-not $goVersion) {
        Write-ColorOutput "[错误]" "未找到 Go 编译器" -Color Red
        Write-ColorOutput "[提示]" "请先安装 Go: https://go.dev/dl/" -Color Yellow
        Write-Host ""
        pause
        exit 1
    }

    Write-ColorOutput "[信息]" $goVersion -Color White
    Write-Host ""

    # 检查 steam-proxy 目录
    if (-not (Test-Path "steam-proxy")) {
        Write-ColorOutput "[错误]" "未找到 steam-proxy 目录" -Color Red
        pause
        exit 1
    }

    # 进入 steam-proxy 目录并编译
    Push-Location steam-proxy

    Write-ColorOutput "[信息]" "开始编译..." -Color White
    $buildOutput = & go build -o steam-proxy.exe ./cmd/steam-proxy 2>&1

    if ($LASTEXITCODE -ne 0) {
        Pop-Location
        Write-Host ""
        Write-ColorOutput "[错误]" "Go 程序编译失败" -Color Red
        Write-Host $buildOutput
        Write-ColorOutput "[提示]" "请检查 Go 代码是否有错误" -Color Yellow
        pause
        exit 1
    }

    Pop-Location
    Write-ColorOutput "[成功]" "Go 程序编译完成" -Color Green
    Write-Host ""

    # ==================== 步骤 2: 复制可执行文件 ====================
    Write-ColorOutput "[步骤 2/4]" "复制可执行文件到项目根目录..." -Color Cyan

    Copy-Item -Path "steam-proxy\steam-proxy.exe" -Destination "steam-proxy.exe" -Force

    $fileInfo = Get-Item "steam-proxy.exe"
    $sizeMB = [math]::Round($fileInfo.Length / 1MB, 2)

    Write-ColorOutput "[成功]" "steam-proxy.exe 已复制 ($sizeMB MB)" -Color Green
    Write-Host ""

    # ==================== 步骤 3: 检查 Python 环境 ====================
    Write-ColorOutput "[步骤 3/4]" "检查 Python 环境..." -Color Cyan
    Write-Host ""

    # 检查 Python 是否安装
    $pythonVersion = $null
    try {
        $pythonVersion = & python --version 2>&1
    } catch {}

    if (-not $pythonVersion) {
        Write-ColorOutput "[错误]" "未找到 Python" -Color Red
        Write-ColorOutput "[提示]" "请先安装 Python 3.8+" -Color Yellow
        pause
        exit 1
    }

    Write-ColorOutput "[信息]" $pythonVersion -Color White
    Write-Host ""

    # 检查依赖
    Write-ColorOutput "[检查]" "验证 Python 依赖..." -Color White

    $checkPySide6 = & python -c "import PySide6" 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-ColorOutput "[警告]" "未安装 PySide6，尝试安装依赖..." -Color Yellow

        if (Test-Path "requirements.txt") {
            & pip install -r requirements.txt

            if ($LASTEXITCODE -ne 0) {
                Write-ColorOutput "[错误]" "依赖安装失败" -Color Red
                pause
                exit 1
            }
        } else {
            Write-ColorOutput "[警告]" "未找到 requirements.txt" -Color Yellow
        }
    }

    Write-ColorOutput "[成功]" "Python 依赖已就绪" -Color Green
    Write-Host ""

    # ==================== 步骤 4: 启动 Python 程序 ====================
    Write-ColorOutput "[步骤 4/4]" "启动 Python 程序..." -Color Cyan
    Write-Host "================================================" -ForegroundColor Cyan
    Write-Host ""

    # 启动 Python 程序
    & python main.py

    # 程序退出后
    Write-Host ""
    Write-Host "================================================" -ForegroundColor Cyan
    Write-Host "   程序已退出" -ForegroundColor Cyan
    Write-Host "================================================" -ForegroundColor Cyan

} catch {
    Write-Host ""
    Write-ColorOutput "[错误]" "发生异常: $($_.Exception.Message)" -Color Red
    Write-Host ""
    Write-Host $_.Exception.StackTrace -ForegroundColor Red
} finally {
    Write-Host ""
    pause
}
