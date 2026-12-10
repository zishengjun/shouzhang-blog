# -*- coding: utf-8 -*-
"""B 站高清取流（放映室用）

为什么单独一个文件：这块和别处不一样 —— 它要去 B 站取第三方视频流，
规则、参数、过期时间都是 B 站定的，单独放一处好维护，也免得污染 views.py。

===== 它解决什么 =====
B 站官方嵌入播放器（player.bilibili.com）在不登录时只给 480P。
但 playurl 接口加一个 **try_look=1**（「未登录也试试看高清」），
就会返回真实的 1080P 轨道 —— 实测 1920×1080、码率 1.68Mbps，能取到流。

===== DASH 有个麻烦 =====
B 站高清是 DASH 格式：**画面和声音是两个文件**，直接丢给 <video> 只有一边。
所以前端要用 MSE（MediaSource）把两条轨拼起来，而那要求同源 ——
于是这里做两件事：
  1. /视频/取流/<BV号>/  → 返回 {视频: 本站代理地址, 音频: 本站代理地址, ...}
  2. /视频/代理/?u=真实地址 → 同源转发，支持 Range（拖进度条要靠它）

===== 链接会过期 =====
B 站给的流地址带 deadline，大约 2 小时。所以**不缓存死**，每次取流都现要。
前端每次开映调一次取流接口就行，代价很小。

===== 边界 =====
· 只用 try_look（B 站自己给未登录访客的口子），不碰用户账号、不要 SESSDATA
· 只代理 bilibili 系的地址（见 _可代理），不做通用代理被人当跳板用
· 取流失败时前端会回落到官方 iframe，不会白屏
"""
import json
import urllib.parse
import urllib.request

from django.http import HttpResponse, JsonResponse, StreamingHttpResponse

# B 站接口的请求头。
#
# UA 为什么是 curl 而不是浏览器：
#   2026-12-10 迁到海外机房后发现，B 站风控对「浏览器 UA + 机房 IP」直接回
#   HTTP 412 Precondition Failed（连 /x/web-interface/view 这种普通接口都挡），
#   而 curl 的 UA 能正常拿到 code 0、1080P 的 dash 轨。
#   实测对照（同一台机器、同一个视频，只改 UA）：
#       Chrome UA        → 412
#       curl UA          → 200 + 完整 dash
#       不带 UA          → 412
#   Referer 反过来无所谓（只带 Referer、不带 UA 时走的是 urllib 默认 UA，也 412；
#   所以关键在 UA 这一项）。
#   换回国内机器或者哪天 B 站放宽了，把 UA 改回浏览器那句即可 —— 这里只有这一处。
_B站头 = {
    "User-Agent": "curl/8.5.0",
    "Referer": "https://www.bilibili.com/",
}

# 只允许代理这些域名下的地址：防止本接口被人当成开放代理
_可代理域 = (
    ".bilivideo.com",
    ".bilivideo.cn",
    ".hdslb.com",
    ".bilibili.com",
)

_BV长度 = 12


def _取json(址, 超时=15):
    with urllib.request.urlopen(urllib.request.Request(址, headers=_B站头), timeout=超时) as 回:
        return json.loads(回.read().decode("utf-8"))


def 取视频流(请求, 号):
    """给放映室用：拿一部 B 站视频的画面轨 + 声音轨。

    返回里有**两套地址**，前端按「有没有装扩展」自己挑：
      · 画面 / 声音        本站代理地址（要经过服务器中转）
      · 画面直连 / 声音直连  B 站原始地址（浏览器自己拉，服务器零流量）

    画质可以由请求参数 清 指定（1080 / 720 / 480 …），默认 1080。
    没指定的档位就在 档们 里按「离目标最近且不更高」挑一档。
    """
    try:
        包 = _要流地址((号 or "").strip(), 请求.GET.get("清"))
    except ValueError as 错:
        return JsonResponse({"错": str(错)}, status=400)
    except Exception as 错:
        return JsonResponse({"错": str(错)}, status=502)

    # 顺手把分片表算出来给前端：MSE 只能吃完整分片（见 _解析sidx 的说明）。
    # 算不出来不算错 —— 前端会退回「整段下载」那条老路。
    for 键 in ("画面", "声音"):
        原 = 包.get(键) or ""
        if not 原:
            包[键 + "片"] = []
            continue
        try:
            址 = urllib.parse.unquote(原.split("u=", 1)[1])
            总 = _要总长(址)
            包[键 + "总长"] = 总
            包[键 + "片"] = _扫分片(址, 总)
        except Exception as 错:
            包[键 + "片"] = []
            包[键 + "片错"] = str(错)

    return JsonResponse(包)


