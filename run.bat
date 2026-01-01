@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ================================================
echo   Steam CDN Proxy - Quick Start (Dev Mode)
echo ================================================
echo.

:: Check administrator privileges
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [WARNING] No administrator privileges detected
    echo [INFO] If you need to modify hosts and listen on ports 80/443, please run as administrator
    echo.
)

:: Check if steam-proxy.exe exists
if not exist "steam-proxy.exe" (
    echo [ERROR] steam-proxy.exe not found
    echo [INFO] Please run start.bat first to compile the Go program
    echo.
    pause
    exit /b 1
)

:: Display file information
for %%A in (steam-proxy.exe) do (
    set size=%%~zA
    set /a sizeMB=!size! / 1048576
    echo [INFO] Found steam-proxy.exe ^(!sizeMB! MB^)
)
echo.

:: Check Python
where python >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] Python not found
    pause
    exit /b 1
)

python --version
echo.

:: Start Python program directly
echo [START] Launching program...
echo ================================================
echo.

python main.py

echo.
echo ================================================
echo   Program exited
echo ================================================
pause
