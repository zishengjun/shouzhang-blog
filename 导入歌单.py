# -*- coding: utf-8 -*-
"""把一整个网易云歌单搬进「emo时间」音乐台（歌曲表）。

为什么单独一个脚本：
    后台「歌单管理」是一首一首加的。四百多首手点不现实，所以这里走网易云
    公开接口批量取歌名 / 歌手 / 封面 / 歌曲 ID，一次写库。

    搬进来的是「引用」不是音频：歌曲表里存 网易云编号，前台音乐台用网易云的
    外链播放器放（和后台手动加一首填 ID 的效果完全一样）。付费/无版权的歌
    在外链播放器里可能只放 30 秒或者直接报错 —— 那是网易云的限制，不是这里漏了。

封面：
    原图 1200×1200、单张 3MB，四百张就是 1.2GB，拍立得墙一个页面能拉几百 MB。
    所以统一取 ?param=300y300 的缩略图，再压成质量 82 的 JPEG（约 30KB/张）。
    同一张专辑封面在歌单里会重复出现，按网易云的图片编号去重，只存一份。

幂等：
    按 网易云编号 判重，已经导过的歌直接跳过。可以反复跑，也可以换个歌单再跑一次。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 导入歌单.py                    导默认歌单
    python 导入歌单.py 492636393          导指定歌单
    python 导入歌单.py 492636393 只看      只抓+打印，不下载封面、不写库
"""
import io
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import django

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
django.setup()

from PIL import Image  # noqa: E402

from 文章.models import 歌曲  # noqa: E402

默认歌单 = "492636393"
封面目录 = os.path.join(根目录, "上传", "音乐封面")
封面边长 = 300
封面质量 = 82
用户代理 = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0"
表头 = {
    "User-Agent": 用户代理,
    "Referer": "https://music.163.com/",
}

# 一次能问多少首：接口自己会截断，400 是实测不丢的批量
每批 = 400
下载线程 = 6


def _取地址(地址, 数据=None):
    """GET / POST 统一走这里：带上网易云要求的 UA 和 Referer，否则接口回 -460。"""
    if 数据 is not None:
        数据 = 数据.encode("utf-8")
        头 = dict(表头, **{"Content-Type": "application/x-www-form-urlencoded"})
    else:
        头 = 表头
    请求 = urllib.request.Request(地址, data=数据, headers=头)
    with urllib.request.urlopen(请求, timeout=60) as 回应:
        return 回应.read()


def 取歌单(歌单号):
    """返回 (歌单名, [歌曲 ID…])，顺序就是歌单里的顺序。

    注意不能用 /api/v6/playlist/detail 里的 playlist.tracks：那个只给前 6 首，
    完整的只在 trackIds 里。
    """
    import json

    内容 = _取地址("https://music.163.com/api/v6/playlist/detail?id=%s" % 歌单号)
    数据 = json.loads(内容.decode("utf-8", "replace"))
    if 数据.get("code") != 200 or not 数据.get("playlist"):
        raise SystemExit("取歌单失败，接口回：%s" % 数据.get("code"))
    歌单 = 数据["playlist"]
    编号们 = [项["id"] for 项 in 歌单.get("trackIds") or []]
    return 歌单.get("name") or 歌单号, 编号们


def 取歌曲(编号们):
    """批量取歌曲详情。返回的列表顺序不保证，调用方按 编号们 重排。"""
    import json

    结果 = {}
    for 起 in range(0, len(编号们), 每批):
        这批 = 编号们[起:起 + 每批]
        c = "[" + ",".join('{"id":%d}' % 号 for 号 in 这批) + "]"
        内容 = _取地址(
            "https://music.163.com/api/v3/song/detail",
            "c=" + urllib.parse.quote(c),
        )
        数据 = json.loads(内容.decode("utf-8", "replace"))
        if 数据.get("code") != 200:
            raise SystemExit("取歌曲失败，接口回：%s" % 数据.get("code"))
        for 歌 in 数据.get("songs") or []:
            结果[歌["id"]] = 歌
    return [结果[号] for 号 in 编号们 if 号 in 结果]


def 图片编号(地址):
    """https://p2.music.126.net/xx==/109951165566710305.jpg -> 109951165566710305

    同一张专辑封面在歌单里会重复几百次，用这个当文件名天然去重。
    """
    if not 地址:
        return ""
    名 = os.path.basename(urllib.parse.urlparse(地址).path)
    return os.path.splitext(名)[0]