def _要流地址(号, 想要清=None):
    """要一部片的播放地址（核心逻辑，取视频流 和 分片表 都用它）。

    参数 想要清 —— 想要的竖屏高度（1080 / 720 / 480…），空 = 取最高（1080）。
    """
    if not (号.startswith("BV") and len(号) == _BV长度):
        raise ValueError("BV 号不对")

    # 先要 cid：playurl 必须带
    看 = _取json("https://api.bilibili.com/x/web-interface/view?bvid=" + 号)
    if 看.get("code") != 0:
        raise RuntimeError("B 站没给这个视频：%s" % 看.get("message"))

    页们 = 看["data"].get("pages") or []
    if not 页们:
        raise RuntimeError("这个视频没有分P")
    cid = 页们[0]["cid"]

    # try_look=1 是拿到高清的关键；qn=120 要最高，B 站按能力给
    参 = urllib.parse.urlencode({
        "bvid": 号, "cid": cid, "qn": 120, "fnval": 16, "fourk": 1, "try_look": 1,
    })
    播 = _取json("https://api.bilibili.com/x/player/playurl?" + 参)
    if 播.get("code") != 0:
        raise RuntimeError("B 站拒绝取流：%s" % 播.get("message"))

    数 = 播["data"]
    轨组 = 数.get("dash") or {}
    视们 = 轨组.get("video") or []
    音们 = 轨组.get("audio") or []
    if not 视们:
        raise RuntimeError("这个视频没有可取的画面轨")

    # ===== 选哪条轨 =====
    # 第一步：**只留浏览器一定能解的 H.264（avc1 = codecid 7）**。
    # 为什么不能简单取「码率最高那条」：B 站同一分辨率会给好几条编码 ——
    #   hev1(H.265) / avc1(H.264) / av01(AV1)
    # 其中 H.265 码率最低、体积最小，B 站常把它排前面；
    # 但很多浏览器（尤其 Windows 上的 Chrome/Edge，没装 HEVC 扩展时）
    # MSE 根本不支持 hev1，appendBuffer 直接报错（实测踩过两次）。
    # 万一某个视频没有 H.264 轨，才退回全部轨里挑。
    _编 = 7   # codecid: 7=avc1(H.264), 12=hev1(H.265), 13=av01(AV1)
    可选 = [v for v in 视们 if v.get("codecid") == _编] or 视们

    # 第二步：按「想要的高度」挑。没指定就取最高。
    # 同高度可能有多条（码率不同），取码率最大的那条，画质更稳。
    想 = None
    try:
        if 想要清:
            想 = int(str(想要清).rstrip("Pp"))
    except (TypeError, ValueError):
        想 = None

    if 想:
        # 「不超过想要的」里取最高的一档 —— 用户点 720 就绝不给 1080
        # （不然在白名单宽的网络上照样吃满带宽，等于选了个寂寞）
        合适的 = [v for v in 可选 if (v.get("height") or 0) <= 想]
        if not 合适的:
            # 这片本身最高就低于要求（比如原生只有 480），那就给最高的那条
            合适的 = 可选
        视 = max(合适的, key=lambda v: (v.get("height") or 0, v.get("bandwidth") or 0))
    else:
        视 = max(可选, key=lambda v: (v.get("height") or 0, v.get("bandwidth") or 0))

    音 = max(音们, key=lambda a: (a.get("bandwidth") or 0)) if 音们 else None

    视址 = 视.get("baseUrl") or 视.get("base_url") or ""
    音址 = (音.get("baseUrl") or 音.get("base_url") or "") if 音 else ""

    # ===== 这片到底有哪些档可以选 =====
    # 按高度去重（同一高度有多条码率，意义一样），从高到低排。
    # 只列 H.264 那几条 —— 别的编码前端 MSE 解不了，列出来是给人挖坑。
    档们 = sorted({v.get("height") or 0 for v in 可选}, reverse=True)
    档们 = [h for h in 档们 if h]

    return {
        "标题": 看["data"].get("title", ""),
        "画面": 代理地址(视址),
        "声音": 代理地址(音址) if 音 else "",
        # ===== 直连地址（给装了浏览器扩展的用户用）=====
        # 装了「梦夏手账」扩展的浏览器，能把这些地址自己拉下来 —— 数据完全走
        # 用户自己的网络，本站服务器一个字节都不用中转。
        # 没装扩展的浏览器拿这些地址会被 B 站 403（防盗链），所以那边一律走官方 iframe。
        "画面直连": 视址,
        "声音直连": 音址,
        "宽": 视.get("width"),
        "高": 视.get("height"),
        # 告诉前端这条轨是什么编码，前端好写对 MSE 的 codec 串
        "编码": {7: "avc1", 12: "hev1", 13: "av01"}.get(视.get("codecid"), "avc1"),
        "清晰": _画质名(视.get("height")),
        # 可供选择的档位（高 → 低），前端据此画画质菜单
        "档们": 档们,
        "分P": [{"cid": p["cid"], "标题": p.get("part", "")} for p in 页们],
    }


