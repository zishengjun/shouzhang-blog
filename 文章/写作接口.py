# -*- coding: utf-8 -*-
"""给 AI 用的写作接口（/api/...）。

为什么单开一套而不用 /写/ 里的那几条路由：
    /写/ 的每条路都是给浏览器表单用的，靠登录态 + CSRF + session，
    外部程序（我、Codex、WorkBuddy 之类）拿着它没法用。这里换成
    一个静态令牌（配置.py 的 写作令牌），请求头带 X-写作-令牌 就行，
    不需要 cookie，也不需要 CSRF。

安全边界（重要）：
    · 只开「写内容」：文章、歌曲、视频、标签、留言、上传图片
    · **不开删文章、改设置、改密码、看后台统计** —— 令牌只能往里加东西，
      泄漏了最多被人写几篇垃圾，不会把站搞坏
    · 令牌为空时整套接口关闭（返回 503），而不是「空令牌也能进」
    · 所有写操作都留痕：返回里带 id 和前台地址，方便核对
"""
import json
import os

import 配置 as 本机配置
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import 分类, 推荐视频, 歌曲, 留言, 文章, 标签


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
    return JsonResponse(
        {
            "ok": True,
            "开着": 开,
            "令牌怎么带": "请求头 %s: <配置.py 里的 写作令牌>" % 令牌头,
            "说明": "只开写入：文章 / 歌曲 / 视频 / 标签 / 留言 / 图片。不能删文章、不能改设置。",
            "接口": [
                {"方法": "POST", "路径": 前缀 + "/api/文章/", "作用": "新建文章（标题必填）",
                 "字段": "标题、正文(Markdown)、摘要、分类、标签(列表或逗号串)、"
                          "已发布(true/false)、置顶、发布时间(ISO)、封面(文件名，先传过图片)",
                 "分类怎么写": "单段「考研单词」= 按名字找或建顶层；"
                              "多段「考研英语学习/考研单词」= 明确层级，缺的那级自动建。"},
                {"方法": "GET", "路径": 前缀 + "/api/文章/", "作用": "看最近文章（核对用）",
                 "参数": "limit（默认 20，最多 100）"},
                {"方法": "GET", "路径": 前缀 + "/api/分类/", "作用": "看分类树（含层级和文章数）"},
                {"方法": "POST", "路径": 前缀 + "/api/分类/", "作用": "新建分类",
                 "字段": "名字(必填)、上级(名字/别名/路径，可空)、别名、描述、排序"},
                {"方法": "POST", "路径": 前缀 + "/api/歌曲/", "作用": "新建一首歌",
                 "字段": "歌名(必填)、歌手、网易云编号、音频(文件名)、封面(文件名)、心情、想说的话、已上架、排序"},
                {"方法": "POST", "路径": 前缀 + "/api/视频/", "作用": "新建一部推荐视频",
                 "字段": "标题(必填)、B站号、视频文件(文件名)、封面(文件名)、片单、片长、推荐指数(1~5)、一句话、推荐语、已上架、排序"},
                {"方法": "POST", "路径": 前缀 + "/api/标签/", "作用": "新建标签", "字段": "名字(必填)"},
                {"方法": "POST", "路径": 前缀 + "/api/留言/", "作用": "给某篇文章留一条（站长身份，直接显示）",
                 "字段": "文章(别名或 id，必填)、内容(必填)、昵称（默认「梦夏」）"},
                {"方法": "POST", "路径": 前缀 + "/api/图片/", "作用": "上传一张图，返回文件名",
                 "说明": "multipart/form-data，字段名 文件；返回的 文件名 可以填进 封面 字段"},
            ],
        }
    )


