@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0find_python.bat"
if not defined FOUND_PY goto :no_python

"%FOUND_PY%" "%~dp0screen_ocr.py" %*
if errorlevel 1 pause
exit /b %errorlevel%

:no_python
echo.
echo [错误] 未检测到已安装的 Python。
echo.
echo 原因：系统里只有微软商店的占位程序，并不是真正的 Python。
echo.
echo 请按下面任选一种方式处理：
echo.
echo   方式 A（推荐）双击本目录的 install_python.bat 自动安装
echo   方式 B 打开 https://www.python.org/downloads/ 手动安装
echo          安装时务必勾选 "Add python.exe to PATH"
echo.
echo   安装后请到：
echo   设置 - 应用 - 高级应用设置 - 应用执行别名
echo   关闭 "python.exe" 和 "python3.exe" 两个开关（避免仍提示去商店）
echo.
echo   然后双击 install.bat 安装依赖，再双击 run.bat 运行。
echo.
pause
exit /b 1