def _画质名(高):
    if not 高:
        return ""
    if 高 >= 1080:
        return "%dP" % 高
    return "%dP" % 高


def _可代理(址):
    """只放行 B 站的视频/图片域名，别的一律拒绝。"""
    try:
        解 = urllib.parse.urlparse(址)
    except Exception:
        return False
    主机 = (解.hostname or "").lower()
    if not 主机:
        return False
    return any(主机.endswith(域.lstrip(".")) for 域 in _可代理域)


def 代理流(请求):
    """同源转发 B 站的流。

    ===== 为什么不用 HTTP Range 头 =====
    本地测得好好的，线上却完全失效：请求带 Range: bytes=0-2047，
    回来的却是 200 + 整个 19.8MB，Content-Range 也没有（实测）。
    原因是线上前面挂了 nginx，请求头在那个环节被吃掉 / 没转给 Django。
    表现就是「每个分片请求都拖回整个文件」→ 400 个分片 = 灾难,
    前端 15 秒超时 → 回落到官方 iframe → 用户看到 360P。

    所以范围改成走**查询参数**（?起=&止=），不依赖中间层是否转发 Range 头。
    兼容三种写法，优先级从高到低：
      1. ?起=123&止=456      ← 前端现在用这个，最可靠
      2. Range 头            ← 本地 / 直连时还能用
      3. 都不给              ← 整段下发
    """
    原址 = (请求.GET.get("u") or "").strip()
    if not 原址 or not _可代理(原址):
        return HttpResponse("不允许的地址", status=403)

    起 = (请求.GET.get("起") or "").strip()
    止 = (请求.GET.get("止") or "").strip()

    头 = dict(_B站头)
    段 = ""
    if 起.isdigit() and 止.isdigit():
        段 = "bytes=%s-%s" % (起, 止)
    else:
        # 查询参数没给，再看看有没有 Range 头（本地直连 / 别的代理会转发）
        原始 = 请求.META.get("HTTP_RANGE")
        if 原始:
            段 = 原始
    if 段:
        头["Range"] = 段

    try:
        回 = urllib.request.urlopen(urllib.request.Request(原址, headers=头), timeout=30)
    except Exception as 错:
        return HttpResponse("取流失败：%s" % 错, status=502)

    def 边读边发():
        try:
            while True:
                块 = 回.read(64 * 1024)
                if not 块:
                    break
                yield 块
        finally:
            回.close()

    响应 = StreamingHttpResponse(
        边读边发(),
        status=回.status,
        content_type=回.headers.get("Content-Type") or "application/octet-stream",
    )
    for 键 in ("Content-Range", "Content-Length"):
        if 回.headers.get(键):
            响应[键] = 回.headers[键]
    响应["Accept-Ranges"] = "bytes"
    响应["Cache-Control"] = "no-store"
    return 响应


