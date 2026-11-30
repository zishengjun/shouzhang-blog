@echo off
chcp 65001 >nul
rem ================================================================
rem  子书梦夏 · Windows 一键安装
rem  做三件事：建虚拟环境 → 装依赖 → 交给 安装.py 问配置/建库/建站长
rem ================================================================
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [x] 没找到 python。先装 Python 3.10+（安装时勾选 Add to PATH），再重来。
  pause
  exit /b 1
)

echo == 步骤 1/3：建虚拟环境 .venv
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 (
  echo [x] 建虚拟环境失败。
  pause
  exit /b 1
)

echo == 步骤 2/3：装依赖
call ".venv\Scripts\python.exe" -m pip install --upgrade pip
call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [x] 装依赖失败。看看上面的报错，常见是缺编译工具或没网。
  pause
  exit /b 1
)

echo == 步骤 3/3：配置 + 建库 + 建站长
call ".venv\Scripts\python.exe" 安装.py
if errorlevel 1 (
  echo [x] 安装没走完，按上面的提示处理。
  pause
  exit /b 1
)

echo.
echo 装好了。启动：.venv\Scripts\python.exe app.py
pause
