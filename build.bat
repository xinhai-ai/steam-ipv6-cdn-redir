@echo off
chcp 65001 >nul 2>&1

echo ========================================
echo Steam CDN Redir Build Script
echo ========================================
echo.

if not exist "ca.crt" (
    echo [ERROR] ca.crt not found!
    echo Please ensure certificate files are in current directory.
    pause
    exit /b 1
)

if not exist "ca.key" (
    echo [ERROR] ca.key not found!
    echo Please ensure certificate files are in current directory.
    pause
    exit /b 1
)

if not exist "ca.cnf" (
    echo [ERROR] ca.cnf not found!
    echo Please ensure certificate files are in current directory.
    pause
    exit /b 1
)

echo [1/4] Checking certificate files... OK
echo.

python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [2/4] Installing PyInstaller...
    pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] Failed to install PyInstaller!
        pause
        exit /b 1
    )
) else (
    echo [2/4] PyInstaller is installed
)
echo.

echo [3/4] Cleaning old files...
if exist "dist" rmdir /s /q "dist" 2>nul
if exist "build" rmdir /s /q "build" 2>nul
echo Done
echo.

echo [4/4] Building executable...
echo This may take a few minutes, please wait...
echo.

pyinstaller steam_cdn_redir.spec

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed!
    echo Please check error messages above.
    pause
    exit /b 1
)

echo.
echo ========================================
echo Build Completed!
echo ========================================
echo.
echo Executable location: dist\SteamCDNRedir.exe
echo.
echo Usage:
echo 1. Run SteamCDNRedir.exe as Administrator
echo 2. Config file will be auto-generated in exe directory
echo 3. Allow firewall rules when prompted
echo.

set /p open_dir="Open output directory? (Y/N): "
if /i "%open_dir%"=="Y" (
    explorer dist
)

pause
