# -*- coding: utf-8 -*-
"""给 emo时间 的歌补齐「能听的音频」「歌词」「时长」。

为什么需要这个脚本
    emo时间 原来靠网易云外链播放器放歌，结果三件事都做不到：
      1. 切页就断（外链是 iframe，跨域拿不到播放状态，SPA 换页直接把它销毁）
      2. 没有歌词（外链播放器里的歌词面板跨域读不到）
      3. 付费歌只给 30 秒，而且报错时界面毫无反应
    要真的当成音乐播放器用，音频必须落在自己的服务器上。

音源怎么选（这是本脚本最要紧的判断）
    实测 419 首的可用情况：
      · 官方 outer/url —— 免费歌给完整 mp3，付费歌给一坨 HTML（浏览器报 code 4）
      · meting 镜像   —— 免费歌 / fee=8 给完整 320k，fee=1（VIP）只给 30 秒试听
    所以「完整可下」的只有 235 首；剩下 140 首 VIP + 44 首没音源，一律下架
    （用户已确认：先只做能搞定的，其余下架，不做残次品）。

    关键：一定要**验完整性**。镜像对 VIP 歌不报错，它老老实实返回一个
    30 秒的 mp3（0.5MB / 128k）—— 不校验的话，库里就躺着一堆「点开只有 30 秒」
    的假完整音频，比直接没有更糟。校验办法：解析 MP3 帧头算真实时长，
    和网易云接口给的 dt 对不上就丢掉。

歌词
    走 /api/song/lyric，412/419 首有带 [mm:ss.xx] 时间轴的 LRC，7 首纯音乐。
    存进 歌曲.歌词 字段，前台零延迟，不用每次听歌都去求网易云（容易 503）。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 导入音频和歌词.py 只看        只统计，不下载不写库
    python 导入音频和歌词.py 歌词        只补歌词和时长，不下载音频
    python 导入音频和歌词.py             全部干（音频已存在会跳过，可重跑）
    python 导入音频和歌词.py 全部        同上，但连已存在的也重新校验一遍
"""
import concurrent.futures as cf
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

import django

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
django.setup()

from django.db import transaction  # noqa: E402

from 文章.models import 歌曲, 歌单  # noqa: E402

音频目录 = os.path.join(根目录, "上传", "音乐")
用户代理 = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0"
头 = {"User-Agent": 用户代理, "Referer": "https://music.163.com/"}
下载线程 = 6
取词线程 = 6

# MPEG1 Layer3 的码率表（kbps）。VIP 歌的试听片段是 128k，完整歌多是 320k，
# 靠码率 + 帧数算出来的时长能如实反映「到底给了多少秒」。
码率表 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320]
采样表 = [44100, 48000, 32000]
每帧采样 = 1152


def _取(地址, 超时=40, data=None, 表头=None):
    请求 = urllib.request.Request(地址, data=data, headers=表头 or 头)
    # timeout 必须写成关键字：urlopen 的第二个位置参数是 data（请求体），
    # 把 30 传进去会被当成 body 去发，报「int object is not iterable」——
    # 而这个异常又被上面的 except 吞掉，表现成「歌词全都取不到」（踩过）。
    return urllib.request.urlopen(请求, timeout=超时)


def 查基准时长(编号们):
    """从网易云接口取每首歌的官方时长（秒），作为「下到的是不是完整版」的基准。

    为什么不能图省事用 歌曲.时长 字段：那个字段一开始是 0（导入歌单时没填），
    而校验写的是 `if 歌.时长 and 秒 < 歌.时长 * 0.85` —— 0 让整个条件短路，
    于是 140 首 30 秒的试听片段全被当成完整版收了进来（踩过，代价是 2GB 里
    有 100MB 是没用的残片）。基准必须来自接口的 dt，不能来自一个可能为空的库字段。
    """
    结果 = {}
    每批 = 200
    编号们 = [号 for 号 in 编号们 if 号]
    for 起 in range(0, len(编号们), 每批):
        这批 = 编号们[起:起 + 每批]
        c = "[" + ",".join('{"id":%s}' % 号 for 号 in 这批) + "]"
        try:
            数据 = json.loads(
                _取("https://music.163.com/api/v3/song/detail",
                    data=("c=" + urllib.parse.quote(c)).encode(),
                    表头=dict(头, **{"Content-Type": "application/x-www-form-urlencoded"}),
                    ).read().decode("utf-8", "replace")
            )
            for 歌 in 数据.get("songs") or []:
                if 歌.get("dt"):
                    结果[str(歌["id"])] = 歌["dt"] / 1000.0
        except Exception:
            continue
    return 结果