# ================================================================ 文章
@csrf_exempt
@require_http_methods(["GET", "POST"])
@_要令牌
def 文章接口(请求):
    if 请求.method == "GET":
        取几条 = min(int(请求.GET.get("limit") or 20), 100)
        结果 = []
        for 篇 in 文章.objects.order_by("-发布时间")[:取几条]:
            结果.append({
                "id": 篇.pk, "标题": 篇.标题, "别名": 篇.别名,
                "已发布": 篇.已发布, "置顶": 篇.置顶,
                "分类": 篇.分类.名字 if 篇.分类 else "",
                "发布时间": 篇.发布时间.strftime("%Y-%m-%d %H:%M"),
                "字数": len(篇.正文 or ""),
                "地址": 篇.网址(),
            })
        return _好(共=文章.objects.count(), 文章=结果)

    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    标题 = (数据.get("标题") or "").strip()
    if not 标题:
        return _错("标题不能为空。")
    if 文章.objects.filter(标题=标题).exists():
        return _错("已经有同名文章了，换个标题或直接改那篇。", 409)

    # 分类：支持三种写法，都落到层级里
    #   "考研单词"              → 按名字找，找到就用它（含它自己的上级）
    #   "考研英语学习/考研单词"  → 明确指定层级，中间的分隔符 / \ ＞ > 都认
    #                             缺的那一级会自动建成父分类
    #   别名                        → 也认
    分类号 = None
    分类给 = (数据.get("分类") or "").strip()
    if 分类给:
        分类号, 分类错 = _找或建分类(分类给)
        if 分类错:
            return _错(分类错)

    对象 = 文章(
        标题=标题,
        正文=数据.get("正文") or "",
        摘要=(数据.get("摘要") or "").strip(),
        分类=分类号,
        已发布=bool(数据.get("已发布", True)),   # 默认直接发布：这条接口就是用来发东西的
        置顶=bool(数据.get("置顶", False)),
    )

    发布 = (数据.get("发布时间") or "").strip()
    if 发布:
        try:
            对象.发布时间 = timezone.datetime.fromisoformat(发布)
        except ValueError:
            return _错("发布时间要 ISO 格式，比如 2026-11-14T10:00:00。")

    封面 = (数据.get("封面") or "").strip()
    if 封面:
        if not os.path.exists(os.path.join(settings.MEDIA_ROOT, "封面", 封面)):
            return _错("封面文件不存在，先用 /api/图片/ 传上来。", 400, 该找的位置="上传/封面/" + 封面)
        对象.封面 = "封面/" + 封面

    对象.save()   # 别名和摘要留空会自动生成（模型里的 save 做了）

    # 标签：列表或逗号串都收
    标签给 = 数据.get("标签") or []
    if isinstance(标签给, str):
        标签给 = [名.strip() for 名 in 标签给.replace("，", ",").split(",") if 名.strip()]
    签们 = []
    for 名 in 标签给:
        签, _ = 标签.objects.get_or_create(名字=名, defaults={"别名": 名.lower().replace(" ", "-")})
        签们.append(签)
    if 签们:
        对象.标签.set(签们)

    return _好(
        id=对象.pk, 标题=对象.标题, 别名=对象.别名,
        已发布=对象.已发布, 地址=对象.网址(),
        标签=[签.名字 for 签 in 签们],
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
@require_http_methods(["POST"])
@_要令牌
def 歌曲接口(请求):
    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    歌名 = (数据.get("歌名") or "").strip()
    if not 歌名:
        return _错("歌名不能为空。")

    网易云 = (数据.get("网易云编号") or "").strip()
    音频 = (数据.get("音频") or "").strip()
    if not 网易云 and not 音频:
        return _错("网易云编号 和 音频 至少填一个。")
    if 网易云 and not 网易云.isdigit():
        return _错("网易云编号只填数字 ID。")
    if 音频 and not os.path.exists(os.path.join(settings.MEDIA_ROOT, "音乐", 音频)):
        return _错("音频文件不存在，先放进 上传/音乐/ 或换个已有文件。", 400, 该找的位置="上传/音乐/" + 音频)

    对象 = 歌曲(
        歌名=歌名,
        歌手=(数据.get("歌手") or "").strip(),
        网易云编号=网易云,
        心情=(数据.get("心情") or "").strip(),
        想说的话=数据.get("想说的话") or "",
        已上架=bool(数据.get("已上架", True)),
        排序=int(数据.get("排序") or 0),
    )
    if 音频:
        对象.音频 = "音乐/" + 音频
    封面 = (数据.get("封面") or "").strip()
    if 封面:
        if not os.path.exists(os.path.join(settings.MEDIA_ROOT, "音乐封面", 封面)):
            return _错("封面文件不存在，先用 /api/图片/ 传上来。", 400, 该找的位置="上传/音乐封面/" + 封面)
        对象.封面 = "音乐封面/" + 封面

    try:
        对象.full_clean()   # 复用模型里的校验（后缀白名单、二选一……）
    except Exception as 异常:
        字段错 = getattr(异常, "message_dict", None) or {}
        return _错("校验没通过。", 400, 详情={键: 值 for 键, 值 in 字段错.items()} or str(异常))

    对象.save()
    return _好(id=对象.pk, 歌名=对象.歌名, 来源=对象.来源(), 前台="/emo/?首=%d" % 对象.pk)


# ================================================================ 视频
@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 视频接口(请求):
    数据 = _读体(请求)
    if 数据 is None:
        return _错("请求体不是合法 JSON。")

    标题 = (数据.get("标题") or "").strip()
    if not 标题:
        return _错("标题不能为空。")

    B站号 = (数据.get("B站号") or "").strip()
    本地 = (数据.get("视频文件") or "").strip()
    if not B站号 and not 本地:
        return _错("B站号 和 视频文件 至少填一个。")
    if 本地 and not os.path.exists(os.path.join(settings.MEDIA_ROOT, "视频", 本地)):
        return _错("视频文件不存在，先放进 上传/视频/ 或换个已有文件。", 400, 该找的位置="上传/视频/" + 本地)

    星 = int(数据.get("推荐指数") or 4)
    if not 1 <= 星 <= 5:
        return _错("推荐指数是 1~5。")

    对象 = 推荐视频(
        标题=标题,
        B站号=B站号,
        片单=(数据.get("片单") or "").strip(),
        片长=(数据.get("片长") or "").strip(),
        一句话=(数据.get("一句话") or "")[:120],
        推荐语=数据.get("推荐语") or "",
        推荐指数=星,
        已上架=bool(数据.get("已上架", True)),
        排序=int(数据.get("排序") or 0),
    )
    if 本地:
        对象.视频文件 = "视频/" + 本地
    封面 = (数据.get("封面") or "").strip()
    if 封面:
        if not os.path.exists(os.path.join(settings.MEDIA_ROOT, "视频封面", 封面)):
            return _错("封面文件不存在，先用 /api/图片/ 传上来。", 400, 该找的位置="上传/视频封面/" + 封面)
        对象.封面 = "视频封面/" + 封面

    try:
        对象.full_clean()
    except Exception as 异常:
        字段错 = getattr(异常, "message_dict", None) or {}
        return _错("校验没通过。", 400, 详情={键: 值 for 键, 值 in 字段错.items()} or str(异常))

    对象.save()
    return _好(id=对象.pk, 标题=对象.标题, 来源=对象.来源(), 前台="/视频/?部=%d" % 对象.pk)


# ================================================================ 标签 / 留言
@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 标签接口(请求):
    数据 = _读体(请求) or {}
    名 = (数据.get("名字") or "").strip()
    if not 名:
        return _错("名字不能为空。")
    签, 新建 = 标签.objects.get_or_create(名字=名, defaults={"别名": 名.lower().replace(" ", "-")})
    return _好(id=签.pk, 名字=签.名字, 新建=新建)


@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 留言接口(请求):
    数据 = _读体(请求) or {}
    指谁 = str(数据.get("文章") or "").strip()
    内容 = (数据.get("内容") or "").strip()
    if not 指谁 or not 内容:
        return _错("文章 和 内容 都要填。")

    篇 = 文章.objects.filter(别名=指谁).first()
    if not 篇 and 指谁.isdigit():
        篇 = 文章.objects.filter(pk=int(指谁)).first()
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


# ================================================================ 图片
@csrf_exempt
@require_http_methods(["POST"])
@_要令牌
def 图片接口(请求):
    """上传一张图，存进 上传/<目录>/，返回文件名。

    目录只能是这几个：封面 / 音乐封面 / 视频封面 / 文内图。
    复用后台视图里那套落盘逻辑（会查文件头、防穿越、重名加序号）。
    """
    from .后台视图 import _落盘, 图片上限

    目录 = (请求.POST.get("目录") or "封面").strip()
    if 目录 not in {"封面", "音乐封面", "视频封面", "文内图"}:
        return _错("目录只能是：封面 / 音乐封面 / 视频封面 / 文内图。")

    相对, 错误 = _落盘(请求.FILES.get("文件"), 目录, 图片上限)
    if 错误:
        return _错(错误)
    return _好(
        文件名=os.path.basename(相对),
        相对路径=相对,
        地址=settings.MEDIA_URL + 相对,
        用法="把「文件名」填进文章的 封面，或歌曲 / 视频的 封面 字段",
    )
