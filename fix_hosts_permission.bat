@echo off
chcp 65001 >nul
echo ================================================
echo   Hosts 文件权限修复工具
echo ================================================
echo.

:: 检查管理员权限
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo [错误] 需要管理员权限运行此脚本
    echo 请右键点击此文件，选择"以管理员身份运行"
    echo.
    pause
    exit /b 1
)

echo [1/4] 清理临时文件...
del /f /q "C:\Windows\System32\drivers\etc\hosts.tmp" 2>nul
if exist "C:\Windows\System32\drivers\etc\hosts.tmp" (
    echo [警告] 无法删除临时文件
) else (
    echo [成功] 临时文件已清理
)
echo.

echo [2/4] 移除 hosts 文件只读属性...
attrib -r "C:\Windows\System32\drivers\etc\hosts"
echo [完成]
echo.

echo [3/4] 检查文件占用情况...
openfiles /query | findstr /i "hosts" >nul
if %errorLevel% equ 0 (
    echo [警告] hosts 文件可能被占用
    echo 建议关闭以下程序后重试:
    echo - 杀毒软件
    echo - 安全防护软件
    echo - 网络监控工具
) else (
    echo [正常] 文件未被占用
)
echo.

echo [4/4] 尝试修改文件权限...
icacls "C:\Windows\System32\drivers\etc\hosts" /grant %username%:F
echo.

echo ================================================
echo   修复完成
echo ================================================
echo.
echo 现在请重新运行程序并尝试启动服务
echo.
pause