def _id3长度(头字节):
    """跳过 ID3v2 标签（里面是封面、艺术家这些，不是音频）。"""
    if 头字节[:3] != b"ID3":
        return 0
    z = 头字节[6:10]
    大小 = (z[0] << 21) | (z[1] << 14) | (z[2] << 7) | z[3]
    尾 = 10 if (头字节[5] & 0x10) else 0
    return 10 + 大小 + 尾


def mp3时长(内容):
    """靠 CBR 帧算时长（秒）。算不出来返回 None。

    为什么不用现成库：这台机器没装 mutagen，为这一个功能加依赖不值当，
    CBR 的 MP3 帧长公式是固定的，三十行就够。
    """
    起 = _id3长度(内容)
    序 = 起
    上限 = min(len(内容) - 4, 起 + 200000)
    while 序 < 上限:
        if 内容[序] == 0xFF and (内容[序 + 1] & 0xE0) == 0xE0:
            版本 = (内容[序 + 1] >> 3) & 0x03
            层 = (内容[序 + 1] >> 1) & 0x03
            位率 = (内容[序 + 2] >> 4) & 0x0F
            采样 = (内容[序 + 2] >> 2) & 0x03
            if 版本 == 3 and 层 == 1 and 位率 not in (0, 15) and 采样 != 3:
                采样率 = 采样表[采样]
                填充 = (内容[序 + 2] >> 1) & 1
                帧长 = int(144000 * 码率表[位率] / 采样率) + 填充
                if 帧长 <= 0:
                    return None, None
                帧数 = (len(内容) - 起) // 帧长
                return 帧数 * 每帧采样 / 采样率, 码率表[位率]
        序 += 1
    return None, None


def 下音源(歌, 基准=None):
    """把一首歌的完整音频下下来。返回 (歌, 是否成功, 说明)。

    先试镜像（覆盖率高），失败再试官方 outer/url。两个都拿不到就认输。

    基准 是这首歌的官方时长（秒）。**必须传**：不传就没法分辨
    「完整 320k」和「30 秒试听 128k」—— 镜像对后者同样返回 200 + audio/mpeg，
    只有算出来的时长能拆穿它。
    """
    if not 歌.网易云编号:
        return 歌, False, "没有网易云编号"
    文件名 = "%s.mp3" % 歌.网易云编号
    存的 = os.path.join(音频目录, 文件名)

    for 源 in (
        "https://api.injahow.cn/meting/?type=url&id=%s" % 歌.网易云编号,
        "https://music.163.com/song/media/outer/url?id=%s.mp3" % 歌.网易云编号,
    ):
        try:
            回 = _取(源, 超时=90)
            种类 = (回.headers.get("Content-Type") or "").lower()
            if "html" in 种类:
                continue                      # 付费歌返回的是网页，不是音频
            内容 = 回.read()
            if len(内容) < 200000:
                continue                      # 0.5MB 那种就是试听片段，连试都别试
            秒, 码率 = mp3时长(内容)
            if not 秒:
                continue
            # 和官方时长对一下：差得太多就是试听版，宁可不收，也别放半截歌
            if 基准 and 秒 < 基准 * 0.85:
                return 歌, False, "只有 %.0f 秒（应为 %.0f 秒），是试听版" % (秒, 基准)
            with open(存的, "wb") as 文件:
                文件.write(内容)
            return 歌, True, "%.1fMB %dk 约%.0f秒" % (len(内容) / 1048576, 码率, 秒)
        except Exception:
            continue
    return 歌, False, "哪个源都拿不到"