def 分片表(请求):
    """把一部片的视频轨切成「MSE 能整段吃下去」的分片清单。

    ===== 为什么需要这个接口 =====
    B 站的高清是分片 MP4（fMP4）：ftyp + moov + sidx + [moof + mdat] × N。
    MSE 的 appendBuffer 必须拿到**完整的分片**（moof 头 + 它对应的 mdat），
    按固定字节数（比如 1MB）硬切会把 moof 和 mdat 切散，
    浏览器报 "Failed to execute appendBuffer"（实测踩过）。

    所以这里先把整个文件扫一遍，找出每个 moof 的偏移，
    再按「上一段结束 ~ 这一段结束」划出分片，前端照单取就不会碎。

    返回：
      {总长, 片们: [{起, 止}], 清晰, 宽, 高}
    分片一般 120~170KB，一条 33 分钟的视频三百多条 —— 数组不大，一次给完。
    """
    号 = (请求.GET.get("号") or "").strip()
    轨 = (请求.GET.get("轨") or "画面").strip()
    if not (号.startswith("BV") and len(号) == _BV长度):
        return JsonResponse({"错": "BV 号不对"}, status=400)

    try:
        包 = _要流地址(号)
    except Exception as 错:
        return JsonResponse({"错": str(错)}, status=502)

    原址 = 包.get("画面" if 轨 != "声音" else "声音")
    if not 原址:
        return JsonResponse({"错": "没有这条轨"}, status=404)

    try:
        总长 = _问总长(原址)
    except Exception as 错:
        return JsonResponse({"错": "问总长失败：%s" % 错}, status=502)

    try:
        片们 = _扫分片(原址, 总长)
    except Exception as 错:
        return JsonResponse({"错": "扫分片失败：%s" % 错}, status=502)

    return JsonResponse({
        "轨": 轨,
        "总长": 总长,
        "片们": 片们,
        "清晰": 包.get("清晰", ""),
        "宽": 包.get("宽"),
        "高": 包.get("高"),
        "地址": 代理地址(原址),
    })


def 代理地址(原址):
    return "/视频/代理/?u=" + urllib.parse.quote(原址, safe="")


def _要总长(址):
    """问一下这条流总共多少字节（Range: 0-0 的 Content-Range 末尾就是总长）。"""
    头 = dict(_B站头)
    头["Range"] = "bytes=0-0"
    with urllib.request.urlopen(urllib.request.Request(址, headers=头), timeout=20) as 回:
        段 = 回.headers.get("Content-Range") or ""
    总 = 段.split("/")[-1].strip()
    if not 总.isdigit():
        raise ValueError("拿不到总长（Content-Range=%r）" % 段)
    return int(总)


def _扫分片(址, 总长, 最多取=8 * 1024 * 1024, 分块=1024 * 1024):
    """把一条流切成「MSE 能整段吃、又足够小」的分片。

    ===== 分片要多细 =====
    太粗：线上实测 sidx 一条 800KB~1MB，下载 1~2.8 秒，8 片就是 14 秒，
          播到后面缓冲跟不上就卡。
    太细：每片都要一次 HTTP 往返，400 片就是 400 次，反而更慢
          （实测为了细化去抓 60 个段，接口耗时从 0.9s 涨到 13.4s）。

    折中：**按 sidx 的原生条目分片**，一条一片。
    一条通常正好是一秒的画面，下载快、追加快，
    前端还能连播时提前预取。这也是 B 站自己播放器的分块粒度。

    ===== 关键：初始化段 =====
    第一次 appendBuffer 必须带 ftyp+moov，否则浏览器解析不了。
    它在第一个媒体分片之前，单独作为一片放最前面。
    """
    头 = dict(_B站头)
    头["Range"] = "bytes=0-%d" % (分块 - 1)
    with urllib.request.urlopen(urllib.request.Request(址, headers=头), timeout=30) as 回:
        头段 = 回.read()

    片们 = _解析sidx(头段)
    if not 片们:
        片们 = _按moof扫(址, 总长, 最多取)

    if 片们 and 片们[0]["起"] > 0:
        片们.insert(0, {"起": 0, "止": 片们[0]["起"] - 1})
    return 片们[:5000]


