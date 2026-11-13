# -*- coding: utf-8 -*-
"""一键备份：数据库导出 + 项目文件快照。

为什么要有这个：
    这套博客没有版本控制，数据库也没备份。改错一行代码或误删一张表，
    就真的没了。这个脚本只做一件事 —— 在 `备份/` 里留下可回滚的东西。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 备份.py            导出数据库 + 打包项目文件
    python 备份.py 数据库      只导出数据库
    python 备份.py 文件        只打包项目文件

注意：
    `备份/` 不对外提供访问（只有 /静态/ 和 /上传/ 会被发出去），
    但仍不要把它提交进版本库，见 .gitignore。
"""
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime

根目录 = os.path.dirname(os.path.abspath(__file__))
备份目录 = os.path.join(根目录, "备份")

# mysqldump 不在 PATH 里，它是随 F:\\zisheng\\数据库 一起装的
导出程序 = r"F:\zisheng\数据库\bin\mysqldump.exe"

# 打包项目文件时跳过的东西：备份本身、缓存、上传的原图、虚拟环境
跳过目录 = {"备份", "__pycache__", ".git", "上传", "收集的静态", ".venv"}
跳过后缀 = {".pyc", ".pyo", ".log"}


def 取时间戳():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def 建目录():
    os.makedirs(备份目录, exist_ok=True)


# ================================================================ 数据库
def 备份数据库():
    """用 mysqldump 导出一个 .sql。失败就返回 None，不假装成功。"""
    import 配置 as 本机配置

    库 = 本机配置.数据库
    目标 = os.path.join(备份目录, "数据库-%s.sql" % 取时间戳())

    if not os.path.exists(导出程序):
        print("找不到 mysqldump：%s" % 导出程序)
        print("  这台机器的 MariaDB 装在 F:\\zisheng\\数据库，路径变了就改脚本里的「导出程序」")
        return None

    参数 = [
        导出程序,
        "-h",
        库["主机"],
        "-P",
        str(库["端口"]),
        "-u",
        库["用户"],
        "-p" + 库["密码"],
        "--single-transaction",  # 不锁表，线上跑也不会卡住写文章
        "--default-character-set=utf8mb4",
        "--databases",
        库["名字"],
    ]

    结果 = subprocess.run(参数, capture_output=True)
    if 结果.returncode != 0 or not 结果.stdout:
        错误 = 结果.stderr.decode("utf-8", "replace").strip()
        print("数据库备份失败：%s" % (错误[:300] or "没有输出"))
        return None

    with open(目标, "wb") as 文件:
        文件.write(结果.stdout)

    大小 = os.path.getsize(目标)
    print("数据库 -> %s（%d KB）" % (os.path.basename(目标), 大小 // 1024))
    return 目标


# ================================================================ 项目文件
def 备份文件():
    """把源码打成一个 zip。跳过备份目录、缓存和上传的图片。"""
    目标 = os.path.join(备份目录, "项目-%s.zip" % 取时间戳())
    计入 = 0

    with zipfile.ZipFile(目标, "w", zipfile.ZIP_DEFLATED) as 包:
        for 当前, 子目录们, 文件们 in os.walk(根目录):
            相对 = os.path.relpath(当前, 根目录)
            段们 = [] if 相对 == "." else 相对.split(os.sep)

            # 顶层就剪掉，别白走一遍
            子目录们[:] = [名 for 名 in 子目录们 if 名 not in 跳过目录]
            if any(段 in 跳过目录 for 段 in 段们):
                continue

            for 名 in 文件们:
                if os.path.splitext(名)[1].lower() in 跳过后缀:
                    continue
                全路径 = os.path.join(当前, 名)
                包.write(全路径, os.path.relpath(全路径, 根目录))
                计入 += 1

    大小 = os.path.getsize(目标)
    print("项目 -> %s（%d 个文件，%d KB）" % (os.path.basename(目标), 计入, 大小 // 1024))
    return 目标


# ================================================================ 清理旧备份
def 清理(留下=20):
    """只留最近 N 份，免得磁盘被慢慢吃掉。"""
    成对 = [("数据库-", ".sql"), ("项目-", ".zip")]
    for 前缀, 后缀 in 成对:
        们 = sorted(
            名
            for 名 in os.listdir(备份目录)
            if 名.startswith(前缀) and 名.endswith(后缀)
        )
        for 名 in 们[:-留下]:
            os.remove(os.path.join(备份目录, 名))
            print("  清掉旧的 %s" % 名)


def 主函数():
    做啥 = sys.argv[1] if len(sys.argv) > 1 else "全部"
    建目录()

    print("=" * 60)
    if 做啥 in ("全部", "数据库"):
        备份数据库()
    if 做啥 in ("全部", "文件"):
        备份文件()
    清理()
    print("=" * 60)
    print("备份目录：%s" % 备份目录)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, 根目录)
    sys.exit(主函数())
