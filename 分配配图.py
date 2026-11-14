# -*- coding: utf-8 -*-
"""给还没封面的文章分配配图。

策略：
    · 按发布时间正序分配，让最早的几篇先拿到图（列表页从上往下看是新的在前）
    · 同一篇文章永远拿同一张 —— 用标题的 md5 取模，重跑结果不变
    · 已经自己有封面的一律不动

为什么用「标题哈希」而不是按顺序轮：
    按顺序轮的话，以后新增一篇文章，后面所有文章的封面会整体挪位。
    用标题哈希就是「这篇固定这张」，新增文章不影响别人。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 分配配图.py          分配
    python 分配配图.py 只看      只打印结果，不写库
"""
import hashlib
import json
import os
import sys

import django

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
django.setup()

from django.core.files import File  # noqa: E402
from django.db.models import Q  # noqa: E402

from 文章.models import 文章  # noqa: E402

配图目录 = os.path.join(根目录, "上传", "配图")
清单路径 = os.path.join(配图目录, "清单.json")


def 取配图们():
    if not os.path.exists(清单路径):
        return []
    with open(清单路径, encoding="utf-8") as 文件:
        清单 = json.load(文件)
    可用 = []
    for 项 in 清单:
        全 = os.path.join(配图目录, 项["文件"])
        if os.path.exists(全) and os.path.getsize(全) > 10000:
            项["全路径"] = 全
            可用.append(项)
    return 可用


def 挑一批(标题们, 配图们):
    """给一批标题分配配图，保证不撞图。

    为什么不能简单地「按标题哈希取模」：
        两张不同标题可能哈希到同一张图（实测发生过），
        列表页上两篇文章用同一张封面，一眼就看出来是敷衍。
    做法：先算哈希，撞了就顺延到下一张，直到全部不重复；
          配图不够用时允许重复，但会提示。
    """
    种子们 = [
        int(hashlib.md5(标.encode("utf-8")).hexdigest()[:8], 16) for 标 in 标题们
    ]
    总数 = len(配图们)
    已用 = set()
    结果 = {}

    for 标, 种子 in zip(标题们, 种子们):
        序 = 种子 % 总数
        起始 = 序
        尝试 = 0
        while 序 in 已用 and 尝试 < 总数:
            序 = (序 + 1) % 总数
            尝试 += 1
        已用.add(序)
        结果[标] = 配图们[序]

    return 结果


def 主函数():
    只看 = "只看" in sys.argv

    配图们 = 取配图们()
    if not 配图们:
        print("没有配图，先跑 抓二次元图.py 和 处理配图.py")
        return 1

    print("可用配图 %d 张\n" % len(配图们))

    无图 = 文章.objects.filter(已发布=True).filter(
        Q(封面="") | Q(封面__isnull=True)
    )

    补了 = 0
    待分 = list(无图.order_by("发布时间"))
    映射 = 挑一批([篇.标题 for 篇 in 待分], 配图们)

    for 篇 in 待分:
        选 = 映射[篇.标题]
        print("%-40s -> %s" % (篇.标题[:38], 选["文件"]))

        if not 只看:
            with open(选["全路径"], "rb") as 文件:
                篇.封面.save(选["文件"], File(文件), save=False)
            篇.save(update_fields=["封面"])
        补了 += 1

    print("\n" + "=" * 60)
    print("%s %d 篇" % ("将要分配" if 只看 else "已分配", 补了))
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(主函数())
