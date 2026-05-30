@echo off
setlocal EnableDelayedExpansion
rem 查找可用的 Python，结果写入环境变量 FOUND_PY
set "FOUND_PY="

rem 1) py 启动器（官方安装包通常会带上）
where py >nul 2>&1
if not errorlevel 1 (
    for /f "delims=" %%v in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
        set "FOUND_PY=%%v"
        goto :done
    )
)

rem 2) 用户目录下的官方 Python
for %%d in (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
) do (
    if exist %%d set "FOUND_PY=%%~d" & goto :done
)

rem 3) PATH 中的 python（排除 Windows 商店占位符）
where python >nul 2>&1
if not errorlevel 1 (
    for /f "delims=" %%p in ('where python 2^>nul') do (
        echo %%p | findstr /i "WindowsApps" >nul
        if errorlevel 1 (
            set "FOUND_PY=%%p"
            goto :done
        )
    )
)

:done
if defined FOUND_PY (
    endlocal & set "FOUND_PY=%FOUND_PY%"
) else (
    endlocal & set "FOUND_PY="
)
