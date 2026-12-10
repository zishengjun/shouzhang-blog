# -*- coding: utf-8 -*-
"""「折折的滑雪手账」的排行榜接口。

游戏本体是个纯前端单页（装在 上传/空间应用/滑雪手账/入口.html，iframe 里跑），
所有画雪、算分都在浏览器里。这里只补它做不到的那一半：

    GET  /空间/滑雪/排行/    —— 榜单（谁最高、我第几、最近谁上榜了）
    POST /空间/滑雪/排行/    —— 交一局成绩

为什么整块放进 Django、而不是在 HTML 里塞一个后端：
    iframe 是**同源**的（地址落在本站 /上传/空间应用/... 下），
    所以它带着本站的登录 cookie，Django 这边 Session 一读就知道是谁。
    换成本站之外的一个页面，就认不出人了，榜单也就没有意义。

关于「分数能不能信」的边界，想清楚了才这么写：
    所有防作弊都在浏览器里跑，前端 JS 想改什么都能改 —— 这是这一档
    （纯前端游戏 + 服务端记分）的固有上限，不假装能拦住。
    这里能做的、也确实做了的：
        · 必须是登录账号（匿名交的不收，也不进榜）
        · 一局只能交一次（每次开局发一张带 nonce 的票，核销即作废，
          重放同一张票会被拒 —— 挡的是「一局刷一千条同分」）
        · 数值有上限和自洽检查（距离 > 分数这种明显编的直接拒）
        · 同 IP 每分钟最多交 12 局（正常玩根本到不了）
    真要做到「服务器重算」就得把物理引擎整段搬到 Python 里，
    那是另一个量级的工程，等有人真靠改分霸榜了再说。

限流为什么按「提交」而不是按人：正常玩家连着开局会连交，
按人限得太死会误伤；按 IP 限才挡得住同一台机器开一堆小号。
"""
import json
from datetime import datetime, timedelta
from urllib.parse import quote
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.db.models import Max
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from . import 限流
from .models import 滑雪成绩

# ---------------------------------------------------------------- 参数
榜单条数 = 20                 # 页面上显示前多少名
最近上榜条数 = 8              # 右侧那列「最近上榜」
提交上限, 提交窗口 = 12, 60   # 同一 IP 每分钟最多交 12 局
票有效期 = timedelta(minutes=30)   # 一局开出来 30 分钟内不交就作废

# 数值上限：照着游戏实际能跑出来的量级定，留了很宽的余量。
# 距离 1 米 / 秒左右地涨，一局十分钟也就 600 米上下，20000 足够宽松了。
最大分数 = 2_000_000
最大距离 = 20_000
最大贴纸 = 100_000
最大空翻 = 999
最大页码 = 9_999

# 分数相对距离的上限倍率。
#
# 游戏里 分数 = 距离米 + 奖励，奖励来自空翻/坐骑/首领这些加分事件，
# 每次加 10~300 再乘 倍率（1 + 0.2×坐骑数 + 0.1×融合数 + 最多 0.5 的连击加成）。
# 实测一局里奖励大约是同距离的 1~8 倍，极端堆坐骑也就十几倍。
# 这里放到 30 倍：正常玩绝无可能碰到，而「距离 5 米、分数 999999」这种
# 一眼编的会当场被挡下 —— 这是纯前端游戏能拿到的最实在的一道校验。
最大分数距离比 = 30


def _整数(值, 上限):
    """从 JSON 里取一个非负整数。不合法返回 None（调用方当 400 处理）。

    bool 要单独挡：Python 里 True 是 int 的子类，不挡的话
    {"分数": true} 会被变成 1 分收下（这种破事真发生过）。
    """
    if isinstance(值, bool) or not isinstance(值, (int, float)):
        return None
    if 值 != 值 or 值 < 0 or 值 > 上限:     # 值 != 值 是 NaN 的判法
        return None
    return int(值)


def _票桶(用户编号):
    return "滑雪开局:%s" % 用户编号


def 发票(请求):
    """给前端发一张「这一局准交一次」的票，塞进缓存里，核销即删。"""
    票 = uuid4().hex
    cache.set(_票桶(请求.user.pk) + ":" + 票, True, int(票有效期.total_seconds()))
    return 票


def 核销票(请求, 票):
    """票对得上就删掉并返回 True。删成功才算数 —— 同一张票交不了第二回。"""
    if not isinstance(票, str) or not (8 <= len(票) <= 64):
        return False
    return bool(cache.delete(_票桶(请求.user.pk) + ":" + 票))


