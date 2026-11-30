# -*- coding: utf-8 -*-
"""一键安装：问几个问题，把 配置.py 写出来、建库、跑迁移、建站长账号。

用法（在项目根目录）：
    python 安装.py                      交互式，一条一条问你
    python 安装.py --检查               只看会做什么，什么都不改（干跑）
    python 安装.py --站长=admin --密码=xxx --邮箱=a@b.c \
                   --站点名=我的站 --域名=example.com \
                   --库引擎=mysql --库名=blog --库用户=blog --库密码=xxx \
                   --库主机=127.0.0.1 --库端口=3306 [--覆盖] [--示例数据]

它只做四件事，每件都能单独跳过：
    ① 生成 配置.py（含随机 SECRET_KEY）
    ② 建数据库（MySQL 才需要；SQLite 自动建文件）
    ③ 迁移建表（migrate）
    ④ 建站长账号（等同一个超级用户）

注意：装完是**空库**，没有任何示例文章、没有别人的数据。
"""
import argparse
import os
import secrets
import subprocess
import sys

根目录 = os.path.dirname(os.path.abspath(__file__))
配置路径 = os.path.join(根目录, "配置.py")

模板 = '''# -*- coding: utf-8 -*-
"""这个文件由 安装.py 生成。里面有密码和密钥，已在 .gitignore 里，永远不会进版本库。"""

# ---------------------------------------------------------------- 站点信息
站点名 = {站点名!r}
站点副标题 = {副标题!r}
站点域名 = {域名!r}
# 除了 站点域名，还有哪些入口能访问（服务器 IP、局域网地址、备用域名）。
# 没写在这里的 Host 会被 400 挡掉 —— 换机器/换域名后记得回来补一行。
另外允许的主机 = {另外允许的主机!r}
一句话 = {一句话!r}
备案号 = ''
头像下字 = '记录我的成长'
头像 = ''
关于副题 = ''
关于正文 = ''

# ---------------------------------------------------------------- 密钥
密钥 = {密钥!r}

# ---------------------------------------------------------------- 数据库
数据库 = {数据库!r}

# 后台登录用的管理员（装的时候建的那个账号）
管理员 = {管理员!r}

写作令牌 = ''

import os

根目录 = os.path.dirname(os.path.abspath(__file__))
'''


def 问(提示, 默认=""):
    try:
        值 = input("%s%s: " % (提示, ("（默认 %s）" % 默认) if 默认 else "")).strip()
    except EOFError:
        值 = ""
    return 值 or 默认


def 建配置(参数, 干跑):
    数据库 = {
        "引擎": ("django.db.backends.sqlite3" if 参数.库引擎 == "sqlite"
               else "django.db.backends.mysql"),
        "名字": 参数.库名,
        "用户": 参数.库用户,
        "密码": 参数.库密码,
        "主机": 参数.库主机,
        "端口": 参数.库端口,
    }
    管理员 = {"用户名": 参数.站长, "密码": 参数.密码, "邮箱": 参数.邮箱}
    内容 = 模板.format(
        站点名=参数.站点名, 副标题=参数.副标题, 域名=参数.域名,
        另外允许的主机=[], 一句话=参数.一句话, 密钥=secrets.token_urlsafe(50),
        数据库=数据库, 管理员=管理员,
    )
    if os.path.exists(配置路径) and not 参数.覆盖 and not 干跑:
        print("✗ 配置.py 已经存在。真要覆盖就加 --覆盖（旧文件不会被备份）")
        return False
    if not 干跑:
        with open(配置路径, "w", encoding="utf-8") as 文件:
            文件.write(内容)
        print("✓ 写好 配置.py（密钥是随机生成的）")
    else:
        print("[干跑] 会写 配置.py，数据库 =", 数据库, "，站长 =", 管理员["用户名"])
    return True


def 建库(参数, 干跑):
    if 参数.库引擎 == "sqlite":
        print("· SQLite：不用建库，迁移时自动生成 %s" % 参数.库名)
        return True
    try:
        驱动 = __import__("MySQLdb")
    except ImportError:
        print("✗ 缺 MySQL 驱动。先跑：pip install mysqlclient")
        return False
    if 干跑:
        print("[干跑] 会连 %s:%s 建库 %s（字符集 utf8mb4）"
              % (参数.库主机, 参数.库端口, 参数.库名))
        return True
    try:
        连 = 驱动.connect(host=参数.库主机, port=int(参数.库端口),
                        user=参数.库用户, passwd=参数.库密码)
        游 = 连.cursor()
        游.execute("CREATE DATABASE IF NOT EXISTS `%s` CHARACTER SET utf8mb4 "
                   "COLLATE utf8mb4_unicode_ci" % 参数.库名)
        连.commit()
        连.close()
        print("✓ 数据库 %s 就绪" % 参数.库名)
        return True
    except Exception as 错:
        print("✗ 建库失败：%s" % 错)
        print("  请确认：MySQL 已在跑、账号有建库权限、端口对不对")
        return False


