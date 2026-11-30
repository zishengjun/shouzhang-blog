# -*- coding: utf-8 -*-
"""量各页面的真实耗时，找出「卡卡的」是哪一段。

为什么先量再说：
    「感觉卡」有很多种可能 —— 数据库查询多、模板渲染慢、静态资源大、首屏要等图。
    凭感觉改代码，往往优化了不慢的地方、真正慢的还留着。
    这个脚本用 Django 自带的测试客户端直接调视图，把两段时间分开量：
        SQL 用时（数据库往返）  与  总用时（含模板渲染）
    差值就是模板/视图代码的耗时。再配合数一下查询条数，N+1 一眼就能看出来。

跑法：
    python 量性能.py
    python 量性能.py http://127.0.0.1:8094    # 打真实服务器（含网络+Gzip）
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django  # noqa: E402

django.setup()

from django.db import connection, reset_queries  # noqa: E402
from django.test import Client  # noqa: E402

主机 = {"SERVER_NAME": "127.0.0.1", "SERVER_PORT": "80"}

# 要量的页面：(名字, 路径)
页面们 = [
    ("首页", "/"),
    ("我的主页(列表)", "/文章/"),
    ("我的动态", "/动态/"),
    ("emo时间", "/emo/"),
    ("emo(站长单)", "/emo/?看=站长"),
    ("视频推荐", "/视频/"),
    ("网站空间", "/空间/"),
    ("安利", "/安利/"),
    ("关于", "/关于/"),
    ("后台首页", "/写/"),
    ("后台内容管理", "/写/文章/"),
    ("后台写文章", "/写/文章/新/"),
    ("后台emo歌单", "/写/歌单/"),
    ("后台设视频", "/写/视频/"),
    ("后台网站设置", "/写/设置/"),
]


def 量一次(客, 路径, 预热=1):
    """跑 预热 次热身，然后量一次，返回 (总毫秒, SQL毫秒, 查询条数, 字节数, 状态码)。"""
    for _ in range(预热):
        客.get(路径, **主机)

    reset_queries()
    connection.force_debug_cursor = True

    开始 = time.perf_counter()
    回 = 客.get(路径, **主机)
    总 = (time.perf_counter() - 开始) * 1000

    SQL毫秒 = 0.0
    for 查 in connection.queries:
        try:
            SQL毫秒 += float(查.get("time") or 0) * 1000
        except (TypeError, ValueError):
            pass
    条数 = len(connection.queries)
    connection.force_debug_cursor = False

    字节 = len(回.content) if hasattr(回, "content") else 0
    return 总, SQL毫秒, 条数, 字节, 回.status_code


def 主函数():
    import 配置 as 本机配置

    客 = Client()
    客.login(username=本机配置.管理员["用户名"], password=本机配置.管理员["密码"])

    print("=" * 82)
    print("%-18s %9s %9s %8s %7s %10s" % ("页面", "总ms", "SQL ms", "其他ms", "查询数", "字节"))
    print("-" * 82)

    排行 = []
    for 名字, 路径 in 页面们:
        try:
            总, SQL, 条数, 字节, 态 = 量一次(客, 路径)
        except Exception as 错:
            print("%-18s  失败：%s" % (名字, 错))
            continue
        其他 = 总 - SQL
        排行.append((总, 名字, SQL, 其他, 条数, 字节, 态))
        print("%-18s %9.1f %9.1f %8.1f %7d %10d%s"
              % (名字, 总, SQL, 其他, 条数, 字节, "" if 态 == 200 else "  [%d]" % 态))

    print("-" * 82)
    print("按耗时排序（最慢的排前面）：")
    排行.sort(reverse=True)
    for 总, 名字, SQL, 其他, 条数, 字节, 态 in 排行[:8]:
        print("  %-18s %7.1f ms   SQL %5.1f  查询 %3d 条" % (名字, 总, SQL, 条数))

    print()
    print("提示：")
    print("  · 查询数超过 50 条的多半是 N+1（模板里对每条再查一次）")
    print("  · 「其他ms」远大于 SQL 的，是模板渲染或 Python 代码在慢")
    print("  · 字节数大但不慢的，是 Gzip 已经压过（见 站点/压缩.py）")
    return 0


if __name__ == "__main__":
    sys.exit(主函数())
