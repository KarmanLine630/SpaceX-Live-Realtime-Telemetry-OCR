@echo off
chcp 65001 >nul
cd /d "%~dp0"
call "%~dp0find_python.bat"
if not defined FOUND_PY goto :no_python

echo 使用 Python: %FOUND_PY%
echo 正在安装依赖，请稍候...
"%FOUND_PY%" -m pip install --upgrade pip
"%FOUND_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo.
    echo 依赖安装失败，请检查网络后重试。
    pause
    exit /b 1
)
echo.
echo 安装完成。双击 run.bat 即可使用。
pause
exit /b 0

:no_python
echo.
echo [错误] 未检测到 Python，无法安装依赖。
echo 请先双击 install_python.bat 或从 python.org 安装 Python。
echo 详见 run.bat 中的说明。
echo.
pause
exit /b 1
