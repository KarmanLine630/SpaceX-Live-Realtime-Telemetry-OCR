@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo   自动安装 Python 3.12（需要 winget）
echo ========================================
echo.
where winget >nul 2>&1
if errorlevel 1 (
    echo 未找到 winget，请改用手动安装：
    echo   https://www.python.org/downloads/
    echo 安装时务必勾选 "Add python.exe to PATH"
    goto :manual
)

echo 正在通过 winget 安装 Python 3.12，请在弹出的窗口中确认...
echo.
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if errorlevel 1 (
    echo.
    echo winget 安装未成功，请改用手动安装。
    goto :manual
)

echo.
echo 安装完成。请【关闭并重新打开】命令行或资源管理器窗口后再运行 install.bat
pause
exit /b 0

:manual
echo.
echo 手动安装步骤：
echo   1. 打开 https://www.python.org/downloads/
echo   2. 下载并运行安装程序
echo   3. 第一屏底部勾选 "Add python.exe to PATH"
echo   4. 点击 "Install Now"
echo   5. 设置 - 应用 - 高级应用设置 - 应用执行别名
echo      关闭 "python.exe" 和 "python3.exe" 两个开关
echo   6. 重新打开本文件夹，双击 install.bat
echo.
pause
exit /b 1