def 取歌词(歌):
    """取 LRC 文本 + 翻译。返回 (歌, 歌词文本, 翻译文本, 是否纯音乐)。

    tv=-1 让网易云把 tlyric（翻译词）一起给；有翻译的外语歌
    前台歌词卡的「对照 / 译」两档就靠它。
    """
    if not 歌.网易云编号:
        return 歌, "", "", False
    try:
        回 = _取("https://music.163.com/api/song/lyric?id=%s&lv=-1&kv=-1&tv=-1"
                % 歌.网易云编号, 超时=30)
        数据 = json.loads(回.read().decode("utf-8", "replace"))
        词 = ((数据.get("lrc") or {}).get("lyric") or "").strip()
        译 = ((数据.get("tlyric") or {}).get("lyric") or "").strip()
        return 歌, 词, 译, (bool(数据.get("nolyric")) or not 词)
    except Exception:
        return 歌, "", "", False


def 主函数():
    只看 = "只看" in sys.argv
    只词 = "歌词" in sys.argv
    全验 = "全部" in sys.argv

    歌们 = list(歌曲.objects.all().order_by("排序", "id"))
    print("库里共 %d 首" % len(歌们))
    if not 歌们:
        raise SystemExit("没有歌，先跑 导入歌单.py。")

    os.makedirs(音频目录, exist_ok=True)

    # ---------------------------------------------------------- 歌词 + 翻译 + 时长
    print("\n[1/2] 取歌词和翻译…")
    有词 = 纯音 = 取不到 = 有译 = 0
    with cf.ThreadPoolExecutor(max_workers=取词线程) as 池:
        for 序, (歌, 词, 译, 纯) in enumerate(池.map(取歌词, 歌们), 1):
            if 词:
                有词 += 1
            elif 纯:
                纯音 += 1
            else:
                取不到 += 1
            if 译:
                有译 += 1
            # 已有歌词就不覆盖（人可能手改过）；翻译同理
            # 只看 模式只统计，一个字都不写库
            if not 只看:
                改 = []
                if 词 and not 歌.歌词:
                    歌.歌词 = 词
                    改.append("歌词")
                if 译 and not 歌.歌词翻译:
                    歌.歌词翻译 = 译
                    改.append("歌词翻译")
                if 改:
                    歌.save(update_fields=改)
            if 序 % 100 == 0:
                print("  歌词 %d/%d" % (序, len(歌们)), flush=True)
    print("  有歌词 %d 首（其中带翻译 %d），纯音乐 %d 首，取不到 %d 首" % (有词, 有译, 纯音, 取不到))

    if 只看 or 只词:
        if 只词:
            print("\n（只补歌词：没下音频）")
        return

    # ---------------------------------------------------------- 音频
    print("\n[2/2] 下音频…")
    # 基准时长从接口现取（不是库里的 时长 字段，原因见 查基准时长 的说明）
    print("  取官方时长当基准…")
    基准 = 查基准时长([歌.网易云编号 for 歌 in 歌们])
    print("  拿到 %d 首的官方时长" % len(基准))

    # 已有文件的不重下（除非说「全部」）。但「存在」不等于「完整」——
    # 之前那个 bug 就把 140 个 30 秒片段留在了盘上，所以这里顺手用基准校验一遍，
    # 短于八成的当场删掉重下。
    要下, 已有, 清掉 = [], 0, 0
    for 歌 in 歌们:
        存的 = os.path.join(音频目录, "%s.mp3" % 歌.网易云编号) if 歌.网易云编号 else ""
        if 存的 and os.path.exists(存的) and os.path.getsize(存的) > 200000 and not 全验:
            期 = 基准.get(歌.网易云编号)
            秒, _ = mp3时长(open(存的, "rb").read())
            if 期 and 秒 and 秒 < 期 * 0.85:
                os.remove(存的)          # 残片，删了重下（重下也只是确认拿不到）
                清掉 += 1
            else:
                已有 += 1
                continue
        要下.append(歌)
    print("  已有 %d 首，清掉残片 %d 首，要下 %d 首" % (已有, 清掉, len(要下)))

    成功 = []
    失败 = []
    with cf.ThreadPoolExecutor(max_workers=下载线程) as 池:
        任务 = [池.submit(下音源, 歌, 基准.get(歌.网易云编号)) for 歌 in 要下]
        for 序, 任务对象 in enumerate(任务, 1):
            歌, 好, 说明 = 任务对象.result()
            if 好:
                成功.append(歌)
            else:
                失败.append((歌, 说明))
            if 序 % 25 == 0 or 序 == len(要下):
                总MB = sum(os.path.getsize(os.path.join(音频目录, "%s.mp3" % g.网易云编号))
                           for g in 成功 if g.网易云编号) / 1048576
                语音 = "  音频 %d/%d  成功 %d  失败 %d  共 %.0fMB" % (
                    序, len(要下), len(成功), len(失败), 总MB)
                print(语音, flush=True)

    # 音频落盘以后回填 FileField 和时长
    with transaction.atomic():
        for 歌 in 成功:
            文件名 = "%s.mp3" % 歌.网易云编号
            存的 = os.path.join(音频目录, 文件名)
            歌.音频 = "音乐/" + 文件名
            秒, _ = mp3时长(open(存的, "rb").read())
            if 秒:
                歌.时长 = int(round(秒))
            歌.save(update_fields=["音频", "时长"])

    print("\n下好了 %d 首" % len(成功))
    if 失败:
        print("拿不到完整音频 %d 首（这些不会再上架，别在页面上放半截歌）：" % len(失败))
        for 歌, 说明 in 失败[:15]:
            print("   %-24s %s" % (歌.歌名[:22], 说明))
        if len(失败) > 15:
            print("   ……还有 %d 首" % (len(失败) - 15))

    可放 = 歌曲.objects.exclude(音频="").count()
    print("\n现在库里有完整音频的：%d 首" % 可放)

    # ---------------------------------------------------------- 收尾：不能放的就不上架
    # 两类都要处理：
    #   1. 字段指向已删文件（下载失败时文件被 rm，但更早的 bug 已经把路径写进库了）
    #      不清的话前台渲染出 404 的音频源，表现是「点了没反应也不报错」，最难查。
    #   2. 压根没有音频（只有网易云 ID）。这些歌曾经下过但拿不到完整版，
    #      音频字段一直是空的，光清「悬空」抓不到它们 —— 但上架就会在列表里
    #      占一行、点了没声，同样是残次品。
    修 = 0
    for 歌 in 歌曲.objects.filter(已上架=True):
        能不能 = False
        if 歌.音频:
            能不能 = os.path.exists(os.path.join(音频目录, os.path.basename(str(歌.音频))))
        if not 能不能:
            歌.已上架 = False
            if 歌.音频:
                歌.音频 = ""
            歌.save(update_fields=["已上架", "音频"])
            修 += 1
    if 修:
        print("下架 %d 首放不出来的（没音频 / 音频文件已不在）" % 修)

    # ---------------------------------------------------------- 给能放的歌建歌单
    _建默认歌单()

    可放 = 歌曲.objects.exclude(音频="").count()
    上架 = 歌曲.objects.filter(已上架=True).count()
    下架 = 歌曲.objects.filter(已上架=False).count()
    print("\n最终：有完整音频 %d 首，上架 %d 首，下架 %d 首" % (可放, 上架, 下架))
    print("（下架的自己留着，以后有音源再跑一次这个脚本就会补上并重新上架）")


# 默认歌单怎么来的：用户在网易云那边本来就是「一个大歌单」，
# 搬过来直接分析出几档反而要猜心思。这里只按「能放 / 有歌词 / 年代」这种
# 客观属性建几个，名字用中性说法，不替用户编情绪标签。
def _建默认歌单():
    # 不建「全部收藏」：前台那个「全部收藏」是虚拟的总览（所有上架的歌），
    # 不是一条真记录。再建一个同名的真歌单，左栏就会出现两行一模一样的东西（踩过）。
    组 = [
        ("有歌词", "带时间轴词，跟着唱", lambda 歌: bool(歌.歌词)),
        ("纯音乐", "没有词，只有曲", lambda 歌: not 歌.歌词),
    ]
    歌们 = list(歌曲.objects.filter(已上架=True))
    for 序号, (名, 说明, 判) in enumerate(组):
        单, 新建 = 歌单.objects.get_or_create(
            名字=名, defaults={"说明": 说明, "排序": 序号},
        )
        if 新建:
            print("  建了歌单《%s》" % 名)
        单.歌曲们.set([歌 for 歌 in 歌们 if 判(歌)])
        print("  《%s》%d 首" % (名, 单.歌曲们.count()))


if __name__ == "__main__":
    主函数()
