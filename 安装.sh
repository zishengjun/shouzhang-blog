#!/usr/bin/env bash
# ================================================================
#  子书梦夏 · Ubuntu / 任何 Linux 一键安装
#  做三件事：建虚拟环境 → 装依赖 → 交给 安装.py 问配置/建库/建站长
#  用法：bash 安装.sh
# ================================================================
set -u
cd "$(dirname "$0")"

PY=${PY:-python3}
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "[x] 没找到 python3。先装：sudo apt install -y python3 python3-venv python3-pip"
  exit 1
fi

echo "== 步骤 1/3：建虚拟环境 .venv"
if [ ! -x ".venv/bin/python" ]; then
  "$PY" -m venv .venv || { echo "[x] 建虚拟环境失败。Ubuntu 上先装 python3-venv"; exit 1; }
fi

echo "== 步骤 2/3：装依赖"
./.venv/bin/python -m pip install --upgrade pip
if ! ./.venv/bin/python -m pip install -r requirements.txt; then
  echo "[x] 装依赖失败。MySQL 驱动 mysqlclient 需要先装："
  echo "    sudo apt install -y python3-dev default-libmysqlclient-dev build-essential pkg-config"
  exit 1
fi

echo "== 步骤 3/3：配置 + 建库 + 建站长"
./.venv/bin/python 安装.py || { echo "[x] 安装没走完，按上面的提示处理。"; exit 1; }

echo
echo "装好了。启动：.venv/bin/python app.py"
