@echo off
chcp 65001 >nul
echo ========================================
echo  Steam CDN Redirector - Build Package
echo ========================================
echo.

REM Check Go installation
where go >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Go is not installed or not in PATH
    echo Please install Go from: https://go.dev/dl/
    pause
    exit /b 1
)

REM Check Python installation
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Check and install dependencies
echo [0/4] Checking Python dependencies...
python -c "import cryptography" >nul 2>nul
if %errorlevel% neq 0 (
    echo [WARNING] cryptography not found, installing...
    python -m pip install cryptography>=42.0.0
)

python -c "import PyInstaller" >nul 2>nul
if %errorlevel% neq 0 (
    echo [WARNING] PyInstaller not found, installing...
    python -m pip install pyinstaller>=6.0.0
)
echo [OK] Dependencies ready

REM Step 1: Compile Go program
echo [1/4] Compiling Go proxy server...
cd steam-proxy
go build -ldflags="-s -w" -o steam-proxy.exe ./cmd/steam-proxy
if %errorlevel% neq 0 (
    echo [ERROR] Failed to compile Go program
    cd ..
    pause
    exit /b 1
)
echo [OK] Go program compiled successfully
cd ..

REM Copy Go executable to root directory
echo [2/4] Copying Go executable...
copy /Y steam-proxy\steam-proxy.exe steam-proxy.exe >nul
if %errorlevel% neq 0 (
    echo [ERROR] Failed to copy steam-proxy.exe
    pause
    exit /b 1
)
echo [OK] Go executable copied

REM Step 2: Clean previous build
echo [3/4] Cleaning previous build...
if exist dist\SteamCDNRedir.exe del /F /Q dist\SteamCDNRedir.exe
if exist build rmdir /S /Q build
echo [OK] Cleaned

REM Step 3: Package with PyInstaller
echo [4/4] Packaging with PyInstaller...
python -m PyInstaller steam_cdn_redir.spec --noconfirm
if %errorlevel% neq 0 (
    echo [ERROR] Failed to package with PyInstaller
    pause
    exit /b 1
)

REM Check if executable was created
if not exist dist\SteamCDNRedir.exe (
    echo [ERROR] SteamCDNRedir.exe not found in dist folder
    pause
    exit /b 1
)

REM Display file size
echo.
echo ========================================
echo  Build Complete!
echo ========================================
for %%A in (dist\SteamCDNRedir.exe) do (
    echo Executable: dist\SteamCDNRedir.exe
    echo Size: %%~zA bytes
)
echo.
echo You can now run: dist\SteamCDNRedir.exe
echo Note: Administrator privileges required
echo ========================================
echo.
pause
