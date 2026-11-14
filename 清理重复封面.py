# -*- coding: utf-8 -*-
"""把正文里「和封面同一张图」的 Markdown 图片行删掉。

只删 ![alt](路径) 这种独立成行的图片语法，且路径必须指向就是这篇的封面那张。
正文里同名的普通文字（比如教程里提到的 pack_icon.png 文件名）、
其它配图、以及行内的下载链接，一律不动。

跑法：
    python 清理重复封面.py          # 只看，不写库
    python 清理重复封面.py --真删   # 真的写库
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
import django

django.setup()

from 文章.models import 文章

# 一整行只有一个图片语法（前后可能有空白）
整行图片 = re.compile(r"^\s*!\[[^\]]*\]\(\s*([^)\s]+)\s*\)\s*$")


def 清理一篇(篇):
    """返回 (新正文, 删掉的行们)。没有可删的就返回原文。"""
    封面名 = os.path.basename(篇.封面.name or "")
    if not 封面名:
        return 篇.正文 or "", []

    行们 = (篇.正文 or "").split("\n")
    留下, 删掉 = [], []
    for 行 in 行们:
        命中 = 整行图片.match(行)
        # 只认「整行就是一张图」且「这张图正是本文封面」
        if 命中 and 封面名 in 命中.group(1):
            删掉.append(行)
            continue
        留下.append(行)

    if not 删掉:
        return 篇.正文 or "", []

    # 删完可能留下连续空行 / 开头空行，收一下，别让排版忽然多出空白
    新正文 = "\n".join(留下)
    新正文 = re.sub(r"\n{3,}", "\n\n", 新正文).strip("\n")
    return 新正文, 删掉


def 主():
    真删 = "--真删" in sys.argv
    要改 = []
    for 篇 in 文章.objects.exclude(封面="").exclude(封面__isnull=True).order_by("id"):
        新正文, 删掉 = 清理一篇(篇)
        if 删掉:
            要改.append((篇, 新正文, 删掉))

    print("有封面的文章：", 文章.objects.exclude(封面="").exclude(封面__isnull=True).count())
    print("正文里重复贴了封面的：", len(要改))
    print()

    for 篇, 新正文, 删掉 in 要改:
        print(f"#{篇.id} {篇.标题}")
        print(f"   封面 {os.path.basename(篇.封面.name)}")
        for 行 in 删掉:
            print(f"   删掉这行: {行!r}")
        print(f"   正文 {len(篇.正文 or '')} -> {len(新正文)} 字")
        print()

    if not 真删:
        print("（只是预览，加 --真删 才写库）")
        return 0

    for 篇, 新正文, 删掉 in 要改:
        # update_fields 只动正文，不碰修改时间以外的字段，也不触发别的地方
        篇.正文 = 新正文
        篇.save(update_fields=["正文"])
        print(f"已改 #{篇.id} {篇.标题}")
    print(f"\n共改了 {len(要改)} 篇")
    return 0


if __name__ == "__main__":
    sys.exit(主())
