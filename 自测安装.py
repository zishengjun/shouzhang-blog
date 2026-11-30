# -*- coding: utf-8 -*-
"""装完（或装之前）自测：一条条告诉你哪一步 OK、哪一步缺东西。

在 Linux 上我也跑不了环境，所以做成这个脚本 —— 你在 Ubuntu 里跑一句
    python3 自测安装.py
就能得到和我在本地一样的判断，不用等。

用法：
    python 自测安装.py            查环境 + 查配置 + 查数据库能不能连
    python 自测安装.py --起站     额外起一次开发服务器，真访问一次首页
"""
import importlib
import os
import platform
import subprocess
import sys

根目录 = os.path.dirname(os.path.abspath(__file__))
结果 = []


def 记(名, 好, 说明=""):
    结果.append((名, 好, 说明))
    print(("  ✓ " if 好 else "  ✗ ") + 名 + (("　" + 说明) if 说明 else ""))


def 主要():
    print("== 环境 ==")
    记("操作系统", True, "%s %s" % (platform.system(), platform.release()))
    记("Python ≥ 3.10", sys.version_info >= (3, 10), sys.version.split()[0])

    有venv = True
    try:
        import venv  # noqa: F401
    except ImportError:
        有venv = False
    记("venv 模块", 有venv, "没有的话 Ubuntu 上装 python3-venv")

    缺 = []
    for 名 in ("django", "PIL"):
        try:
            importlib.import_module(名)
        except ImportError:
            缺.append(名)
    记("项目依赖已装", not 缺, "缺：" + "、".join(缺) if 缺 else "django / Pillow 都在")

    print("\n== 配置 ==")
    有配置 = os.path.exists(os.path.join(根目录, "配置.py"))
    记("配置.py 存在", 有配置, "" if 有配置 else "先跑 python 安装.py")

    库引擎 = ""
    if 有配置:
        sys.path.insert(0, 根目录)
        try:
            import 配置
            库引擎 = 配置.数据库.get("引擎", "")
            记("SECRET_KEY 已填", bool(getattr(配置, "密钥", "")),
              "" if len(getattr(配置, "密钥", "")) > 20 else "太短，像占位值")
            记("站长账号已填", bool(配置.管理员.get("用户名")), 配置.管理员.get("用户名", ""))
        except Exception as 错:
            记("配置.py 能导入", False, str(错)[:60])

    print("\n== 数据库 ==")
    if 库引擎.endswith("sqlite3"):
        文件名 = ""
        if 有配置:
            文件名 = 配置.数据库.get("名字", "")
        记("SQLite 库文件", True, 文件名 or "（由配置决定）")
    elif 库引擎.endswith("mysql"):
        try:
            import MySQLdb
            记("MySQL 驱动", True, "mysqlclient 已装")
        except ImportError:
            记("MySQL 驱动", False,
              "Ubuntu: sudo apt install python3-dev default-libmysqlclient-dev build-essential pkg-config"
              "；Windows: 装 Microsoft C++ Build Tools，或改用 --库引擎=sqlite")
    else:
        记("数据库引擎", False, "配置里没写引擎")

    print("\n== 迁移 ==")
    try:
        码 = subprocess.run([sys.executable, "manage.py", "showmigrations", "--plan"],
                          cwd=根目录, capture_output=True, text=True).stdout
        未做 = [行 for 行 in 码.splitlines() if 行.strip().startswith("[ ]")]
        记("数据库已迁移", not 未做, ("还有 %d 个迁移没跑：python manage.py migrate" % len(未做))
          if 未做 else "全部已应用")
    except Exception as 错:
        记("迁移检查", False, str(错)[:60])

    if "--起站" in sys.argv:
        print("\n== 起站实测 ==")
        import time
        import urllib.request
        进程 = subprocess.Popen([sys.executable, "manage.py", "runserver", "127.0.0.1:8123",
                              "--noreload"], cwd=根目录,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            好 = False
            说明 = "20 秒内没起来"
            for _ in range(40):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8123/", timeout=3) as 回:
                        好 = 回.status == 200
                        说明 = "HTTP %s，%d 字节" % (回.status, len(回.read()))
                        break
                except Exception:
                    time.sleep(0.5)
            记("首页能打开", 好, 说明)
        finally:
            进程.terminate()

    成 = sum(1 for _, 好, _ in 结果 if 好)
    print("\n== 小计：%d / %d 通过 ==" % (成, len(结果)))
    return 0 if 成 == len(结果) else 2


if __name__ == "__main__":
    sys.exit(主要())