def 下封面(图号, 地址):
    """下一张缩略图、压成 JPEG。返回 (图号, 文件名或空串, 错误说明)。"""
    文件名 = 图号 + ".jpg"
    存的 = os.path.join(封面目录, 文件名)
    if os.path.exists(存的) and os.path.getsize(存的) > 0:
        return 图号, 文件名, ""
    地址 = 地址.replace("http://", "https://", 1) + "?param=%dy%d" % (封面边长, 封面边长)
    try:
        原图 = _取地址(地址)
        图 = Image.open(io.BytesIO(原图))
        if 图.mode in ("RGBA", "LA", "P"):
            图 = 图.convert("RGBA")
            底 = Image.new("RGB", 图.size, (255, 255, 255))
            底.paste(图, mask=图.split()[-1])
            图 = 底
        elif 图.mode != "RGB":
            图 = 图.convert("RGB")
        if 图.size != (封面边长, 封面边长):
            图 = 图.resize((封面边长, 封面边长), Image.LANCZOS)
        图.save(存的, "JPEG", quality=封面质量, optimize=True, progressive=True)
        return 图号, 文件名, ""
    except Exception as 错:  # 单张失败不该让整单导不进去
        return 图号, "", "%s：%s" % (图号, 错)


def 主函数():
    歌单号 = 默认歌单
    只看 = False
    for 参数 in sys.argv[1:]:
        if 参数 == "只看":
            只看 = True
        elif 参数.isdigit():
            歌单号 = 参数

    print("歌单号", 歌单号)
    歌单名, 编号们 = 取歌单(歌单号)
    print("《%s》，%d 首" % (歌单名, len(编号们)))
    if not 编号们:
        raise SystemExit("这个歌单是空的，什么都没导。")

    歌们 = 取歌曲(编号们)
    print("取到详情 %d 首" % len(歌们))

    # ---- 封面：先按图片编号去重，再并发下
    图地址 = {}
    for 歌 in 歌们:
        号 = 图片编号((歌.get("al") or {}).get("picUrl") or "")
        if 号 and 号 not in 图地址:
            图地址[号] = (歌.get("al") or {})["picUrl"]
    有图 = sum(1 for 歌 in 歌们 if 图片编号((歌.get("al") or {}).get("picUrl") or ""))
    print("封面：%d 首有图，去重后 %d 张" % (有图, len(图地址)))

    if 只看:
        for 歌 in 歌们[:10]:
            print("  %s — %s" % (歌["name"], "/".join(a["name"] for a in 歌.get("ar") or [])))
        print("（只看：没下封面、没写库）")
        return

    os.makedirs(封面目录, exist_ok=True)
    # 已经存过的图不用重下：幂等重跑时这一步几乎是空的
    要做 = [(号, 址) for 号, 址 in 图地址.items()
            if not os.path.exists(os.path.join(封面目录, 号 + ".jpg"))]
    print("要下 %d 张封面（已有 %d 张）" % (len(要做), len(图地址) - len(要做)))
    图文件 = {号: 号 + ".jpg" for 号, _ in 图地址.items()
              if os.path.exists(os.path.join(封面目录, 号 + ".jpg"))}
    失败 = []
    with ThreadPoolExecutor(max_workers=下载线程) as 池:
        任务 = [池.submit(下封面, 号, 址) for 号, 址 in 要做]
        for 序, 任务对象 in enumerate(任务, 1):
            号, 文件名, 错误 = 任务对象.result()
            if 错误:
                失败.append(错误)
            elif 文件名:
                图文件[号] = 文件名
            if 序 % 50 == 0 or 序 == len(任务):
                print("  封面 %d/%d" % (序, len(任务)))
    if 失败:
        print("有 %d 张封面没下下来（这些歌先不留封面，不影响导歌）：" % len(失败))
        for 行 in 失败[:5]:
            print("   ", 行)

    # ---- 写库：按 网易云编号 判重，已存在的不动
    新加 = 更新 = 跳过 = 0
    没有 = []
    for 序, 歌 in enumerate(歌们, 1):
        编号 = str(歌["id"])
        歌手 = " / ".join(a["name"] for a in 歌.get("ar") or [])
        图号 = 图片编号((歌.get("al") or {}).get("picUrl") or "")
        封面 = ("音乐封面/" + 图文件[图号]) if 图号 in 图文件 else ""

        旧 = 歌曲.objects.filter(网易云编号=编号).first()
        if 旧:
            # 只补空着的封面，别把人工改过的歌名 / 心情 / 排序盖掉
            if 封面 and not 旧.封面:
                旧.封面 = 封面
                旧.save(update_fields=["封面"])
                更新 += 1
            else:
                跳过 += 1
            continue

        歌曲.objects.create(
            歌名=(歌.get("name") or "").strip()[:120] or "未命名",
            歌手=歌手[:120],
            网易云编号=编号,
            封面=封面,
            心情="",
            想说的话="",
            已上架=True,
            排序=序,          # 排序 = 歌单里的名次，前台就按原顺序铺
        )
        新加 += 1
        if not 封面:
            没有.append(歌.get("name"))

    print("新加 %d 首，补封面 %d 首，已有跳过 %d 首" % (新加, 更新, 跳过))
    if 没有:
        print("其中 %d 首没封面：%s" % (len(没有), "、".join(没有[:8])))
    print("歌单里现在共 %d 首上架的" % 歌曲.objects.filter(已上架=True).count())


if __name__ == "__main__":
    主函数()
