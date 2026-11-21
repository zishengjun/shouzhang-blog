# -*- coding: utf-8 -*-
"""给 AI 用的写作接口（/api/...）。

为什么单开一套而不用 /写/ 里的那几条路由：
    /写/ 的每条路都是给浏览器表单用的，靠登录态 + CSRF + session，
    外部程序（我、Codex、WorkBuddy 之类）拿着它没法用。这里换成
    一个静态令牌（配置.py 的 写作令牌），请求头带 X-Write-Token 就行，
    不需要 cookie，也不需要 CSRF。

安全边界（重要）：
    · 开「写内容 + 读内容 + 改自己写的内容」：
      文章、分类、歌曲、歌单、心情分组、视频、片单分组、
      安利（收藏/友链）、安利分类、标签、留言、上传图片/音频/附件
    · **不开删文章、改设置、改密码、授权用户、看后台统计** ——
      令牌能往里加东西、改内容字段，但动不了站点结构和账号
    · 删除只开「留言」这一种（垃圾留言要能清），内容类的删走后台
    · 安利接口能读能写「私藏」条目 —— 令牌本来就是站长自己的，
      和后台等价；但返回里永远带 隐藏 标记，调用方自己决定给谁看
    · 令牌为空时整套接口关闭（返回 503），而不是「空令牌也能进」
    · 所有写操作都留痕：返回里带 id 和前台地址，方便核对

编辑协议（统一）：
    POST 同一个地址，体里带 id（或 别名/名字 等定位键）= 改那条；
    不带 = 新建。只改传了的字段，没传的保持原样。
"""
import json
import os

import 配置 as 本机配置
from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import 分类, 推荐视频, 歌曲, 留言, 文章, 标签
from .models import 歌单, 心情分组, 片单分组, 安利分类, 友链


# ================================================================ 鉴权
def _令牌():
    return (getattr(本机配置, "写作令牌", "") or "").strip()


# 令牌用哪个请求头带。
# 为什么不是中文头名：HTTP 头名只能是 ASCII（RFC 7230），
# 中文头名连 requests / urllib 都发不出去（会 UnicodeEncodeError）。
# 这是协议限制，不是命名偏好 —— 所以这一个名字必须用英文。
令牌头 = "X-Write-Token"


def _管用吗(请求):
    """请求头里的令牌对不对。返回 (行不行, 说明)。"""
    应给 = _令牌()
    if not 应给:
        return False, "写作接口没开：配置.py 里的 写作令牌 是空的。"
    给 = (请求.headers.get(令牌头) or "").strip()
    if not 给:
        return False, "缺少请求头 %s。" % 令牌头
    # 用 hmac 比较，别用 == —— 免得被时序攻击一位位试出来。
    # 必须按字节比：compare_digest 不接受含非 ASCII 的 str（中文令牌会直接报错）
    import hmac

    if not hmac.compare_digest(给.encode("utf-8"), 应给.encode("utf-8")):
        return False, "令牌不对。"
    return True, ""


def _要令牌(视图):
    """包一层鉴权。不通过就返回 401/503，不进业务代码。"""

    def 包装(请求, *参数, **关键字):
        行, 说明 = _管用吗(请求)
        if not 行:
            return JsonResponse(
                {"ok": False, "错误": 说明},
                status=503 if "没开" in 说明 else 401,
            )
        return 视图(请求, *参数, **关键字)

    包装.__name__ = 视图.__name__
    return 包装