def 跑(*命令, 干跑=False):
    可读 = " ".join(命令)
    if 干跑:
        print("[干跑] 会执行：", 可读)
        return True
    print("·", 可读)
    结果 = subprocess.run([sys.executable] + list(命令), cwd=根目录)
    return 结果.returncode == 0


def 迁移(干跑):
    """走 manage.py 而不是 -m django：后者不会自动设置 DJANGO_SETTINGS_MODULE，
       真跑会报 "settings are not configured"（第一次自测就踩到了）。"""
    return 跑("manage.py", "migrate", "--noinput", 干跑=干跑)


def 建站长(参数, 干跑):
    """建/更新站长账号。密码走环境变量传给子进程 —— 不走命令行参数，
       否则 ps / 进程列表里能直接看到密码。"""
    脚本 = (
        "import os, django;"
        "os.environ.setdefault('DJANGO_SETTINGS_MODULE','站点.settings');"
        "django.setup();"
        "from django.contrib.auth.models import User;"
        "u, 新 = User.objects.get_or_create(username=os.environ['装_名'],"
        " defaults={'email': os.environ.get('装_邮','')});"
        "u.is_staff = True; u.is_superuser = True;"
        "u.set_password(os.environ['装_密']); u.save();"
        "print('✓ 站长账号就绪：', u.username)"
    )
    if 干跑:
        print("[干跑] 会建/更新站长账号：", 参数.站长)
        return True
    环境 = dict(os.environ)
    环境.update({"装_名": 参数.站长, "装_密": 参数.密码, "装_邮": 参数.邮箱})
    结果 = subprocess.run([sys.executable, "-c", 脚本], cwd=根目录, env=环境)
    return 结果.returncode == 0


def 示例数据(干跑):
    if not os.path.exists(os.path.join(根目录, "建初数据.py")):
        print("· 没有 建初数据.py，跳过（空库也完全能跑）")
        return True
    return 跑("建初数据.py", 干跑=干跑)


def 主函数():
    解析 = argparse.ArgumentParser(
        description="子书梦夏 一键安装：写配置 → 建库 → 迁移 → 建站长",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    解析.add_argument("--检查", action="store_true", help="干跑：只说会做什么，不改任何东西")
    解析.add_argument("--覆盖", action="store_true", help="配置.py 已存在时也覆盖")
    解析.add_argument("--示例数据", action="store_true", help="额外写一点示例内容（可选）")
    解析.add_argument("--站长", default="")
    解析.add_argument("--密码", default="")
    解析.add_argument("--邮箱", default="")
    解析.add_argument("--站点名", default="")
    解析.add_argument("--副标题", default="我的笔记本")
    解析.add_argument("--域名", default="example.com")
    解析.add_argument("--一句话", default="记录每天的一点东西")
    解析.add_argument("--库引擎", default="", choices=["", "mysql", "sqlite"])
    解析.add_argument("--库名", default="")
    解析.add_argument("--库用户", default="")
    解析.add_argument("--库密码", default="")
    解析.add_argument("--库主机", default="127.0.0.1")
    解析.add_argument("--库端口", default="3306")
    解析.add_argument("--端口", default="8000", help="装完后本地起的端口（只用于提示）")
    参数 = 解析.parse_args()

    print("==== 子书梦夏 · 一键安装 ====\n")
    if not 参数.站长:
        参数.站长 = 问("站长用户名", "admin")
    if not 参数.密码:
        参数.密码 = 问("站长密码（不会显示在日志里）", "")
        if not 参数.密码:
            print("✗ 密码不能空")
            return 1
    if not 参数.邮箱:
        参数.邮箱 = 问("站长邮箱", "%s@example.com" % 参数.站长)
    if not 参数.站点名:
        参数.站点名 = 问("站点名", "我的笔记站")
    if not 参数.库引擎:
        参数.库引擎 = 问("数据库类型 mysql / sqlite", "mysql").lower()
    if 参数.库引擎 not in ("mysql", "sqlite"):
        print("✗ 数据库类型只能是 mysql 或 sqlite")
        return 1
    if not 参数.库名:
        参数.库名 = 问("数据库名", "blog" if 参数.库引擎 == "mysql" else "db.sqlite3")
    if 参数.库引擎 == "mysql":
        if not 参数.库用户:
            参数.库用户 = 问("数据库用户", "blog")
        if not 参数.库密码:
            参数.库密码 = 问("数据库密码", "")

    干跑 = 参数.检查
    if not 建配置(参数, 干跑):
        return 1
    if not 建库(参数, 干跑):
        return 1
    if not 迁移(干跑):
        print("✗ 迁移失败")
        return 1
    if not 建站长(参数, 干跑):
        print("✗ 建站长失败")
        return 1
    if 参数.示例数据:
        示例数据(干跑)

    print("\n==== 装完了 ====")
    if not 干跑:
        print("启动：python app.py            （或 python manage.py runserver 0.0.0.0:%s）" % 参数.端口)
        print("后台：http://127.0.0.1:%s/写/   用刚才那个站长账号登录" % 参数.端口)
        print("注意：现在是空库；后台「网站设置」里可以改站点名、头像、封面。")
    return 0


if __name__ == "__main__":
    sys.exit(主函数())
