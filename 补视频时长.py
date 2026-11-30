# -*- coding: utf-8 -*-
"""把「推荐视频」的精确时长补齐（给随机播放用）。

为什么要这个脚本：
    随机播放要「在片子的真实时长里抽一个起播点」，而那 23 部片子全是 B 站的、
    时长秒 都是 0 —— 没有秒数就只能从头放，随机就只剩「随机挑一部」，
    不是用户要的「像电视那样从中间接上」。

怎么拿时长：
    B 站公开的 view 接口按 BV 号查，返回里 videos[].duration 是秒数。
    不需要登录、不需要 cookie，一个 BV 号一个请求。

跑法（在 F:\\wwwroot\\zisheng 里）：
    & 'C:\\Users\\zisheng\\AppData\\Local\\Programs\\Python\\Python315\\python.exe' 补视频时长.py
    & '...\\python.exe' 补视频时长.py --覆盖    # 连已经有值的一起重读
"""
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django  # noqa: E402

django.setup()

from 文章.models import 推荐视频  # noqa: E402

接口 = "https://api.bilibili.com/x/web-interface/view?bvid="
头 = {
    # 不带 UA 的话 B 站会给一个 412（风控），实测加了就正常
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://www.bilibili.com/",
}


def 取时长(号):
    """按 BV 号问 B 站要总秒数。拿不到返回 0。"""
    try:
        # 必须用 Request 包一层：urlopen 没有 headers 关键字参数，
        # 直接传会 TypeError（我第一次就写错了，23 部全失败）。
        请求 = urllib.request.Request(接口 + 号, headers=头)
        with urllib.request.urlopen(请求, timeout=15) as 回:
            数据 = json.loads(回.read().decode("utf-8", "replace"))
    except Exception as 错:
        print("    请求失败：%s" % 错)
        return 0
    if 数据.get("code") != 0:
        print("    接口说：%s" % 数据.get("message"))
        return 0
    页们 = ((数据.get("data") or {}).get("pages")) or []
    # 分 P 的片子把每一 P 的时长加起来算总长 ——
    # 播放器是按整条放的，只用第 1 P 的时长会抽到后半段外面去。
    if 页们:
        总 = sum(int(页.get("duration") or 0) for 页 in 页们)
        if 总:
            return 总
    return int(((数据.get("data") or {}).get("duration")) or 0)


def 主函数():
    覆盖 = "--覆盖" in sys.argv
    要补 = 推荐视频.objects.all()
    if not 覆盖:
        要补 = 要补.filter(时长秒=0)

    print("要处理 %d 部片子" % 要补.count())
    成功 = 失败 = 0
    for 片 in 要补:
        if not 片.B站号:
            if 片.视频文件:
                print("跳过 %s（本地片，时长得靠上传时读，或后台手填）" % 片.标题[:24])
            else:
                print("跳过 %s（既没 BV 号也没本地文件）" % 片.标题[:24])
            失败 += 1
            continue

        秒 = 取时长(片.B站号)
        if 秒 > 0:
            片.时长秒 = 秒
            片.save(update_fields=["时长秒"])
            print("OK  %-26s %5d 秒（%d 分 %d 秒）" % (片.标题[:26], 秒, 秒 // 60, 秒 % 60))
            成功 += 1
        else:
            print("--  %-26s 没拿到时长" % 片.标题[:26])
            失败 += 1
        # B 站接口有频率限制，慢一点更稳（23 部片多花二十来秒，值）
        time.sleep(1.2)

    print()
    print("成功 %d，失败 %d" % (成功, 失败))
    print("现在有 %d / %d 部片子有时长，随机播放就能从中间接上了"
          % (推荐视频.objects.exclude(时长秒=0).count(), 推荐视频.objects.count()))


if __name__ == "__main__":
    主函数()