def 我的名次(用户):
    """这个人在榜上的位置：按「他的最高分」算，返回 (名次, 最高分, 是否进过榜)。

    名次口径 = 分数比他高的人有几行（按人不是按局：一个人玩一百局也只占一个名次），
    所以第一名是 1，没交过就是 0。
    """
    if not 用户 or not 用户.is_authenticated:
        return 0, 0, False
    最好 = 滑雪成绩.objects.filter(用户=用户).order_by("-分数", "提交时间").first()
    if 最好 is None:
        return 0, 0, False
    # 严格大于、按人去重：比自己高「最高的那一局」的人有几个
    更高的人 = (滑雪成绩.objects
              .filter(分数__gt=最好.分数)
              .values("用户_id").distinct().count())
    return 更高的人 + 1, 最好.分数, True


def 榜单数据(用户=None):
    """前 N 名 + 最近上榜。按人汇总，每人取自己的最高分那一局。"""
    # 每人最高分那一局的 id：光用 values + annotate(Max) 拿不到「那一局的其它字段」，
    # 所以先算出每人最高分，再把 id 捞回来。
    每人最高 = (滑雪成绩.objects
             .values("用户_id")
             .annotate(最好分=Max("分数"))
             .order_by("-最好分")[:榜单条数])
    想要 = [(行["用户_id"], 行["最好分"]) for 行 in 每人最高]
    if not 想要:
        return [], []

    # 一次查回来，再在内存里按分数挑「那一局」（同分取交得早的，和排序口径一致）
    行们 = (滑雪成绩.objects
            .filter(用户_id__in=[编号 for 编号, _ in 想要])
            .select_related("用户")
            .order_by("提交时间"))
    每人一局 = {}
    for 行 in 行们:
        已有的 = 每人一局.get(行.用户_id)
        if 已有的 is None or 行.分数 > 已有的.分数 or (
                行.分数 == 已有的.分数 and 行.提交时间 < 已有的.提交时间):
            每人一局[行.用户_id] = 行

    自己的编号 = 用户.pk if (用户 and 用户.is_authenticated) else None
    榜 = []
    for 名次, (编号, _) in enumerate(想要, start=1):
        行 = 每人一局.get(编号)
        if 行 is None:
            continue
        榜.append({
            "名次": 名次,
            "昵称": 行.用户.username,
            "分数": 行.分数,
            "距离": 行.距离,
            "贴纸": 行.贴纸,
            "最佳空翻": 行.最佳空翻,
            "自己": 编号 == 自己的编号,
            "提交时间": 行.提交时间.isoformat(),
        })

    最近 = []
    for 行 in (滑雪成绩.objects.select_related("用户")
            .order_by("-提交时间")[:最近上榜条数]):
        最近.append({
            "昵称": 行.用户.username,
            "分数": 行.分数,
            "距离": 行.距离,
            "自己": 行.用户_id == 自己的编号,
            "提交时间": 行.提交时间.isoformat(),
        })
    return 榜, 最近


