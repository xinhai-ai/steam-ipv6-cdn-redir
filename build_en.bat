@echo off
REM 使用 ANSI 编码保存此文件
REM 如果需要中文显示，请在 PowerShell 中使用 build.ps1

echo ========================================
echo Steam CDN Redir Package Tool
echo ========================================
echo.

if not exist "ca.crt" (
    echo [ERROR] ca.crt not found!
    pause
    exit /b 1
)

if not exist "ca.key" (
    echo [ERROR] ca.key not found!
    pause
    exit /b 1
)

if not exist "ca.cnf" (
    echo [ERROR] ca.cnf not found!
    pause
    exit /b 1
)

echo [1/4] Certificate files check... OK
echo.

python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [2/4] Installing PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] Install failed!
        pause
        exit /b 1
    )
) else (
    echo [2/4] PyInstaller ready
)
echo.

echo [3/4] Cleaning...
if exist "dist" rmdir /s /q "dist" 2>nul
if exist "build" rmdir /s /q "build" 2>nul
echo Done
echo.

echo [4/4] Building (please wait)...
echo.

pyinstaller steam_cdn_redir.spec

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo.
echo ========================================
echo Build Success!
echo ========================================
echo.
echo Output: dist\SteamCDNRedir.exe
echo.
echo IMPORTANT:
echo - Run as Administrator
echo - IPv6 network required
echo.

set /p open_dir="Open dist folder? (Y/N): "
if /i "%open_dir%"=="Y" explorer dist

pause
