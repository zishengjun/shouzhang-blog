# -*- coding: utf-8 -*-
"""从网易云 / B 站「把这首（部）的信息拉过来」，填进后台的编辑表单。

为什么单独一个文件：
    这块要出去访问第三方接口，规则、UA、Referer、限流都是别人定的，
    和后台视图放一起会越滚越乱；单独放一处也方便以后换源或加源。

===== 它做什么 =====
    · 网易云：给一个歌曲 ID，拿回歌名、歌手、封面、歌词（LRC）、时长，
      并**判断这首歌能不能直接听**（VIP / 付费歌接口不给播放地址）。
    · B 站：给一个 BV 号，拿回标题、UP 主、封面、时长、简介、原页地址。

===== 为什么「VIP 判断」很重要 =====
    网易云的详情接口对 VIP 歌照样返回歌名和封面，只有**播放地址接口**才露馅：
    它会回 fee（收费类型），或者干脆不给 url。所以判断不能只看详情，
    要再打一次 player/url。拿到空 url 就等于「本站放不了，得自己传文件」。

===== 边界 =====
    · 只用公开接口，不要任何用户 cookie / 不登录第三方账号
    · 失败一律抛 拉取失败，由视图转成一句人话回给后台，不 500
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

# 网易云不带 UA / Referer 会回 -460，B 站不带会 403
_网易云头 = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://music.163.com/",
}

_B站头 = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com/",
}


class 拉取失败(Exception):
    """拉不到（或拉到了但不合法）。消息是直接给后台用户看的人话。"""


def _取(址, 头, 数据=None, 超时=20):
    if 数据 is not None:
        数据 = 数据.encode("utf-8")
        头 = dict(头, **{"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(
            urllib.request.Request(址, data=数据, headers=头), timeout=超时
        ) as 回:
            return 回.read()
    except urllib.error.HTTPError as 错:
        raise 拉取失败("对方接口回了 %s，稍后再试" % 错.code) from 错
    except Exception as 错:
        raise 拉取失败("连不上对方服务器：%s" % 错) from 错


# ================================================================ 网易云
def _网易云编号(原样):
    """用户可能填纯数字，也可能直接贴整条分享链接 / 歌单地址。

    能认：
        1461832326
        http://music.163.com/song?id=1461832326
        https://y.music.163.com/m/song?id=1461832326&uct2=...
    也可以贴「歌曲/1461832326」这种。
    """
    文 = (原样 or "").strip()
    if not 文:
        raise 拉取失败("先填一个网易云歌曲 ID")
    if 文.isdigit():
        return 文
    匹配 = re.search(r"(?:song[/?]|id=)(\d{5,})", 文) or re.search(r"(\d{6,})", 文)
    if not 匹配:
        raise 拉取失败("认不出这个 ID，贴纯数字或者整条歌曲链接都行")
    return 匹配.group(1)


def _下封面(地址, 子目录="音乐封面"):
    """把封面下回来存进 MEDIA_ROOT，返回相对路径（给 ImageField 用）。

    为什么要存本地而不是留外链：
        网易云的图片地址带防盗链，前台 <img> 直接引会 403；
        而且歌曲记录本来就该自己带一张图，别指着别人的 CDN 一直活着。
    """
    if not 地址:
        return ""
    地址 = 地址.replace("http://", "https://", 1)
    if "?" not in 地址:
        地址 += "?param=600y600"
    原图 = _取(地址, _网易云头)
    if len(原图) < 2000:
        return ""
    名 = re.sub(r"\W+", "", os.path.basename(urllib.parse.urlparse(地址).path)) or "封面"
    子 = os.path.join(settings.MEDIA_ROOT, 子目录)
    os.makedirs(子, exist_ok=True)
    文件名 = "拉取-%s.jpg" % 名[:60]
    全 = os.path.join(子, 文件名)
    with open(全, "wb") as 文件:
        文件.write(原图)
    return "%s/%s" % (子目录, 文件名)


def 拉网易云(原样编号, 下封面=False):
    """返回一个 dict，键和歌曲表单里的字段名一一对应，视图直接塞回前端。

    下封面=False（默认，2026-11 起）：封面只给官方外链，不下载到本地。
        实测 p*.music.126.net 的图在浏览器里不带 Referer 也能直连，
        访客的 <img> 直接引外链没问题，省服务器磁盘和抓取时间。
    下封面=True：老行为，抓回本地存进 上传/音乐封面/（想要自持一张图时用）。
    """
    编号 = _网易云编号(原样编号)

    # ---- 1. 详情：歌名、歌手、封面、时长
    c = '[{"id":%s}]' % 编号
    内容 = _取(
        "https://music.163.com/api/v3/song/detail",
        _网易云头,
        "c=" + urllib.parse.quote(c),
    )
    数 = json.loads(内容.decode("utf-8", "replace"))
    if 数.get("code") != 200 or not 数.get("songs"):
        raise 拉取失败("网易云没给这首歌（ID 对吗？可能是电台或已下架）")

    歌 = 数["songs"][0]
    歌手 = " / ".join(人.get("name") or "" for 人 in (歌.get("ar") or []) if 人.get("name"))
    专辑 = (歌.get("al") or {}).get("name") or ""
    毫秒 = 歌.get("dt") or 0
    封面址 = (歌.get("al") or {}).get("picUrl") or ""

    # ---- 2. 歌词：原词 + 翻译（有就一起给）
    歌词 = ""
    翻译 = ""
    try:
        词数 = json.loads(
            _取(
                "https://music.163.com/api/song/lyric?id=%s&lv=-1&kv=-1&tv=-1" % 编号,
                _网易云头,
            ).decode("utf-8", "replace")
        )
        歌词 = ((词数.get("lrc") or {}).get("lyric") or "").strip()
        翻译 = ((词数.get("tlyric") or {}).get("lyric") or "").strip()
    except 拉取失败:
        # 歌词拿不到不算致命：歌名歌手已经有了，让人自己填
        歌词 = ""

    # ---- 3. 能不能听：VIP / 付费歌这里露馅
    能听 = None
    fee = None
    try:
        播 = json.loads(
            _取(
                "https://music.163.com/api/song/enhance/player/url?ids=[%s]&br=320000" % 编号,
                _网易云头,
            ).decode("utf-8", "replace")
        )
        项 = (播.get("data") or [{}])[0]
        fee = 项.get("fee")
        能听 = bool(项.get("url"))
    except 拉取失败:
        能听 = None   # 判断不了就当没说，别吓人

    # 封面：默认只给外链；明确要本地才下（失败不影响其它字段）
    封面相对 = ""
    封面说明 = ""
    if 下封面:
        try:
            封面相对 = _下封面(封面址)
        except 拉取失败 as 错:
            封面说明 = "封面没下下来（%s），可以直接用外链或自己传一张" % 错

    return {
        "来源": "网易云",
        "网易云编号": 编号,
        "歌名": (歌.get("name") or "").strip(),
        "歌手": 歌手,
        "专辑": 专辑,
        "时长": int(round(毫秒 / 1000)) if 毫秒 else 0,
        "歌词": 歌词,
        "歌词翻译": 翻译,
        "封面": 封面相对,
        "封面说明": 封面说明,
        "封面外链": 封面址.replace("http://", "https://", 1) if 封面址 else "",
        "能听": 能听,
        "fee": fee,
        # 给后台提示用的一句话
        "提示": (
            "" if 能听 is not False
            else "这首歌要 VIP / 付费才能听，网易云不给播放地址。"
                 "想在本站放，请自己上传一个本地音频文件。"
        ),
    }


# ================================================================ B 站
def _B站号(原样):
    """认纯 BV 号，也认整条视频链接（含 ?p= 分P）。"""
    文 = (原样 or "").strip()
    if not 文:
        raise 拉取失败("先填一个 B 站 BV 号")
    匹配 = re.search(r"(BV[0-9A-Za-z]{10})", 文)
    if not 匹配:
        raise 拉取失败("认不出 BV 号，它应该是 BV 开头共 12 位")
    return 匹配.group(1)


def _秒读法(秒):
    """94 -> '1 分 34 秒'。片长这一栏要给人看，不是给机器用。"""
    秒 = int(秒 or 0)
    if not 秒:
        return ""
    if 秒 < 60:
        return "%d 秒" % 秒
    分, 秒 = divmod(秒, 60)
    if 分 < 60:
        return "%d 分 %d 秒" % (分, 秒) if 秒 else "%d 分钟" % 分
    时, 分 = divmod(分, 60)
    return "%d 小时 %d 分" % (时, 分) if 分 else "%d 小时" % 时


def _下B站封面(地址):
    地址 = (地址 or "").replace("http://", "https://", 1)
    if not 地址:
        return ""
    原图 = _取(地址, _B站头)
    if len(原图) < 2000:
        return ""
    子 = os.path.join(settings.MEDIA_ROOT, "视频封面")
    os.makedirs(子, exist_ok=True)
    文件名 = "拉取-%s.jpg" % re.sub(r"\W+", "", os.path.basename(urllib.parse.urlparse(地址).path))[:60]
    with open(os.path.join(子, 文件名), "wb") as 文件:
        文件.write(原图)
    return "视频封面/" + 文件名


def 拉B站(原样号, 下封面=False):
    """返回 dict，键和视频表单里的字段名对应。

    下封面 语义同 拉网易云：默认只给官方外链（i*.hdslb.com 可直连），
    True 才抓到本地。
    """
    号 = _B站号(原样号)

    内容 = _取("https://api.bilibili.com/x/web-interface/view?bvid=" + 号, _B站头)
    数 = json.loads(内容.decode("utf-8"))
    if 数.get("code") != 0:
        raise 拉取失败("B 站没给这个视频：%s" % (数.get("message") or 数.get("code")))

    d = 数.get("data") or {}
    页们 = d.get("pages") or []
    分P = len(页们) or 1
    秒数 = d.get("duration") or (页们[0].get("duration") if 页们 else 0)

    简介 = (d.get("desc") or "").strip()
    封面相对 = ""
    封面说明 = ""
    if 下封面:
        try:
            封面相对 = _下B站封面(d.get("pic"))
        except 拉取失败 as 错:
            封面说明 = "封面没下下来（%s），可以直接用外链或自己传一张" % 错

    return {
        "来源": "B站",
        "B站号": 号,
        "标题": (d.get("title") or "").strip(),
        "作者": ((d.get("owner") or {}).get("name") or "").strip(),
        "原页": "https://www.bilibili.com/video/" + 号,
        "封面": 封面相对,
        "封面说明": 封面说明,
        "封面外链": (d.get("pic") or "").replace("http://", "https://", 1),
        "片长": _秒读法(秒数),
        "秒数": int(秒数 or 0),
        # 简介当「我的感慨」的初稿：很多人建条目时这段是空的心想回头补，
        # 给个现成的开头比空白框好用（后台还能改）
        "推荐语": 简介,
        "一句话": 简介.splitlines()[0][:120] if 简介 else "",
        "分P": 分P,
        "提示": ("这是一部 %d 个分P的视频，本站只放第一P（%s）"
                 % (分P, (页们[0].get("part") or "")[:30]) if 分P > 1 else ""),
    }