def _相对时间(时点):
    """「3 分钟前」这种。时间都在本站，不用太讲究，分三档够了。"""
    差 = timezone.now() - 时点
    秒 = int(差.total_seconds())
    if 秒 < 60:
        return "刚刚"
    if 秒 < 3600:
        return "%d 分钟前" % (秒 // 60)
    if 秒 < 86400:
        return "%d 小时前" % (秒 // 3600)
    return "%d 天前" % (秒 // 86400)


def _给人看的最近(最近):
    for 项 in 最近:
        try:
            项["多久前"] = _相对时间(datetime.fromisoformat(项["提交时间"]))
        except (ValueError, TypeError):
            项["多久前"] = ""
    return 最近


@require_http_methods(["GET", "POST"])
@ensure_csrf_cookie
def 滑雪排行(请求):
    """GET 取榜单（顺带给未登录的人一个登录地址）；POST 交一局成绩。

    ensure_csrf_cookie：这一页是给 iframe 里的脚本用的，它第一次来多半是 GET，
    得让 Django 当场把 csrftoken cookie 种下去，POST 才带得上。
    """
    if not 请求.user.is_authenticated:
        # 登录完直接送回游戏页（不是空间首页）：人是从排行榜那张纸点进去的，
        # 登回来就该接着玩，少点一次。
        # 下一步 的值里有中文和查询串，按 URL 参数编码一遍再拼，否则登录页那边
        # 切开来的地址是断的（?v=1 会被当成 下一步 自己的参数）。
        游戏地址 = "%s空间应用/滑雪手账/入口.html" % settings.MEDIA_URL
        登录地址 = reverse("登录") + "?下一步=" + quote(游戏地址, safe="/")
        # 为什么是 200 不是 401：这个接口唯一的调用方是游戏页里的 fetch，
        # 而浏览器会在控制台把任何 4xx 记成红色错误 —— 满屏红字会让人以为
        # 页面坏了，其实只是「还没登录」这个正常状态。用 JSON 里的 未登录 说明，
        # 状态码留 200。POST（交成绩）那条仍然回 401，因为那是真被拒了。
        return JsonResponse({
            "ok": False,
            "未登录": True,
            "去": 登录地址,
            "说": "登录以后成绩才会计进排行榜",
        })

    if 请求.method == "GET":
        榜, 最近 = 榜单数据(请求.user)
        名次, 最高的分, 有过 = 我的名次(请求.user)
        return JsonResponse({
            "ok": True,
            "榜单": 榜,
            "最近": _给人看的最近(最近),
            "我": {"昵称": 请求.user.username, "名次": 名次,
                   "最高分": 最高的分, "榜上有名": 有过},
            "票": 发票(请求),
        })

    # ---------------- POST：交一局
    能, 等 = 限流.还能试吗("滑雪提交", 请求, 提交上限, 提交窗口)
    if not 能:
        return JsonResponse({"ok": False, "说": "交得太快了，歇 %d 秒再来。" % 等}, status=429)

    try:
        数据 = json.loads(请求.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "说": "这不是合法的一局成绩。"}, status=400)
    if not isinstance(数据, dict):
        return JsonResponse({"ok": False, "说": "这不是合法的一局成绩。"}, status=400)

    分数 = _整数(数据.get("分数"), 最大分数)
    距离 = _整数(数据.get("距离"), 最大距离)
    贴纸 = _整数(数据.get("贴纸"), 最大贴纸)
    最佳空翻 = _整数(数据.get("最佳空翻"), 最大空翻)
    页码 = _整数(数据.get("页码"), 最大页码) or 1
    if None in (分数, 距离, 贴纸, 最佳空翻):
        return JsonResponse({"ok": False, "说": "成绩数值不对。"}, status=400)

    # 自洽检查一：分数 = 距离 + 奖励，奖励不可能为负，所以分数一定 >= 距离。
    # 这条挡掉「分数比距离还小」这种算错了的。
    if 分数 < 距离:
        return JsonResponse({"ok": False, "说": "分数和距离对不上。"}, status=400)

    # 自洽检查二：分数不能比距离离谱地大（见 最大分数距离比 的注释）。
    # 距离为 0 的局（刚开局就摔了）分数也该是个位数，按 1 米兜底免得除零。
    if 分数 > max(距离, 1) * 最大分数距离比:
        return JsonResponse({
            "ok": False,
            "说": "这局分数和距离差得太远，不像真滑出来的。",
        }, status=400)

    if not 核销票(请求, 数据.get("票")):
        return JsonResponse({
            "ok": False,
            "说": "这一局的票已经用过了（刷新页面或重开一局再交）。",
        }, status=409)

    限流.数一下("滑雪提交", 请求, 提交上限, 提交窗口)
    行 = 滑雪成绩.objects.create(
        用户=请求.user, 分数=分数, 距离=距离, 贴纸=贴纸,
        最佳空翻=最佳空翻, 页码=页码,
    )

    # 这一局是不是他本人的新纪录？按提交前的历史算（刚建的这行要排除掉）
    旧最好 = (滑雪成绩.objects.filter(用户=请求.user)
           .exclude(pk=行.pk).order_by("-分数").values_list("分数", flat=True).first())
    新纪录 = 旧最好 is None or 分数 > 旧最好

    名次, 最高的分, _ = 我的名次(请求.user)
    榜, 最近 = 榜单数据(请求.user)
    return JsonResponse({
        "ok": True,
        "新纪录": 新纪录,
        "上次最高": 旧最好 or 0,
        "我": {"昵称": 请求.user.username, "名次": 名次,
               "最高分": 最高的分, "榜上有名": True},
        "榜单": 榜,
        "最近": _给人看的最近(最近),
        # 下一局的票当场就发：前端收完结算页可以直接开始下一局，不用再等一次 GET
        "票": 发票(请求),
    })