def _读体(请求):
    """把请求体读成字典。既收 JSON，也收表单，方便各种客户端。"""
    if 请求.content_type and "json" in 请求.content_type:
        try:
            return json.loads(请求.body.decode("utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
    return 请求.POST.dict()


def _错(说明, 状态=400, **额外):
    return JsonResponse(dict({"ok": False, "错误": 说明}, **额外), status=状态)


def _好(**内容):
    return JsonResponse(dict({"ok": True}, **内容))


def _真值(值):
    """把 JSON / 表单里的布尔写法统一认出来。
    表单传来的都是字符串："false"/"0"/"否" 不能当成 True（bool("false") 是 True，踩过）。"""
    if isinstance(值, str):
        return 值.strip().lower() not in ("", "0", "false", "否", "off", "no")
    return bool(值)


def _整数(值, 默认=0):
    try:
        return int(值)
    except (TypeError, ValueError):
        return 默认


def _取几条(请求, 默认=20, 上限=100):
    return max(1, min(_整数(请求.GET.get("limit"), 默认), 上限))


def _按号找(模型, 标识, 名字段=None):
    """按 id 或名字找一条。返回 (对象 or None)。
    标识可以是数字 id、名字（名字段给了才认）。"""
    文 = str(标识 or "").strip()
    if not 文:
        return None
    if 文.isdigit():
        找 = 模型.objects.filter(pk=int(文)).first()
        if 找:
            return 找
    if 名字段:
        return 模型.objects.filter(**{名字段: 文}).first()
    return None


def _找或建分组(模型, 写法):
    """歌单 / 心情分组 / 片单分组 / 安利分类 通用：按名字或 id 找，没有就建。
    返回 (对象 or None, 错误说明)。空串 = 不归类，返回 (None, "")。"""
    文 = str(写法 or "").strip()
    if not 文:
        return None, ""
    找 = _按号找(模型, 文, "名字")
    if 找:
        return 找, ""
    if 文.isdigit():
        return None, "没有 id=%s 的分组；想新建就别用纯数字当名字。" % 文
    尾 = 模型.objects.order_by("-排序").values_list("排序", flat=True).first() or 0
    找 = 模型.objects.create(名字=文[:20] if 模型 is not 歌单 else 文[:60], 排序=尾 + 1)
    return 找, ""


def _文件在(子目录, 文件名):
    return os.path.exists(os.path.join(settings.MEDIA_ROOT, 子目录, 文件名))


def _校验存(对象):
    """full_clean + save，校验错误转成统一的 400 返回。返回 (错误响应 or None)。

    exclude 掉「旧文本同步列」（心情 / 片单 / 分组）：
        它们还挂着老的 choices（写死的九个心情等），而值现在由外键自动同步，
        自建分组的名字不在老选项里，full_clean 会报「不是有效选项」——
        后台 ModelForm 根本不把这几列放进表单所以没炸过，接口走 full_clean
        才踩到。这几列的值不受用户控制（save 里同步），跳过校验是安全的。
    """
    跳过 = [名 for 名 in ("心情", "片单", "分组") if hasattr(对象, 名)]
    try:
        对象.full_clean(exclude=跳过)
    except Exception as 异常:
        字段错 = getattr(异常, "message_dict", None) or {}
        return _错("校验没通过。", 400, 详情={键: 值 for 键, 值 in 字段错.items()} or str(异常))
    对象.save()
    return None


# ================================================================ 分类：按路径找或建
def _找或建分类(写法):
    """把「考研英语学习/考研单词」这种路径解析成分类对象，缺的自动建。

    返回 (分类对象, 错误说明)。两种写法：
        · 单段：「考研单词」—— 先按名字找，再按别名找，都没有就建成顶级分类
        · 多段：「A/B/C」—— 从顶级逐段往下找，缺哪一级就补哪一级
    分隔符认 / \\ ＞ > 这三种（AI 写路径时这几种都常见）。

    重要：单段时**只按名字/别名找，绝不因为「找不到就新建多级」**。
    否则一次写错名字（比如想挂到「考研英语学习」，却把名字打成「学习」）
    会凭空长出一条父链，把分类树弄乱（踩过）。
    """
    import re as _re

    段们 = [段.strip() for 段 in _re.split(r"[/\\＞>]", 写法) if 段.strip()]
    if not 段们:
        return None, "分类写法是空的。"

    上级 = None
    for 段 in 段们:
        # 先在「当前这一层」里找同名，避免把不同分支下的同名分类搞混
        找 = None
        if 上级 is not None:
            找 = 分类.objects.filter(上级=上级, 名字=段).first()
        if 找 is None:
            找 = 分类.objects.filter(名字=段).first()
        if 找 is None:
            找 = 分类.objects.filter(别名=段).first()
        if 找 is None:
            # 别名要全局唯一，重名时加序号，别让接口因为重名失败
            别名 = 段
            序 = 2
            while 分类.objects.filter(别名=别名).exists():
                别名 = "%s-%d" % (段, 序)
                序 += 1
            找 = 分类.objects.create(名字=段, 别名=别名, 上级=上级)
        上级 = 找
    return 上级, ""


# ================================================================ 说明
@require_http_methods(["GET"])
def 说明(请求):
    """接口清单。不带令牌也能看，方便对方先知道怎么用。"""
    开 = bool(_令牌())
    前缀 = settings.FORCE_SCRIPT_NAME or ""

    def 条(方法, 路径, 作用, **额外):
        return dict({"方法": 方法, "路径": 前缀 + 路径, "作用": 作用}, **额外)

    return JsonResponse(
        {
            "ok": True,
            "开着": 开,
            "令牌怎么带": "请求头 %s: <配置.py 里的 写作令牌>" % 令牌头,
            "说明": "内容类接口：读 + 写 + 改（POST 带 id = 编辑，只改传了的字段）。"
                    "不能删文章、不能改设置、不能授权用户；删除只开留言。",
            "编辑协议": "POST 同一地址，体里带 id（或 别名/原名）= 改那条；不带 = 新建。",
            "接口": [
                # ---- 文章
                条("GET", "/api/文章/", "列最近文章；?id= 或 ?别名= 给单篇全文",
                   参数="limit(默认20最多100)、状态(草稿/已发布)、找(标题关键词)"),
                条("POST", "/api/文章/", "新建或编辑文章",
                   字段="标题、正文(Markdown)、摘要、分类、标签(列表或逗号串)、"
                        "已发布(true/false)、置顶、发布时间(ISO)、封面(文件名)；编辑时带 id 或 别名",
                   分类怎么写="单段「考研单词」= 按名字找或建顶层；"
                             "多段「考研英语学习/考研单词」= 明确层级，缺的那级自动建；空串 = 摘掉分类"),
                # ---- 分类 / 标签
                条("GET", "/api/分类/", "看分类树（含层级和文章数）"),
                条("POST", "/api/分类/", "新建分类",
                   字段="名字(必填)、上级(名字/别名/路径，可空)、别名、描述、排序"),
                条("GET", "/api/标签/", "列全部标签（带文章数）"),
                条("POST", "/api/标签/", "新建标签（重名返回已有）", 字段="名字(必填)"),
                # ---- 歌曲 / 歌单 / 心情
                条("GET", "/api/歌曲/", "列歌；?歌单= 筛某单，?带歌词=1 连 LRC 和翻译一起给",
                   参数="limit、找(歌名)、歌单(名字或id)、带歌词"),
                条("POST", "/api/歌曲/", "新建或编辑一首歌",
                   字段="歌名(必填)、歌手、网易云编号、音频(文件名)、封面(文件名)、"
                        "封面外链(官方图片直链，不用下载)、心情(名字或id，找或建)、"
                        "歌单(列表或逗号串，找或建)、歌词(LRC文本)、歌词翻译(LRC文本)、"
                        "时长(秒)、想说的话、已上架、排序；编辑带 id"),
                条("GET", "/api/歌单/", "列歌单（带首数）"),
                条("POST", "/api/歌单/", "建歌单；带 id 或 原名 改名/改说明/改排序",
                   字段="名字、说明、排序"),
                条("GET", "/api/心情分组/", "列心情分组（带歌数）"),
                条("POST", "/api/心情分组/", "建心情；带 id 或 原名 改名（挂着的歌自动同步）",
                   字段="名字、说明、排序"),
                # ---- 视频 / 片单
                条("GET", "/api/视频/", "列推荐视频", 参数="limit、找(标题)"),
                条("POST", "/api/视频/", "新建或编辑推荐视频",
                   字段="标题(必填)、B站号、视频文件(文件名)、封面(文件名)、"
                        "封面外链(官方图片直链，不用下载)、片单(名字或id，找或建)、"
                        "片长、作者、原页、推荐指数(1~5)、一句话、推荐语、已上架、排序；编辑带 id"),
                条("GET", "/api/片单分组/", "列片单分组（带片数）"),
                条("POST", "/api/片单分组/", "建片单；带 id 或 原名 改名（挂着的片自动同步）",
                   字段="名字、说明、排序"),
                # ---- 拉信息
                条("POST", "/api/拉信息/", "取官方元数据（不写库）：网易云歌名歌手封面歌词翻译时长 / B站标题UP主封面片长简介",
                   字段="种(歌/片)、值(网易云ID或BV号，整条链接也认)、下载封面(默认false只给外链)",
                   说明="返回字段和歌曲/视频接口的入参同名，拿到直接转填。导歌先拉这个再 POST /api/歌曲/。"),
                # ---- 安利
                条("GET", "/api/安利/", "列收藏和友链（含私藏，令牌=站长身份）",
                   参数="种类(收藏/友链)、只看私藏、找(名字)、limit"),
                条("POST", "/api/安利/", "新建或编辑收藏/友链",
                   字段="种类(收藏/友链)、名字、地址、描述、分类(名字或id，找或建)、"
                        "隐藏(true/false，私藏只给站长和一级用户看)、封面(文件名)、已上架、排序；编辑带 id"),
                条("GET", "/api/安利分类/", "列安利分类（带条数）"),
                条("POST", "/api/安利分类/", "建分类；带 id 或 原名 改名（挂着的收藏自动同步）",
                   字段="名字、说明、排序"),
                # ---- 留言
                条("GET", "/api/留言/", "列留言", 参数="文章(别名或id)、待审(1=只看待审)、limit"),
                条("POST", "/api/留言/", "留一条（站长身份直接显示）；带 id + 已通过 = 审核放行",
                   字段="文章(别名或id)、内容、昵称(默认「梦夏」)；审核时 id、已通过"),
                条("DELETE", "/api/留言/", "删一条垃圾留言", 参数="id(必填)"),
                # ---- 上传
                条("POST", "/api/图片/", "上传一张图，返回文件名",
                   说明="multipart/form-data，字段名 文件；目录=封面/音乐封面/视频封面/文内图/安利"),
                条("POST", "/api/上传/", "上传音频/视频/附件，返回文件名",
                   说明="multipart/form-data，字段名 文件；目录=音乐/视频/附件；上限 50MB"),
                # ---- 空间应用（网站空间的商店货架）
                条("GET", "/api/空间应用/", "列商店里的应用（含下架的，令牌=站长身份）",
                   参数="找(名字或键)"),
                条("POST", "/api/空间应用/", "新建或编辑应用（上架/下架/改介绍/署名/排序）",
                   字段="键(新建必填，之后不可改)、名、符号、色(#hex)、说明、"
                        "作者、作者链接(http/https)、类型(静态/服务/未做)、"
                        "大、上架、排序、来源(登记/包)、静态路径、入口文件；编辑带 id 或 键",
                   说明="传包走 /api/空间应用包/；服务部署/启停靠站长后台按钮，接口不开"
                        "（跑进程这一步要人看着）。"),
                条("POST", "/api/空间应用包/", "给应用传本体：zip 或单个 HTML",
                   说明="multipart/form-data，字段 键(或id) + 文件；静态包解压进 上传/空间应用/<键>/，"
                        "服务包解压进服务目录（之后站长后台点部署）。上限 100MB，防路径穿越。"),
            ],
        }
    )


# ================================================================ 文章
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 文章接口(请求):
    """GET 列表 / 单篇全文；POST 新建或编辑（带 id 或 别名 = 改那篇）。"""
    if 请求.method == "GET":
        # 单篇：?id= 或 ?别名=，给全文（改文章前先看原文）
        标识 = (请求.GET.get("id") or 请求.GET.get("别名") or "").strip()
        if 标识:
            篇 = _按号找(文章, 标识, "别名") or 文章.objects.filter(标题=标识).first()
            if not 篇:
                return _错("没找到这篇文章。", 404)
            return _好(文章={
                "id": 篇.pk, "标题": 篇.标题, "别名": 篇.别名,
                "正文": 篇.正文, "摘要": 篇.摘要,
                "已发布": 篇.已发布, "置顶": 篇.置顶,
                "分类": 篇.分类.路径("/") if 篇.分类 else "",
                "标签": [签.名字 for 签 in 篇.标签.all()],
                "封面": 篇.封面.name if 篇.封面 else "",
                "发布时间": 篇.发布时间.strftime("%Y-%m-%d %H:%M"),
                "修改时间": 篇.修改时间.strftime("%Y-%m-%d %H:%M"),
                "浏览量": 篇.浏览量, "地址": 篇.网址(),
            })
        取几条 = _取几条(请求)
        查 = 文章.objects.select_related("分类").only(
            "id", "标题", "别名", "已发布", "置顶", "分类", "发布时间", "字数"
        ).order_by("-发布时间")
        if (请求.GET.get("状态") or "") == "草稿":
            查 = 查.filter(已发布=False)
        elif (请求.GET.get("状态") or "") == "已发布":
            查 = 查.filter(已发布=True)
        找 = (请求.GET.get("找") or "").strip()
        if 找:
            查 = 查.filter(标题__icontains=找)
        结果 = []
        for 篇 in 查[:取几条]:
            结果.append({
                "id": 篇.pk, "标题": 篇.标题, "别名": 篇.别名,
                "已发布": 篇.已发布, "置顶": 篇.置顶,
                "分类": 篇.分类.名字 if 篇.分类 else "",
                "发布时间": 篇.发布时间.strftime("%Y-%m-%d %H:%M"),
                "字数": 篇.字数,
                "地址": 篇.网址(),
            })
        return _好(共=文章.objects.count(), 文章=结果)

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    # ---- 定位：带 id / 别名 = 编辑；不带 = 新建
    标识 = str(数据.get("id") or 数据.get("别名") or "").strip()
    对象 = None
    if 标识:
        对象 = _按号找(文章, 标识, "别名")
        if not 对象:
            return _错("没找到要改的文章（id 或 别名）。", 404)

    标题 = (数据.get("标题") or "").strip()
    if 对象 is None:
        if not 标题:
            return _错("标题不能为空。")
        if 文章.objects.filter(标题=标题).exists():
            return _错("已经有同名文章了，换个标题或带 id 直接改那篇。", 409)
        对象 = 文章(标题=标题, 已发布=_真值(数据.get("已发布", True)), 置顶=_真值(数据.get("置顶", False)))
    elif 标题 and 标题 != 对象.标题:
        if 文章.objects.exclude(pk=对象.pk).filter(标题=标题).exists():
            return _错("已经有另一篇叫这个标题了。", 409)
        对象.标题 = 标题

    # ---- 只改传了的字段
    if "正文" in 数据:
        对象.正文 = 数据.get("正文") or ""
        if not (数据.get("摘要") or "").strip() and not 对象.摘要:
            对象.摘要 = ""   # 让 save() 重新自动抠
    if "摘要" in 数据:
        对象.摘要 = (数据.get("摘要") or "").strip()
    if "已发布" in 数据:
        对象.已发布 = _真值(数据["已发布"])
    if "置顶" in 数据:
        对象.置顶 = _真值(数据["置顶"])

    # 分类：支持三种写法，都落到层级里
    #   "考研单词"              → 按名字找，找到就用它（含它自己的上级）
    #   "考研英语学习/考研单词"  → 明确指定层级，中间的分隔符 / \ ＞ > 都认
    #                             缺的那一级会自动建成父分类
    #   别名                    → 也认；空串 = 摘掉分类
    if "分类" in 数据:
        分类给 = (数据.get("分类") or "").strip()
        if 分类给:
            分类号, 分类错 = _找或建分类(分类给)
            if 分类错:
                return _错(分类错)
            对象.分类 = 分类号
        else:
            对象.分类 = None

    if "发布时间" in 数据:
        发布 = (数据.get("发布时间") or "").strip()
        if 发布:
            try:
                对象.发布时间 = timezone.datetime.fromisoformat(发布)
            except ValueError:
                return _错("发布时间要 ISO 格式，比如 2026-11-14T10:00:00。")

    if "封面" in 数据:
        封面 = (数据.get("封面") or "").strip()
        if 封面:
            if not _文件在("封面", 封面):
                return _错("封面文件不存在，先用 /api/图片/ 传上来。", 400, 该找的位置="上传/封面/" + 封面)
            对象.封面 = "封面/" + 封面
        else:
            对象.封面 = None

    对象.save()   # 别名和摘要留空会自动生成（模型里的 save 做了）

    # 标签：列表或逗号串都收；传了空列表 = 清空标签
    签们 = None
    if "标签" in 数据:
        标签给 = 数据.get("标签") or []
        if isinstance(标签给, str):
            标签给 = [名.strip() for 名 in 标签给.replace("，", ",").split(",") if 名.strip()]
        签们 = []
        for 名 in 标签给:
            签, _ = 标签.objects.get_or_create(名字=名, defaults={"别名": 名.lower().replace(" ", "-")})
            签们.append(签)
        对象.标签.set(签们)

    return _好(
        id=对象.pk, 标题=对象.标题, 别名=对象.别名,
        已发布=对象.已发布, 地址=对象.网址(),
        编辑= bool(标识),
        标签=[签.名字 for 签 in (签们 if 签们 is not None else 对象.标签.all())],
    )


# ================================================================ 分类
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 分类接口(请求):
    """GET 看分类树；POST 新建分类（可指定上级，支持路径写法）。"""
    if 请求.method == "GET":
        全部 = list(分类.objects.select_related("上级").order_by("排序", "id"))
        分组 = {}
        for 类 in 全部:
            分组.setdefault(类.上级_id, []).append(类)

        结果 = []

        def 递归(父号, 层, 前缀路径):
            for 类 in 分组.get(父号, []):
                路径 = (前缀路径 + "/" + 类.名字) if 前缀路径 else 类.名字
                结果.append({
                    "id": 类.pk,
                    "名字": 类.名字,
                    "别名": 类.别名,
                    "路径": 路径,
                    "层": 层,          # 0 = 顶级，1 = 二级
                    "上级": 类.上级.名字 if 类.上级 else "",
                    "文章数": 类.文章数(),
                    "含下级篇数": 类.文章数(含下级=True),
                })
                if 层 < 6:
                    递归(类.pk, 层 + 1, 路径)

        递归(None, 0, "")
        return _好(共=len(结果), 分类=结果, 门槛="层=0 是顶级，层=1 是二级")

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    名 = (数据.get("名字") or "").strip()
    if not 名:
        return _错("名字不能为空。")
    if 分类.objects.filter(名字=名).exists():
        return _错("已经有叫「%s」的分类了。" % 名, 409)

    上级 = None
    上级给 = (数据.get("上级") or "").strip()
    if 上级给:
        上级, 错 = _找或建分类(上级给)
        if 错:
            return _错(错)

    别名 = (数据.get("别名") or "").strip() or 名
    if 分类.objects.filter(别名=别名).exists():
        return _错("别名「%s」已经被用了。" % 别名, 409)

    对象 = 分类.objects.create(
        名字=名,
        别名=别名,
        上级=上级,
        描述=(数据.get("描述") or "").strip(),
        排序=int(数据.get("排序") or 0),
    )
    return _好(
        id=对象.pk, 名字=对象.名字, 别名=对象.别名,
        路径=对象.路径(), 层=对象.深度(), 前台=对象.网址(),
    )


# ================================================================ 歌曲
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 歌曲接口(请求):
    """GET 列歌（含歌词开关）；POST 新建或编辑（带 id = 改那首）。

    这次补齐的字段：歌词（LRC）、时长、歌单们（多对多）、心情（按名字找或建分组）。
    以前只有网易云 ID + 音频，导入的歌没词没单，前台等于半残。
    """
    if 请求.method == "GET":
        取几条 = _取几条(请求)
        查 = 歌曲.objects.prefetch_related("歌单们").select_related("心情夹")
        单给 = (请求.GET.get("歌单") or "").strip()
        if 单给:
            单 = _按号找(歌单, 单给, "名字")
            if not 单:
                return _错("没有这个歌单。", 404)
            查 = 查.filter(歌单们=单)
        找 = (请求.GET.get("找") or "").strip()
        if 找:
            查 = 查.filter(歌名__icontains=找)
        带词 = _真值(请求.GET.get("带歌词") or "")
        结果 = []
        for 曲 in 查[:取几条]:
            行 = {
                "id": 曲.pk, "歌名": 曲.歌名, "歌手": 曲.歌手,
                "网易云编号": 曲.网易云编号, "来源": 曲.来源(),
                "心情": 曲.心情, "歌单": [单.名字 for 单 in 曲.歌单们.all()],
                "时长": 曲.时长, "有歌词": bool(曲.歌词), "有翻译": bool(曲.歌词翻译),
                "封面": 曲.封面地址(),
                "已上架": 曲.已上架, "排序": 曲.排序,
            }
            if 带词:
                行["歌词"] = 曲.歌词
                行["歌词翻译"] = 曲.歌词翻译
            结果.append(行)
        return _好(共=歌曲.objects.count(), 歌曲=结果)

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    标识 = str(数据.get("id") or "").strip()
    对象 = None
    if 标识:
        对象 = _按号找(歌曲, 标识)
        if not 对象:
            return _错("没找到要改的歌（id）。", 404)
    else:
        歌名 = (数据.get("歌名") or "").strip()
        if not 歌名:
            return _错("歌名不能为空。")
        对象 = 歌曲(歌名=歌名, 已上架=_真值(数据.get("已上架", True)))

    if "歌名" in 数据 and (数据.get("歌名") or "").strip():
        对象.歌名 = 数据["歌名"].strip()
    if "歌手" in 数据:
        对象.歌手 = (数据.get("歌手") or "").strip()
    if "网易云编号" in 数据:
        网易云 = (数据.get("网易云编号") or "").strip()
        if 网易云 and not 网易云.isdigit():
            return _错("网易云编号只填数字 ID。")
        对象.网易云编号 = 网易云
    if "音频" in 数据:
        音频 = (数据.get("音频") or "").strip()
        if 音频:
            if not _文件在("音乐", 音频):
                return _错("音频文件不存在，先用 /api/上传/ 传上来。", 400, 该找的位置="上传/音乐/" + 音频)
            对象.音频 = "音乐/" + 音频
        else:
            对象.音频 = None
    if "封面" in 数据:
        封面 = (数据.get("封面") or "").strip()
        if 封面:
            if not _文件在("音乐封面", 封面):
                return _错("封面文件不存在，先用 /api/图片/ 传上来。", 400, 该找的位置="上传/音乐封面/" + 封面)
            对象.封面 = "音乐封面/" + 封面
        else:
            对象.封面 = None
    if "封面外链" in 数据:
        对象.封面外链 = (数据.get("封面外链") or "").strip()
    if "心情" in 数据:
        组, 错 = _找或建分组(心情分组, 数据.get("心情"))
        if 错:
            return _错(错)
        对象.心情夹 = 组
    if "想说的话" in 数据:
        对象.想说的话 = 数据.get("想说的话") or ""
    if "歌词" in 数据:
        对象.歌词 = 数据.get("歌词") or ""
    if "歌词翻译" in 数据:
        对象.歌词翻译 = 数据.get("歌词翻译") or ""
    if "时长" in 数据:
        对象.时长 = max(0, _整数(数据.get("时长")))
    if "已上架" in 数据:
        对象.已上架 = _真值(数据["已上架"])
    if "排序" in 数据:
        对象.排序 = _整数(数据.get("排序"))

    错响应 = _校验存(对象)
    if 错响应:
        return 错响应

    # 歌单们：列表（名字或 id）或逗号串；传空 = 摘掉所有歌单
    if "歌单" in 数据 or "歌单们" in 数据:
        单给 = 数据.get("歌单", 数据.get("歌单们")) or []
        if isinstance(单给, str):
            单给 = [名.strip() for 名 in 单给.replace("，", ",").split(",") if 名.strip()]
        单们 = []
        for 一项 in 单给:
            单, 错 = _找或建分组(歌单, 一项)
            if 错:
                return _错(错)
            if 单:
                单们.append(单)
        对象.歌单们.set(单们)

    return _好(
        id=对象.pk, 歌名=对象.歌名, 来源=对象.来源(), 编辑=bool(标识),
        心情=对象.心情, 歌单=[单.名字 for 单 in 对象.歌单们.all()],
        有歌词=bool(对象.歌词), 有翻译=bool(对象.歌词翻译),
        封面=对象.封面地址(), 前台="/emo/?首=%d" % 对象.pk,
    )


# ================================================================ 视频
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 视频接口(请求):
    """GET 列片；POST 新建或编辑（带 id = 改那部）。片单按名字找或建。"""
    if 请求.method == "GET":
        取几条 = _取几条(请求)
        查 = 推荐视频.objects.select_related("片单夹")
        找 = (请求.GET.get("找") or "").strip()
        if 找:
            查 = 查.filter(标题__icontains=找)
        结果 = []
        for 片 in 查[:取几条]:
            结果.append({
                "id": 片.pk, "标题": 片.标题, "B站号": 片.B站号,
                "来源": 片.来源(), "片单": 片.片单, "片长": 片.片长,
                "作者": 片.作者, "推荐指数": 片.推荐指数,
                "一句话": 片.一句话, "封面": 片.封面地址(),
                "已上架": 片.已上架, "排序": 片.排序,
            })
        return _好(共=推荐视频.objects.count(), 视频=结果)

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    标识 = str(数据.get("id") or "").strip()
    对象 = None
    if 标识:
        对象 = _按号找(推荐视频, 标识)
        if not 对象:
            return _错("没找到要改的视频（id）。", 404)
    else:
        标题 = (数据.get("标题") or "").strip()
        if not 标题:
            return _错("标题不能为空。")
        对象 = 推荐视频(标题=标题, 已上架=_真值(数据.get("已上架", True)))

    if "标题" in 数据 and (数据.get("标题") or "").strip():
        对象.标题 = 数据["标题"].strip()
    if "B站号" in 数据:
        对象.B站号 = (数据.get("B站号") or "").strip()
    if "视频文件" in 数据:
        本地 = (数据.get("视频文件") or "").strip()
        if 本地:
            if not _文件在("视频", 本地):
                return _错("视频文件不存在，先用 /api/上传/ 传上来。", 400, 该找的位置="上传/视频/" + 本地)
            对象.视频文件 = "视频/" + 本地
        else:
            对象.视频文件 = None
    if "封面" in 数据:
        封面 = (数据.get("封面") or "").strip()
        if 封面:
            if not _文件在("视频封面", 封面):
                return _错("封面文件不存在，先用 /api/图片/ 传上来。", 400, 该找的位置="上传/视频封面/" + 封面)
            对象.封面 = "视频封面/" + 封面
        else:
            对象.封面 = None
    if "封面外链" in 数据:
        对象.封面外链 = (数据.get("封面外链") or "").strip()
    if "片单" in 数据:
        组, 错 = _找或建分组(片单分组, 数据.get("片单"))
        if 错:
            return _错(错)
        对象.片单夹 = 组
    if "片长" in 数据:
        对象.片长 = (数据.get("片长") or "").strip()
    if "作者" in 数据:
        对象.作者 = (数据.get("作者") or "").strip()
    if "原页" in 数据:
        对象.原页 = (数据.get("原页") or "").strip()
    if "一句话" in 数据:
        对象.一句话 = (数据.get("一句话") or "")[:120]
    if "推荐语" in 数据:
        对象.推荐语 = 数据.get("推荐语") or ""
    if "推荐指数" in 数据:
        星 = _整数(数据.get("推荐指数"), 4)
        if not 1 <= 星 <= 5:
            return _错("推荐指数是 1~5。")
        对象.推荐指数 = 星
    if "已上架" in 数据:
        对象.已上架 = _真值(数据["已上架"])
    if "排序" in 数据:
        对象.排序 = _整数(数据.get("排序"))

    错响应 = _校验存(对象)
    if 错响应:
        return 错响应
    return _好(id=对象.pk, 标题=对象.标题, 来源=对象.来源(), 编辑=bool(标识),
               片单=对象.片单, 封面=对象.封面地址(), 前台="/视频/?部=%d" % 对象.pk)


# ================================================================ 标签 / 留言
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 标签接口(请求):
    """GET 列标签（带文章数）；POST 新建（重名返回已有那条，不报错）。"""
    if 请求.method == "GET":
        结果 = [
            {"id": 签.pk, "名字": 签.名字, "别名": 签.别名, "文章数": 签.文章数()}
            for 签 in 标签.objects.all()
        ]
        return _好(共=len(结果), 标签=结果)
    数据 = _读体(请求) or {}
    名 = (数据.get("名字") or "").strip()
    if not 名:
        return _错("名字不能为空。")
    签, 新建 = 标签.objects.get_or_create(名字=名, defaults={"别名": 名.lower().replace(" ", "-")})
    return _好(id=签.pk, 名字=签.名字, 新建=新建)


@csrf_exempt
@require_http_methods(["GET", "POST", "DELETE"])
@_要令牌
def 留言接口(请求):
    """GET 列留言（?文章= 筛某篇，?待审=1 只看待审）；
    POST 新建一条，或带 id + 已通过 审核放行；
    DELETE 删一条（?id=，这是唯一开删除的内容 —— 垃圾留言要能清）。"""
    if 请求.method == "GET":
        查 = 留言.objects.select_related("文章").order_by("-创建时间")
        指谁 = (请求.GET.get("文章") or "").strip()
        if 指谁:
            篇 = _按号找(文章, 指谁, "别名")
            if not 篇:
                return _错("没找到这篇文章。", 404)
            查 = 查.filter(文章=篇)
        if _真值(请求.GET.get("待审") or ""):
            查 = 查.filter(已通过=False)
        取几条 = _取几条(请求)
        结果 = [
            {"id": 条.pk, "文章": 条.文章.标题, "文章id": 条.文章_id,
             "昵称": 条.昵称, "内容": 条.内容, "已通过": 条.已通过,
             "时间": 条.创建时间.strftime("%Y-%m-%d %H:%M")}
            for 条 in 查[:取几条]
        ]
        return _好(共=查.count(), 留言=结果)

    if 请求.method == "DELETE":
        号 = (请求.GET.get("id") or "").strip()
        条 = _按号找(留言, 号)
        if not 条:
            return _错("没找到这条留言（?id=）。", 404)
        条.delete()
        return _好(删了=int(号))

    数据 = _读体(请求) or {}

    # 带 id = 审核 / 改昵称内容，不新建
    号 = str(数据.get("id") or "").strip()
    if 号:
        条 = _按号找(留言, 号)
        if not 条:
            return _错("没找到这条留言（id）。", 404)
        if "已通过" in 数据:
            条.已通过 = _真值(数据["已通过"])
        if "内容" in 数据:
            条.内容 = (数据.get("内容") or "").strip()[:2000]
        if "昵称" in 数据:
            条.昵称 = (数据.get("昵称") or "").strip()[:40] or 条.昵称
        条.save()
        return _好(id=条.pk, 已通过=条.已通过, 编辑=True)

    指谁 = str(数据.get("文章") or "").strip()
    内容 = (数据.get("内容") or "").strip()
    if not 指谁 or not 内容:
        return _错("文章 和 内容 都要填。")

    篇 = _按号找(文章, 指谁, "别名")
    if not 篇:
        return _错("没找到这篇文章（请给别名或 id）。", 404)

    条 = 留言.objects.create(
        文章=篇,
        昵称=(数据.get("昵称") or "梦夏").strip()[:40],
        内容=内容[:2000],
        已通过=True,   # 走令牌的是站长自己的接口，不用再审
        来源IP="127.0.0.1",
    )
    return _好(id=条.pk, 文章=篇.标题, 地址=篇.网址() + "#留言簿")


# ================================================================ 图片 / 通用上传
@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 图片接口(请求):
    """上传一张图，存进 上传/<目录>/，返回文件名。

    目录只能是这几个：封面 / 音乐封面 / 视频封面 / 文内图 / 安利。
    复用后台视图里那套落盘逻辑（会查文件头、防穿越、重名加序号）。
    """
    from .后台视图 import _落盘, 图片上限

    目录 = (请求.POST.get("目录") or "封面").strip()
    if 目录 not in {"封面", "音乐封面", "视频封面", "文内图", "安利"}:
        return _错("目录只能是：封面 / 音乐封面 / 视频封面 / 文内图 / 安利。")

    相对, 错误 = _落盘(请求.FILES.get("文件"), 目录, 图片上限)
    if 错误:
        return _错(错误)
    return _好(
        文件名=os.path.basename(相对),
        相对路径=相对,
        地址=settings.MEDIA_URL + 相对,
        用法="把「文件名」填进文章 / 歌曲 / 视频 / 安利的 封面 字段",
    )


@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 上传接口(请求):
    """上传音频 / 视频 / 附件（图片走 /api/图片/）。

    目录 → 用途：
        音乐   → 歌曲的 音频 字段（mp3/ogg/wav/m4a/flac/aac）
        视频   → 视频的 视频文件 字段（mp4/webm/ogv/mov/m4v）
        附件   → 正文里 [📎](上传/附件/x.zip) 这种下载链接
    后缀白名单和后台一致；上限 50MB（和后台附件一样）。
    """
    from .后台视图 import _落盘, 附件上限
    from .models import 音频后缀, 视频后缀

    目录 = (请求.POST.get("目录") or "").strip()
    白名单 = {"音乐": 音频后缀, "视频": 视频后缀, "附件": None}
    if 目录 not in 白名单:
        return _错("目录只能是：音乐 / 视频 / 附件。图片走 /api/图片/。")

    文件 = 请求.FILES.get("文件")
    if 文件 and 白名单[目录]:
        扩展 = os.path.splitext(文件.name)[1].lower()
        if 扩展 not in 白名单[目录]:
            return _错("这个目录只收：%s" % "、".join(sorted(白名单[目录])))

    相对, 错误 = _落盘(文件, 目录, 附件上限)
    if 错误:
        return _错(错误)
    return _好(
        文件名=os.path.basename(相对),
        相对路径=相对,
        地址=settings.MEDIA_URL + 相对,
        用法="音乐→歌曲的 音频；视频→视频的 视频文件；附件→正文里写 [名字](上传/%s)" % 相对,
    )


# ================================================================ 拉信息（官方元数据，不写库）
@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 拉信息接口(请求):
    """给一个网易云 ID 或 B 站 BV 号，返回官方元数据。**只读第三方，不写本站库。**

    典型用法（另一个 AI 导歌的完整链路）：
        1. POST /api/拉信息/ {"种":"歌","值":"536622304"}
        2. 拿返回里的 歌名/歌手/时长/歌词/歌词翻译/封面外链
        3. POST /api/歌曲/ 把这些原样填进去（封面用 封面外链，不用下载图片）

    返回字段和 /api/歌曲/、/api/视频/ 的入参同名，直接转填即可。
    封面默认只给外链（官方 CDN 浏览器可直连）；传 "下载封面": true 才落盘本地。
    """
    from .拉信息 import 拉B站, 拉网易云, 拉取失败

    数据 = _读体(请求) or {}
    种 = (数据.get("种") or "").strip()
    值 = (数据.get("值") or "").strip()
    下封面 = _真值(数据.get("下载封面") or "")
    try:
        if 种 == "歌":
            结果 = 拉网易云(值, 下封面=下封面)
        elif 种 == "片":
            结果 = 拉B站(值, 下封面=下封面)
        else:
            return _错("种 只能是：歌（网易云 ID）/ 片（B 站 BV 号）。")
    except 拉取失败 as 错:
        return _错(str(错), 502)
    except Exception as 错:
        return _错("拉取出错：%s" % 错, 502)
    return _好(数据=结果)


# ================================================================ 安利（收藏 / 友链）
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 安利接口(请求):
    """GET 列收藏和友链（含私藏，令牌=站长身份）；POST 新建或编辑（带 id）。

    字段：种类(收藏/友链)、名字、地址、描述、分类(名字或id，找或建)、
          隐藏(true/false)、封面(文件名，先传 /api/图片/ 目录=安利)、已上架、排序。
    """
    if 请求.method == "GET":
        查 = 友链.objects.select_related("分类夹")
        种 = (请求.GET.get("种类") or "").strip()
        if 种 in ("收藏", "友链"):
            查 = 查.filter(种类=种)
        if _真值(请求.GET.get("只看私藏") or ""):
            查 = 查.filter(隐藏=True)
        找 = (请求.GET.get("找") or "").strip()
        if 找:
            查 = 查.filter(名字__icontains=找)
        取几条 = _取几条(请求)
        结果 = [
            {"id": 站.pk, "种类": 站.种类, "名字": 站.名字, "地址": 站.地址,
             "描述": 站.描述, "分类": 站.分组, "隐藏": 站.隐藏,
             "封面": 站.封面.name if 站.封面 else "",
             "已上架": 站.已上架, "排序": 站.排序}
            for 站 in 查[:取几条]
        ]
        return _好(共=查.count(), 安利=结果)

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    标识 = str(数据.get("id") or "").strip()
    对象 = None
    if 标识:
        对象 = _按号找(友链, 标识)
        if not 对象:
            return _错("没找到要改的那条（id）。", 404)
    else:
        名字 = (数据.get("名字") or "").strip()
        地址 = (数据.get("地址") or "").strip()
        if not 名字 or not 地址:
            return _错("名字 和 地址 都要填。")
        对象 = 友链(名字=名字, 地址=地址,
                    种类=(数据.get("种类") or "收藏").strip(),
                    已上架=_真值(数据.get("已上架", True)))

    if "种类" in 数据:
        种 = (数据.get("种类") or "").strip()
        if 种 not in ("收藏", "友链"):
            return _错("种类只能是：收藏 / 友链。")
        对象.种类 = 种
    if "名字" in 数据 and (数据.get("名字") or "").strip():
        对象.名字 = 数据["名字"].strip()
    if "地址" in 数据 and (数据.get("地址") or "").strip():
        对象.地址 = 数据["地址"].strip()
    if "描述" in 数据:
        对象.描述 = (数据.get("描述") or "").strip()[:120]
    if "分类" in 数据:
        组, 错 = _找或建分组(安利分类, 数据.get("分类"))
        if 错:
            return _错(错)
        对象.分类夹 = 组
    if "隐藏" in 数据:
        对象.隐藏 = _真值(数据["隐藏"])
    if "封面" in 数据:
        封面 = (数据.get("封面") or "").strip()
        if 封面:
            if not _文件在("安利", 封面):
                return _错("图标文件不存在，先用 /api/图片/（目录=安利）传上来。", 400,
                           该找的位置="上传/安利/" + 封面)
            对象.封面 = "安利/" + 封面
        else:
            对象.封面 = None
    if "已上架" in 数据:
        对象.已上架 = _真值(数据["已上架"])
    if "排序" in 数据:
        对象.排序 = _整数(数据.get("排序"))

    错响应 = _校验存(对象)
    if 错响应:
        return 错响应
    return _好(id=对象.pk, 名字=对象.名字, 种类=对象.种类, 分类=对象.分组,
               隐藏=对象.隐藏, 编辑=bool(标识), 前台="/安利/")


# ================================================================ 安利分类 / 歌单 / 心情分组 / 片单分组
def _小分组接口(请求, 模型, 叫法, 反向名):
    """四张小表（安利分类 / 歌单 / 心情分组 / 片单分组）共用的增查改。

    GET  = 列出全部分组（带条数）
    POST = 不带 id 新建（重名 409）；带 id 或 原名 改名 / 改说明 / 改排序
    不开删除：删分组会把挂着的记录变「没归类」，这个动作留给后台人工确认。
    """
    if 请求.method == "GET":
        结果 = []
        for 组 in 模型.objects.all():
            行 = {"id": 组.pk, "名字": 组.名字, "排序": 组.排序,
                  "条数": getattr(组, 反向名).count()}
            if hasattr(组, "说明"):
                行["说明"] = 组.说明
            结果.append(行)
        return _好(共=len(结果), **{叫法: 结果})

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    标识 = str(数据.get("id") or 数据.get("原名") or "").strip()
    对象 = None
    if 标识:
        对象 = _按号找(模型, 标识, "名字")
        if not 对象:
            return _错("没找到要改的%s（id 或 原名）。" % 叫法, 404)
    else:
        名 = (数据.get("名字") or "").strip()
        if not 名:
            return _错("名字不能为空。")
        if 模型.objects.filter(名字=名).exists():
            return _错("已经有叫「%s」的%s了。" % (名, 叫法), 409)
        尾 = 模型.objects.order_by("-排序").values_list("排序", flat=True).first() or 0
        对象 = 模型(名字=名, 排序=_整数(数据.get("排序"), 尾 + 1))

    改了名 = False
    if "名字" in 数据 and (数据.get("名字") or "").strip():
        新名 = 数据["名字"].strip()
        if 新名 != 对象.名字:
            if 模型.objects.exclude(pk=对象.pk or 0).filter(名字=新名).exists():
                return _错("已经有叫「%s」的了。" % 新名, 409)
            对象.名字 = 新名
            改了名 = True
    if hasattr(对象, "说明") and "说明" in 数据:
        对象.说明 = (数据.get("说明") or "").strip()
    if "排序" in 数据 and 对象.pk:
        对象.排序 = _整数(数据.get("排序"))
    对象.save()

    # 改名要把挂着的记录那份「旧文本」同步掉（前台读文本列）
    if 改了名:
        if 模型 is 安利分类:
            友链.objects.filter(分类夹=对象).update(分组=对象.名字)
        elif 模型 is 心情分组:
            歌曲.objects.filter(心情夹=对象).update(心情=对象.名字)
        elif 模型 is 片单分组:
            推荐视频.objects.filter(片单夹=对象).update(片单=对象.名字)

    return _好(id=对象.pk, 名字=对象.名字, 编辑=bool(标识))


@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 安利分类接口(请求):
    return _小分组接口(请求, 安利分类, "安利分类", "站们")


@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 歌单接口(请求):
    return _小分组接口(请求, 歌单, "歌单", "歌曲们")


@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 心情分组接口(请求):
    return _小分组接口(请求, 心情分组, "心情分组", "歌曲们")


@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 片单分组接口(请求):
    return _小分组接口(请求, 片单分组, "片单分组", "片们")


# ================================================================ 空间应用（商店货架）
def _空间应用行(应用):
    return {
        "id": 应用.pk, "键": 应用.键, "名": 应用.名,
        "符号": 应用.符号, "色": 应用.色, "说明": 应用.说明,
        "作者": 应用.作者, "作者链接": 应用.作者链接,
        "类型": 应用.类型, "自带": 应用.自带, "大": 应用.大,
        "上架": 应用.上架, "排序": 应用.排序,
        "来源": 应用.来源, "静态路径": 应用.静态路径,
        "入口文件": 应用.入口文件, "包版本": 应用.包版本,
        "服务名": 应用.服务名, "本机端口": 应用.本机端口,
        "云端端口": 应用.云端端口, "要运行": 应用.要运行,
        "前台地址": 应用.前台地址(),
        "装的人数": 应用.空间安装数 if hasattr(应用, "空间安装数") else None,
    }


@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 空间应用接口(请求):
    """GET 列应用（含下架的）；POST 新建 / 编辑。

    安全边界：键创建后不可改（安装记录靠它对上）；「商店」「自带」不许通过这个
    接口动（那是袋子的心脏）；服务的部署/启停不开 —— 跑进程要站长在后台点。
    """
    from .models import 空间应用, 空间安装

    if 请求.method == "GET":
        from django.db.models import Count

        查 = 空间应用.objects.all()
        找 = (请求.GET.get("找") or "").strip()
        if 找:
            查 = 查.filter(Q(名__icontains=找) | Q(键__icontains=找))
        装数 = {行["应用键"]: 行["数"]
                for 行 in 空间安装.objects.values("应用键").annotate(数=Count("id"))}
        结果 = []
        for 应用 in 查:
            行 = _空间应用行(应用)
            行["装的人数"] = 装数.get(应用.键, 0)
            结果.append(行)
        return _好(共=len(结果), 空间应用=结果)

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    import re as _re

    标识 = str(数据.get("id") or "").strip()
    键给 = str(数据.get("键") or "").strip()
    对象 = None
    if 标识:
        对象 = _按号找(空间应用, 标识, "键")
        if not 对象:
            return _错("没找到要改的应用（id 或 键）。", 404)
    elif 键给 and 空间应用.objects.filter(键=键给).exists():
        # 只给了键且已存在 = 编辑那条（编辑协议的「定位键」）
        对象 = 空间应用.objects.get(键=键给)
    else:
        if not 键给 or not _re.fullmatch(r"[\w\u4e00-\u9fa5-]{1,40}", 键给):
            return _错("新建要给 键：汉字/字母/数字/下划线/短横线，40 字以内。")
        if not (数据.get("名") or "").strip():
            return _错("名 不能为空。")
        对象 = 空间应用(键=键给)

    if 对象.pk and 对象.键 == "商店":
        return _错("「商店」那张说明纸不给接口动，要改去后台。", 403)
    if 对象.pk and 键给 and 键给 != 对象.键:
        return _错("键创建后不能改：用户「已装」记录存的就是它。", 400)

    if "名" in 数据 and (数据.get("名") or "").strip():
        对象.名 = 数据["名"].strip()[:40]
    if "符号" in 数据:
        对象.符号 = (数据.get("符号") or "纸").strip()[:4] or "纸"
    if "色" in 数据:
        色 = (数据.get("色") or "").strip()
        if 色 and not _re.fullmatch(r"#[0-9a-fA-F]{3,8}", 色):
            return _错("色 要用 #hex（如 #4a7fb5）。")
        if 色:
            对象.色 = 色
    if "说明" in 数据:
        对象.说明 = (数据.get("说明") or "").strip()[:200]
    if "作者" in 数据:
        对象.作者 = (数据.get("作者") or "").strip()[:60]
    if "作者链接" in 数据:
        链 = (数据.get("作者链接") or "").strip()[:300]
        if 链 and not _re.match(r"^https?://", 链, _re.IGNORECASE):
            return _错("作者链接 要写完整的 http:// 或 https:// 地址（留空也行）。")
        对象.作者链接 = 链
    if "大" in 数据:
        对象.大 = _真值(数据["大"])
    if "上架" in 数据:
        对象.上架 = _真值(数据["上架"])
    if "排序" in 数据:
        对象.排序 = _整数(数据.get("排序"))
    if "类型" in 数据:
        类型 = (数据.get("类型") or "").strip()
        if 类型 not in ("静态", "服务", "未做"):
            return _错("类型只能是：静态 / 服务 / 未做。")
        if 对象.pk and 对象.类型 == "服务" and 类型 != "服务" and 对象.本机端口:
            return _错("已部署的服务不能直接改类型，先去后台「拆掉站点」。")
        对象.类型 = 类型
    if "来源" in 数据:
        来源 = (数据.get("来源") or "").strip()
        if 来源 not in ("登记", "包"):
            return _错("来源只能是：登记 / 包。")
        对象.来源 = 来源
    if "静态路径" in 数据:
        路径 = (数据.get("静态路径") or "").strip().replace("\\", "/").lstrip("/")
        if 路径:
            if ".." in 路径.split("/"):
                return _错("静态路径里不许有 ..")
            if not os.path.isfile(os.path.join(str(settings.STATICFILES_DIRS[0]), 路径.replace("/", os.sep))):
                return _错("静态目录下没有这个文件：%s（先把文件放进 静态/ 再登记，或用 /api/空间应用包/ 传包）" % 路径)
        对象.静态路径 = 路径
    if "入口文件" in 数据:
        入口 = (数据.get("入口文件") or "").strip().replace("\\", "/").lstrip("/")
        if 入口:
            if ".." in 入口.split("/"):
                return _错("入口文件里不许有 ..")
            if 对象.键 and not os.path.isfile(os.path.join(str(settings.MEDIA_ROOT), "空间应用", 对象.键, 入口.replace("/", os.sep))):
                return _错("包里还没有这个文件：%s（先用 /api/空间应用包/ 传包）" % 入口)
        对象.入口文件 = 入口
    # 服务字段：只登记，不执行（部署/启停在后台）
    for 字段, 上限 in (("服务名", 30), ("启动方式", 4), ("入口", 120),
                       ("命令", 300), ("对象名", 40), ("解释器", 200)):
        if 字段 in 数据:
            setattr(对象, 字段, (数据.get(字段) or "").strip()[:上限])
    if 对象.服务名:
        from .空间应用包 import 服务名合法

        if not 服务名合法(对象.服务名):
            return _错("服务名要字母开头，只含字母数字下划线短横线（2~30 位）。")
        if 对象.pk:
            旧 = 空间应用.objects.filter(pk=对象.pk).first()
            if 旧 and 旧.服务名 and 旧.服务名 != 对象.服务名 and 旧.本机端口:
                return _错("已部署的服务不能改服务名，先去后台「拆掉站点」。")
    if 对象.启动方式 and 对象.启动方式 not in ("入口", "命令"):
        return _错("启动方式只能是：入口 / 命令。")

    if not 对象.名:
        return _错("名 不能为空。")
    对象.save()
    return _好(id=对象.pk, 键=对象.键, 名=对象.名, 上架=对象.上架,
               编辑=bool(标识 or (键给 and 对象.pk)), 前台地址=对象.前台地址(),
               前台="/空间/")


@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 空间应用包接口(请求):
    """给应用传本体：multipart，字段 键(或id) + 文件（zip / 单 HTML）。"""
    from .models import 空间应用
    from .空间应用包 import 包上限, 解开包, 收单页, 挑入口, 静态后缀, 服务后缀

    标识 = (请求.POST.get("键") or 请求.POST.get("id") or "").strip()
    对象 = _按号找(空间应用, 标识, "键")
    if not 对象:
        return _错("没找到应用（键 或 id）。先 POST /api/空间应用/ 建一条。", 404)
    if 对象.键 == "商店":
        return _错("「商店」那张说明纸不收包。", 403)
    if 对象.类型 == "未做":
        return _错("类型是「未做」的应用不收包，先把类型改成 静态 / 服务。")

    文件 = 请求.FILES.get("文件")
    if not 文件:
        return _错("没有收到文件（multipart 字段名：文件）。")
    if 文件.size > 包上限:
        return _错("包太大（上限 %d MB）。" % (包上限 // 1024 // 1024))

    if 对象.类型 == "服务":
        候选, 错 = 解开包(文件, 对象.服务目录(), 服务后缀)
        if 错:
            return _错(错)
        对象.包版本 += 1
        对象.save(update_fields=["包版本"])
        return _好(id=对象.pk, 键=对象.键, 包版本=对象.包版本,
                   目录=对象.服务目录(),
                   提示="服务包已就位。部署/重启要站长在后台「空间应用」页点按钮。")

    if (文件.name or "").lower().endswith((".html", ".htm")):
        候选, 错 = 收单页(文件, 对象.包目录())
        旧入口 = ""   # 单页固定落成 入口.html，别拿旧包入口去挑
    else:
        候选, 错 = 解开包(文件, 对象.包目录(), 静态后缀)
        旧入口 = 请求.POST.get("入口文件") or 对象.入口文件
    if 错:
        return _错(错)
    入口 = 挑入口(候选, 旧入口)
    对象.来源 = "包"
    对象.入口文件 = 入口
    对象.包版本 += 1
    对象.save(update_fields=["来源", "入口文件", "包版本"])
    return _好(id=对象.pk, 键=对象.键, 入口文件=入口, 包版本=对象.包版本,
               包里页面=候选[:50], 前台地址=对象.前台地址())