def _解析sidx(数据):
    """从 sidx box 里取出每个分片的大小，累加成 [起, 止] 区间。

    sidx 结构（ISO BMFF）：
      4 字节长度 + 'sidx' + version/flags(4) + reference_ID(4) + timescale(4)
      version 0: earliest_presentation_time(4) + first_offset(4)
      version 1: earliest_presentation_time(8) + first_offset(8)
      然后 reserved(2) + reference_count(2)
      reference_count 个 12 字节：reference_type(1bit)+size(31bit) + duration(4) + SAP(4)
    """
    位 = 数据.find(b"sidx")
    if 位 < 0:
        return []
    位 -= 4                      # 回到 box 长度字段
    长 = int.from_bytes(数据[位:位 + 4], "big")
    盒 = 数据[位:位 + 长]
    if len(盒) < 长:
        return []

    ver = 盒[8]
    基 = 12 + 4 + 4          # 长度(4)+类型(4)+ver/flags(4)+reference_ID(4)+timescale(4)
    基 += (8 if ver == 1 else 4) + (8 if ver == 1 else 4)
    # reserved(2) + reference_count(2)
    if 基 + 4 > len(盒):
        return []
    条数 = int.from_bytes(盒[基 + 2:基 + 4], "big")
    基 += 4

    # 第一条分片之前还有 ftyp+moov+sidx 本身，first_offset 是相对 sidx 结束的偏移
    首偏 = int.from_bytes(
        盒[12 + 4 + 4 + (8 if ver == 1 else 4):12 + 4 + 4 + (8 if ver == 1 else 4) * 2], "big")
    起 = 位 + 长 + 首偏

    片们 = []
    for i in range(条数):
        处 = 基 + i * 12
        if 处 + 12 > len(盒):
            break
        引用 = int.from_bytes(盒[处:处 + 4], "big")
        大 = 引用 & 0x7FFFFFFF
        if 引用 >> 31:      # 引用了别的 sidx，不是媒体分片
            continue
        片们.append({"起": 起, "止": 起 + 大 - 1})
        起 += 大

    # 关键：MSE 第一次 appendBuffer 必须带初始化段（ftyp + moov）。
    # 第一个媒体分片是从 sidx 之后开始的（实测 5803），前面那 5.8KB 是
    # ftyp + moov + sidx；少了它浏览器不知道画面是什么编码，
    # 直接报 "Failed to execute 'appendBuffer'"（踩过两次）。
    # 所以把「文件开头 ~ 第一片之前」单独作为一片放到最前面。
    if 片们 and 片们[0]["起"] > 0:
        片们.insert(0, {"起": 0, "止": 片们[0]["起"] - 1})

    return 片们


def _按moof扫(址, 总长, 最多取):
    """没有 sidx 时的兜底：把前面若干 MB 抓下来，按 moof 切。"""
    头 = dict(_B站头)
    读 = min(总长, 最多取)
    头["Range"] = "bytes=0-%d" % (读 - 1)
    with urllib.request.urlopen(urllib.request.Request(址, headers=头), timeout=60) as 回:
        数据 = 回.read()

    偏们 = []
    位 = 0
    while True:
        位 = 数据.find(b"moof", 位)
        if 位 < 0:
            break
        偏们.append(位 - 4)
        位 += 4
    if not 偏们:
        # 一个 moof 都没有：当成普通 MP4，整段算一片
        return [{"起": 0, "止": 总长 - 1}]

    片们 = []
    for i, 起 in enumerate(偏们):
        止 = (偏们[i + 1] - 1) if i + 1 < len(偏们) else 读 - 1
        片们.append({"起": 起, "止": 止})
    # 最后一片接到底
    if 片们 and 偏们:
        片们[-1]["止"] = 总长 - 1
    return 片们
