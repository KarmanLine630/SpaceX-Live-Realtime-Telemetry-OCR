@echo off
chcp 65001 >/dev/null
cd /d "%~dp0"
call "%~dp0find_python.bat"
if not defined FOUND_PY goto :no_python

"%FOUND_PY%" "%~dp0screen_ocr_gui.py" %*
if errorlevel 1 pause
exit /b %errorlevel%

:no_python
echo.
echo Python not found. Please install Python first.
pause
exit /b 1
