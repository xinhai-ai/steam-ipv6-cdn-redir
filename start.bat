@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ================================================
echo   Steam CDN Proxy - Auto Build and Start
echo ================================================
echo.

:: Check administrator privileges
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [WARNING] No administrator privileges detected
    echo [INFO] The program needs administrator privileges to modify hosts file and listen on ports 80/443
    echo.
    pause
)

:: 1. Compile Go program
echo [Step 1/4] Compiling Go proxy program...
echo.

:: Check if Go is installed
where go >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] Go compiler not found
    echo [INFO] Please install Go first: https://go.dev/dl/
    echo.
    pause
    exit /b 1
)

:: Display Go version
go version
echo.

:: Enter steam-proxy directory and compile
cd steam-proxy
if %errorLevel% neq 0 (
    echo [ERROR] steam-proxy directory not found
    pause
    exit /b 1
)

:: Compile Go program
go build -tags=debug -o steam-proxy.exe ./cmd/steam-proxy
if %errorLevel% neq 0 (
    echo.
    echo [ERROR] Go program compilation failed
    echo [INFO] Please check if there are any errors in the Go code
    cd ..
    pause
    exit /b 1
)

echo [SUCCESS] Go program compiled successfully
echo.

:: 2. Copy executable to project root
echo [Step 2/4] Copying executable to project root...
cd ..
copy /Y steam-proxy\steam-proxy.exe steam-proxy.exe >nul
if %errorLevel% neq 0 (
    echo [ERROR] Failed to copy executable
    pause
    exit /b 1
)

:: Display file size
for %%A in (steam-proxy.exe) do (
    set size=%%~zA
    set /a sizeMB=!size! / 1048576
    echo [SUCCESS] steam-proxy.exe copied ^(!sizeMB! MB^)
)
echo.

:: 3. Check Python environment
echo [Step 3/4] Checking Python environment...
echo.

where python >nul 2>&1
if %errorLevel% neq 0 (
    echo [ERROR] Python not found
    echo [INFO] Please install Python 3.8+
    pause
    exit /b 1
)

:: Display Python version
python --version
echo.

:: Check if dependencies are installed
echo [CHECK] Verifying Python dependencies...
python -c "import PySide6" 2>nul
if %errorLevel% neq 0 (
    echo [WARNING] PySide6 not installed, attempting to install dependencies...
    pip install -r requirements.txt
    if %errorLevel% neq 0 (
        echo [ERROR] Dependency installation failed
        pause
        exit /b 1
    )
)
echo [SUCCESS] Python dependencies ready
echo.

:: 4. Start Python program
echo [Step 4/4] Starting Python program...
echo ================================================
echo.

python main.py

:: Cleanup after program exits
echo.
echo ================================================
echo   Program exited
echo ================================================
pause
