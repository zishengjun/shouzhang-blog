# -*- coding: utf-8 -*-
"""一键本地备份 —— 把这个仓库当前状态打成一份 zip。

为什么要有这个：
    这个仓库没有配置远端（没有 GitHub / Gitee），所有提交只在这台机器上。
    万一硬盘坏了、或者 .git 被误删，这一轮几十个提交就全没了。
    所以给一个「按一下就把当前版本存成压缩包」的东西。

为什么用 git archive 而不是直接压整个目录：
    · git archive 导的是**某个提交的精确内容**，工作区里没提交的临时文件
      （_临时_*.py、截图、实验脚本）一个都不会带进去
    · 目录里那些 .pyc / __pycache__ / 上传的原图也不会进包
    · 包出来是干净的「这一版源码长什么样」，可以直接解压当代码用
    要连 .git 一起备份（能回滚历史）就用 --全量，那种模式会连
    .git 目录也压进去 —— 文件多但保留完整历史。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 打包备份.py              导出 HEAD 的源码快照（推荐，小）
    python 打包备份.py --全量        连 .git 一起备（能回滚，但大很多）
    python 打包备份.py --说明 "修了4K"   在包名里带上这次改了什么

产出都放在 备份/ 下，那个目录在 .gitignore 里，不会污染仓库。
"""
import os
import subprocess
import sys
import zipfile
from datetime import datetime

根目录 = os.path.dirname(os.path.abspath(__file__))
GIT = r"F:\git\cmd\git.exe"
备份目录 = os.path.join(根目录, "备份")

# 全量模式要跳过的东西：备份自己、缓存、上传的原图（太大了，能重新生成）
全量跳过 = {"备份", "__pycache__", "上传", "收集的静态", ".venv", ".idea", ".vscode"}
全量跳过后缀 = {".pyc", ".pyo", ".log"}


def 跑(参数, **kw):
    return subprocess.run(
        [GIT] + 参数, cwd=根目录, capture_output=True, text=True,
        encoding="utf-8", errors="replace", **kw)


def 取版本():
    """当前 HEAD 的短 hash 和标题，用来做包名和确认导对了。"""
    回 = 跑(["log", "-1", "--pretty=%h|%s"])
    if 回.returncode != 0:
        return "", ""
    行 = (回.stdout or "").strip()
    if "|" not in 行:
        return 行, ""
    号, 标 = 行.split("|", 1)
    return 号, 标


def 干净吗():
    """工作区有没有没提交的改动。有的话提醒一句 —— 
    因为 git archive 导的是**提交里的内容**，没提交的改动不会进包。"""
    回 = 跑(["status", "--porcelain"])
    行们 = [x for x in (回.stdout or "").splitlines() if x.strip()]
    return not 行们, 行们


def 打包源码(说明):
    号, 标 = 取版本()
    if not 号:
        print("✗ 这不是一个 git 仓库，或者还没提交过任何东西")
        return None

    干净, 行们 = 干净吗()
    if not 干净:
        print("⚠ 工作区还有 %d 处没提交的改动，它们**不会**进这个包：" % len(行们))
        for 行 in 行们[:8]:
            print("    ", 行)
        print("  想把这些也备进去，先 git add + commit，再跑一次。")
        print()

    尾 = ("-" + 说明) if 说明 else ""
    名 = "代码快照-%s-%s%s.zip" % (datetime.now().strftime("%Y%m%d-%H%M%S"), 号, 尾)
    目标 = os.path.join(备份目录, 名)

    # -o 目标路径；HEAD 表示当前提交
    回 = 跑(["archive", "--format=zip", "-o", 目标, "HEAD"])
    if 回.returncode != 0:
        print("✗ 导出失败：", (回.stderr or "").strip()[:300])
        return None

    大小 = os.path.getsize(目标)
    条数 = 0
    try:
        with zipfile.ZipFile(目标) as 包:
            条数 = len(包.namelist())
    except Exception:
        pass

    print("✓ 源码快照 -> %s" % 名)
    print("   版本 %s（%s）" % (号, 标[:50]))
    print("   %d 个文件，%.1f MB" % (条数, 大小 / 1024 / 1024))
    print("   解压出来就是这一版的完整源码，不含临时文件和缓存")
    return 目标


def 打包全量(说明):
    """连 .git 一起备 —— 解开之后能 git log 回滚，这是最大的区别。"""
    号, 标 = 取版本()
    尾 = ("-" + 说明) if 说明 else ""
    名 = "完整备份-%s%s.zip" % (datetime.now().strftime("%Y%m%d-%H%M%S"), 尾)
    目标 = os.path.join(备份目录, 名)

    print("正在打包（含 .git，会慢一点）……")
    计入 = 0
    with zipfile.ZipFile(目标, "w", zipfile.ZIP_DEFLATED) as 包:
        for 当前, 子目录们, 文件们 in os.walk(根目录):
            相对 = os.path.relpath(当前, 根目录)
            段们 = [] if 相对 == "." else 相对.split(os.sep)

            子目录们[:] = [d for d in 子目录们 if d not in 全量跳过]
            if any(段 in 全量跳过 for 段 in 段们):
                continue

            for 名 in 文件们:
                if os.path.splitext(名)[1].lower() in 全量跳过后缀:
                    continue
                全 = os.path.join(当前, 名)
                try:
                    包.write(全, os.path.relpath(全, 根目录))
                    计入 += 1
                except (OSError, PermissionError):
                    # 有的文件被占用（比如正在写的日志），跳过就行
                    continue

    大小 = os.path.getsize(目标)
    print("✓ 完整备份 -> %s" % 名)
    print("   版本 %s（%s）" % (号, 标[:50]))
    print("   %d 个文件，%.1f MB" % (计入, 大小 / 1024 / 1024))
    print("   解开以后 .git 还在，可以 git log / git checkout 回滚")
    return 目标


def 清旧(留下=15):
    """两类备份各留最近 N 份，免得磁盘被慢慢吃掉。"""
    for 前缀 in ("代码快照-", "完整备份-"):
        们 = sorted(
            (n for n in os.listdir(备份目录) if n.startswith(前缀) and n.endswith(".zip")),
        )
        for 名 in 们[:-留下]:
            try:
                os.remove(os.path.join(备份目录, 名))
                print("  清掉旧的", 名)
            except OSError:
                pass


def 主():
    os.makedirs(备份目录, exist_ok=True)

    说啥 = ""
    参数 = sys.argv[1:]
    if "--说明" in 参数:
        第 = 参数.index("--说明")
        if 第 + 1 < len(参数):
            说啥 = 参数[第 + 1].replace(" ", "_")

    print("=" * 60)
    if "--全量" in 参数:
        目标 = 打包全量(说啥)
    else:
        目标 = 打包源码(说啥)
    if 目标:
        清旧()
    print("=" * 60)
    print("备份目录：%s" % 备份目录)
    return 0 if 目标 else 1


if __name__ == "__main__":
    sys.exit(主())
