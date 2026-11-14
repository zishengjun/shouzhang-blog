# -*- coding: utf-8 -*-
"""前台页面视图。所有页面都套同一个 基页.html（左侧栏 + 主区）。"""
import re

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import 分类, 友链, 推荐视频, 歌曲, 留言, 文章, 标签


def 取前缀(请求):
    """当前站的 URL 前缀：本地直跑是空串，走 site-run.py/隧道时是 /zisheng。"""
    前缀 = (请求.META.get("SCRIPT_NAME") or "").rstrip("/")
    if not 前缀:
        头 = 请求.META.get("HTTP_X_FORWARDED_PREFIX", "") or ""
        if 头.startswith("/"):
            前缀 = 头.rstrip("/")
    return 前缀


def 带通用数据(请求, 数据, 栏目=""):
    """所有页面都要的通用数据。

    注意：这里**不算分类/标签列表**。
    侧栏只放导航，不放内容索引 —— 分类是「我的动态」页那种地方的事，
    塞进侧栏既重复又要把侧栏撑出滚动条。这些查询之前每次请求都白跑一遍。
    """
    请求._当前栏目 = 栏目
    数据.setdefault("前缀", 取前缀(请求))
    数据.setdefault("栏目", 栏目)
    # 模板里统一用「请求.user」判断身份。Django 只提供 request / user 这两个名字，
    # 不提供中文的「请求」，所以这里显式塞进去 —— 侧栏底部要按身份换链接。
    数据.setdefault("请求", 请求)
    return 数据


def 右侧栏数据():
    """列表页右侧小部件要的统计。

    为什么不放在 带通用数据 里：这些是全表聚合（count / sum），
    开销不小，而只有列表页用得上。按需算比每个请求都算划算。
    """
    from django.db.models import Sum

    已发布 = 文章.objects.filter(已发布=True)
    最早 = 已发布.order_by("发布时间").values_list("发布时间", flat=True).first()
    最晚 = 已发布.order_by("-发布时间").values_list("发布时间", flat=True).first()

    # 全站字数：拿正文长度求和。中文按字算，去掉空白更接近「字数」的含义。
    # 用循环而不是 DB 的 Length()：MySQL 的 CHAR_LENGTH 会把换行也算进去，
    # 而且这里只跑一次，文章量不大，循环更直观也不会出错。
    全站字数 = 0
    for 正文 in 已发布.values_list("正文", flat=True):
        全站字数 += len(re.sub(r"\s", "", 正文 or ""))

    建站 = 最早.date() if 最早 else timezone.datetime.now().date()

    # 注意：项目 settings 里 USE_TZ = False，数据库里存的是 naive datetime。
    # 这种情况下不能用 timezone.localdate()（它会去给 naive 时间加时区然后报
    # "localtime() cannot be applied to a naive datetime"），直接取 .date() 就行。
    今天 = timezone.datetime.now().date()

    return {
        "全站文章数": 已发布.count(),
        "全站评论数": 留言.objects.filter(已通过=True).count(),
        "建站日期": 建站,
        "建站天数": (今天 - 建站).days,
        "全站字数": 全站字数,
        "最后更新": 最晚,
        "分类们": 分类.objects.annotate(
            数=Count("文章集", filter=Q(文章集__已发布=True))
        ).order_by("排序", "id"),
        "标签们": 标签.objects.annotate(
            数=Count("文章集", filter=Q(文章集__已发布=True))
        )
        .filter(数__gt=0)
        .order_by("-数")[:16],
    }


# ---------------------------------------------------------------- 首页
def 首页(请求):
    """封面页：满屏大图 + 两个入口。

    这里刻意不查文章列表 —— 首页是门面，文章在「我的主页」（/文章/）里。
    之前试过往首页下面接列表，用户明确说首页只要封面。
    """
    数据 = 带通用数据(请求, {"是首页": True}, 栏目="首页")
    return render(请求, "首页.html", 数据)


# ================================================================ 梦夏手帐
# 「我的主页」和「我的动态」共用的手帐装饰参数。
#
# 拍立得的倾角、胶带颜色都按「位置」循环取，不随机：
#   随机的话每次刷新都在晃，像没贴稳；按固定节奏排，整面墙有手贴的随意感，
#   但同一页每次打开都是同一个样子。
拍立得倾角 = ["-1.8deg", "1.2deg", "-0.6deg", "1.6deg", "-1.1deg", "0.7deg", "-1.4deg", "1.9deg"]
胶带色们 = ["薄荷", "樱粉", "柠檬", "天蓝", "薰衣草", "杏橙"]
胶带位置们 = ["胶带中", "胶带左", "胶带右", "胶带中", "胶带右", "胶带左", "胶带中"]
星期名 = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]

# 每页 13 篇：第一页 1 篇做「头条」+ 12 篇贴成 3×4 的拍立得墙，正好填满不留空洞
主页每页篇数 = 13


def 贴拍立得(条目们, 起始序号=1):
    """给每篇文章配上拍立得的倾角、胶带色和胶带位置。"""
    结果 = []
    for 序, 篇 in enumerate(条目们):
        结果.append(
            {
                "篇": 篇,
                "倾角": 拍立得倾角[序 % len(拍立得倾角)],
                "胶带色": 胶带色们[序 % len(胶带色们)],
                "胶带位置": 胶带位置们[序 % len(胶带位置们)],
                "编号": 起始序号 + 序,
            }
        )
    return 结果


def 今日手帐抬头():
    """页眉上那行「2026.11.14 · 星期六」。USE_TZ=False，直接取本地时间。"""
    现在 = timezone.datetime.now()
    return {"今日": 现在, "今日星期": 星期名[现在.weekday()]}


def 人生倒计时(现在=None):
    """主页右栏那张「人生倒计时」小卡：今天 / 这周 / 本月 / 今年过去了多少。

    只算「已经过去的比例」，不猜寿命 —— 猜寿命既不准也不吉利。
    每周从周一算起（和页眉的星期名一致）。
    """
    import calendar

    现在 = 现在 or timezone.datetime.now()

    # 今天：按 24 小时算
    今日已过 = 现在.hour + 现在.minute / 60
    本月天数 = calendar.monthrange(现在.year, 现在.month)[1]
    今年天数 = 366 if calendar.isleap(现在.year) else 365

    # 「已经过去」一律按走完的整块算，文字和进度条同一个口径：
    #   文字写「过去 13 天」条就是 13/30，写「过去 10 个月」条就是 10/12。
    #   一开始我文字取「第几天」、条却按「已过天数」算，两边对不上（踩过）。
    本月已过 = 现在.day - 1 + 今日已过 / 24
    今年已过月 = 现在.month - 1

    return {
        "今天小时": 现在.hour,
        "今天比": round(今日已过 / 24 * 100),
        # 本周：周一开头。周六就说「过去 6 天」（周一~周六），周日说完 7 天
        "本周天": 现在.weekday() + 1,
        "本周比": round((现在.weekday() + 今日已过 / 24) / 7 * 100),
        "本月天": 现在.day,
        "本月比": round(本月已过 / 本月天数 * 100),
        "今年月": 现在.month,
        "今年比": round(今年已过月 / 12 * 100),
        "今年剩天": 今年天数 - 现在.timetuple().tm_yday,
    }


def 拼查询串(参数们, **改动):
    """保留当前筛选条件、只改其中一项，拼成 ?a=1&b=2。翻页链接要用。"""
    from urllib.parse import urlencode

    新 = {键: 值 for 键, 值 in 参数们.items() if 值}
    for 键, 值 in 改动.items():
        if 值:
            新[键] = 值
        else:
            新.pop(键, None)
    return ("?" + urlencode(新)) if 新 else "?"


def 文章列表(请求):
    """我的主页：博客的主入口。

    筛选全部在这一页里就地完成（?类= 分类、?签= 标签、?年= 年份、?找= 关键词），
    不跳去单独的分类页 —— 这样左侧栏始终停在「我的主页」，读者不会迷路。
    """
    # annotated 一次算好评论数，别在模板里对每篇再 count 一次（N+1 查询）
    # 排序显式写出来：Paginator 遇到无序 queryset 会警告，而且翻页顺序会飘
    qs = (
        文章.objects.filter(已发布=True)
        .select_related("分类")
        .prefetch_related("标签")
        .annotate(评论数=Count("留言集", filter=Q(留言集__已通过=True)))
        .order_by("-置顶", "-发布时间")
    )

    关键词 = (请求.GET.get("找") or "").strip()[:60]
    类别名 = (请求.GET.get("类") or "").strip()
    签别名 = (请求.GET.get("签") or "").strip()
    年份 = (请求.GET.get("年") or "").strip()

    当前分类 = 分类.objects.filter(别名=类别名).first() if 类别名 else None
    当前标签 = 标签.objects.filter(别名=签别名).first() if 签别名 else None
    if not 年份.isdigit():
        年份 = ""

    if 关键词:
        qs = qs.filter(Q(标题__icontains=关键词) | Q(正文__icontains=关键词) | Q(摘要__icontains=关键词))
    if 当前分类:
        qs = qs.filter(分类=当前分类)
    if 当前标签:
        qs = qs.filter(标签=当前标签)
    if 年份:
        qs = qs.filter(发布时间__year=int(年份))

    分页 = Paginator(qs, 主页每页篇数)
    页对象 = 分页.get_page(请求.GET.get("页"))
    在筛选 = bool(关键词 or 当前分类 or 当前标签 or 年份)

    # 只有「第一页 + 没筛选」才单独拎出一篇当头条；
    # 在视图里切好再交给模板，比模板里 forloop.first 跳过干净（后者会留空格子，踩过）
    列表 = list(页对象.object_list)
    头条 = None
    if 页对象.number == 1 and not 在筛选 and 列表:
        头条 = 列表.pop(0)

    起始序号 = (页对象.number - 1) * 主页每页篇数 + (2 if 头条 else 1)

    当前参数 = {
        "找": 关键词,
        "类": 当前分类.别名 if 当前分类 else "",
        "签": 当前标签.别名 if 当前标签 else "",
        "年": 年份,
    }

    数据 = 带通用数据(
        请求,
        {
            "页": 页对象,
            "关键词": 关键词,
            "当前分类": 当前分类,
            "当前标签": 当前标签,
            "当前年份": 年份,
            "在筛选": 在筛选,
            "头条": 头条,
            "拍立得们": 贴拍立得(列表, 起始序号),
            "上页串": 拼查询串(当前参数, 页=页对象.previous_page_number()) if 页对象.has_previous() else "",
            "下页串": 拼查询串(当前参数, 页=页对象.next_page_number()) if 页对象.has_next() else "",
        },
        栏目="主页",
    )
    数据.update(右侧栏数据())
    数据.update(今日手帐抬头())
    数据["倒计时"] = 人生倒计时()
    字数 = 数据["全站字数"]
    数据["字数显示"] = ("%.1f 万" % (字数 / 10000)) if 字数 >= 10000 else ("%d" % 字数)
    数据["年份计数"] = _按年计数()
    数据["年份最多"] = max([数 for _, 数 in 数据["年份计数"]] or [1])
    return render(请求, "列表.html", 数据)


def _按年计数():
    """[(2026, 1), (2025, 4), …]，右侧「归档」用。"""
    计数 = {}
    for 时间 in 文章.objects.filter(已发布=True).values_list("发布时间", flat=True):
        计数[时间.year] = 计数.get(时间.year, 0) + 1
    return sorted(计数.items(), reverse=True)


# ---------------------------------------------------------------- 我的动态
# 短到这个字数以内的文章，在动态里整段展开成「碎碎念」，不再当长文处理
碎碎念字数上限 = 320
碎碎念分类 = {"动态", "emo", "韵律之拾"}
动态每页条数 = 18


def _写作足迹(时间们):
    """年 × 12 个月的格子，每格是那个月写了几篇。像 GitHub 的贡献墙。"""
    计数 = {}
    for 时间 in 时间们:
        计数[(时间.year, 时间.month)] = 计数.get((时间.year, 时间.month), 0) + 1
    if not 计数:
        return [], 0
    最多 = max(计数.values())
    年们 = sorted({年 for 年, _ in 计数}, reverse=True)
    行们 = []
    for 年 in 年们:
        格们 = []
        for 月 in range(1, 13):
            数 = 计数.get((年, 月), 0)
            # 深浅分 0~4 五档：0 是空格，其余按比例
            档 = 0 if 数 == 0 else min(4, 1 + int((数 - 1) * 4 / max(1, 最多)))
            格们.append({"月": 月, "数": 数, "档": 档})
        行们.append({"年": 年, "格们": 格们, "合计": sum(格["数"] for 格 in 格们)})
    return 行们, 最多


def _本月月历(文章时间们):
    """本月的手绘月历：一周一行，周一开头；今天画红圈，写过文章的日子点墨点。"""
    import calendar

    今天 = timezone.datetime.now().date()
    写过的日子 = {时间.day for 时间 in 文章时间们 if 时间.year == 今天.year and 时间.month == 今天.month}
    周们 = []
    for 一周 in calendar.Calendar(firstweekday=0).monthdayscalendar(今天.year, 今天.month):
        周们.append([
            {"日": 日, "今天": 日 == 今天.day, "写过": 日 in 写过的日子, "周末": 序 >= 5}
            for 序, 日 in enumerate(一周)
        ])
    return {"年": 今天.year, "月": 今天.month, "周们": 周们, "本月篇数": len([
        时间 for 时间 in 文章时间们 if 时间.year == 今天.year and 时间.month == 今天.month
    ])}


def 动态(请求):
    """我的动态：一条时间线，把「写了什么」「想了什么」「谁来过」串在一起。

    之前只取「动态 / emo」分类，可这两个分类一篇都没有，页面永远是空的。
    现在三种条目混排，按时间倒序：
      · 碎碎念：动态/emo/韵律之拾 分类，或正文很短的 —— 整段展开
      · 新文章：其余文章 —— 一张小剪报，点进去读
      · 留言：审核通过的留言 —— 「谁在哪篇说了什么」
    """
    from 站点.工具 import 做摘要

    条目们 = []
    for 篇 in 文章.objects.filter(已发布=True).select_related("分类").order_by("-发布时间"):
        正文长 = len(re.sub(r"\s", "", 篇.正文 or ""))
        是碎碎念 = (篇.分类 and 篇.分类.别名 in 碎碎念分类) or 正文长 <= 碎碎念字数上限
        条目们.append(
            {
                "种类": "碎碎念" if 是碎碎念 else "文章",
                "时间": 篇.发布时间,
                "篇": 篇,
                "全文": 做摘要(篇.正文, 长度=360) if 是碎碎念 else "",
            }
        )
    for 条 in 留言.objects.filter(已通过=True, 文章__已发布=True).select_related("文章").order_by("-创建时间")[:200]:
        条目们.append({"种类": "留言", "时间": 条.创建时间, "留言": 条, "篇": 条.文章})

    条目们.sort(key=lambda 项: 项["时间"], reverse=True)

    分页 = Paginator(条目们, 动态每页条数)
    页对象 = 分页.get_page(请求.GET.get("页"))

    # 给本页条目标上「是不是这个月的第一条」，模板用它插月份分隔胶带
    上一个月 = None
    本页条目 = []
    for 序, 项 in enumerate(页对象.object_list):
        月键 = (项["时间"].year, 项["时间"].month)
        项 = dict(项, 新月份=(月键 != 上一个月), 星期=星期名[项["时间"].weekday()],
                 倾角=拍立得倾角[序 % len(拍立得倾角)], 胶带色=胶带色们[序 % len(胶带色们)])
        上一个月 = 月键
        本页条目.append(项)

    文章时间们 = list(文章.objects.filter(已发布=True).values_list("发布时间", flat=True))
    足迹, _ = _写作足迹(文章时间们)
    最早 = min(文章时间们) if 文章时间们 else None

    数据 = 带通用数据(
        请求,
        {
            "页": 页对象,
            "动态们": 本页条目,
            "足迹": 足迹,
            "动态总数": len(条目们),
            "碎碎念数": sum(1 for 项 in 条目们 if 项["种类"] == "碎碎念"),
            "长文数": sum(1 for 项 in 条目们 if 项["种类"] == "文章"),
            "留言条数": sum(1 for 项 in 条目们 if 项["种类"] == "留言"),
            "最早足迹": 最早,
            "建站天数": (timezone.datetime.now().date() - 最早.date()).days if 最早 else 0,
            "月历": _本月月历(文章时间们),
            "最近更新": max(文章时间们) if 文章时间们 else None,
        },
        栏目="动态",
    )
    数据.update(今日手帐抬头())
    return render(请求, "动态.html", 数据)


def 文章页(请求, 别名):
    对象 = get_object_or_404(
        文章.objects.select_related("分类").prefetch_related("标签"), 别名=别名
    )
    if not 对象.已发布 and not 请求.user.is_staff:
        messages.warning(请求, "这篇还是草稿，先登录再看。")
        return redirect("登录")

    # 浏览量：同一会话只算一次，别刷一次涨一次
    看过 = 请求.session.get("看过", [])
    if 对象.pk not in 看过:
        文章.objects.filter(pk=对象.pk).update(浏览量=对象.浏览量 + 1)
        对象.浏览量 += 1
        看过.append(对象.pk)
        请求.session["看过"] = 看过[-200:]

    # 正文只渲染一次：模板要用，目录也要从里面抽，别让 Markdown 跑两遍
    正文网页 = 对象.正文网页()

    # 点赞：总数 + 当前这个人赞过没有（没登录就只显示总数）
    点赞集 = 对象.点赞集.all()
    我赞过 = 请求.user.is_authenticated and 点赞集.filter(用户=请求.user).exists()

    数据 = 带通用数据(
        请求,
        {
            "文章": 对象,
            "正文网页": 正文网页,
            "目录": _抽目录(正文网页),
            "本篇字数": len(re.sub(r"\s", "", 对象.正文 or "")),
            "发布星期": 星期名[对象.发布时间.weekday()],
            "留言集": 对象.留言集.filter(已通过=True),
            "上一篇": 对象.上一篇(),
            "下一篇": 对象.下一篇(),
            "赞数": 点赞集.count(),
            "我赞过": 我赞过,
        },
        # 文章是「我的主页」里翻开的一页，侧栏书签停在「我的主页」
        栏目="主页",
    )
    return render(请求, "文章.html", 数据)


_标题式 = re.compile(r'<h([23])[^>]*\bid="([^"]+)"[^>]*>(.*?)</h\1>', re.S)


def _抽目录(正文网页):
    """从渲染好的正文里抽出二、三级标题（Markdown 的 toc 扩展已经给它们配好了 id）。"""
    目录 = []
    for 级, 锚, 内容 in _标题式.findall(正文网页 or ""):
        文字 = re.sub(r"<[^>]+>", "", 内容).strip()
        if 文字:
            目录.append({"级": int(级), "锚": 锚, "字": 文字})
    return 目录


def 分类页(请求, 别名):
    分类对象 = get_object_or_404(分类, 别名=别名)

    # 点父分类时，把子分类的文章也带出来 —— 否则「考研英语学习」点进去是空的，
    # 文章都挂在它的子分类「考研单词」下面。
    范围 = [类.pk for 类 in 分类对象.子孙们()]
    qs = (
        文章.objects.filter(已发布=True, 分类__in=范围)
        .select_related("分类")
        .prefetch_related("标签")
        .order_by("-置顶", "-发布时间")
    )
    分页 = Paginator(qs, 12)
    页对象 = 分页.get_page(请求.GET.get("页"))

    数据 = 带通用数据(
        请求,
        {
            "页": 页对象,
            "分类对象": 分类对象,
            # 面包屑：从顶级一路到当前，模板里「A / B」显示
            "上级链": _上级链(分类对象),
            "子分类们": 分类对象.子分类.all(),
            # 拍立得墙：和主页同一套贴法（倾角、胶带色按位置循环）
            "拍立得们": 贴拍立得(list(页对象.object_list)),
        },
        栏目=分类对象.别名,
    )
    数据.update(今日手帐抬头())
    return render(请求, "分类.html", 数据)


def _上级链(分类对象):
    """从顶级到当前的顺序，给面包屑用。"""
    链 = [分类对象]
    上 = 分类对象.上级
    层 = 0
    while 上 is not None and 层 < 10:
        链.insert(0, 上)
        上 = 上.上级
        层 += 1
    return 链


def 标签页(请求, 别名):
    标签对象 = get_object_or_404(标签, 别名=别名)
    qs = (
        文章.objects.filter(已发布=True, 标签=标签对象)
        .select_related("分类")
        .prefetch_related("标签")
    )
    分页 = Paginator(qs, 12)
    数据 = 带通用数据(
        请求,
        {"页": 分页.get_page(请求.GET.get("页")), "标签对象": 标签对象},
        栏目="主页",
    )
    return render(请求, "标签.html", 数据)


# ---------------------------------------------------------------- 其它页
def 关于(请求):
    数据 = 带通用数据(请求, {}, 栏目="关于")
    return render(请求, "关于.html", 数据)


def 友链页(请求):
    数据 = 带通用数据(请求, {"友链们": 友链.objects.all()}, 栏目="关于")
    return render(请求, "友链.html", 数据)


def 视频(请求):
    """视频推荐 = 梦夏放映室：胶片银幕 + 电影票 + 录像带片单。

    没有 JS 也能用：每盒录像带都是 ?部=编号 的链接，服务端直接把那部放上银幕；
    有 JS 时点录像带不刷新页面，直接换片。
    """
    片们 = list(推荐视频.objects.filter(已上架=True))
    当前 = _按编号挑(片们, 请求.GET.get("部"))
    清单 = [
        {
            "编号": 片.pk,
            "标题": 片.标题,
            "片单": 片.片单,
            "片长": 片.片长,
            "一句话": 片.短推荐(),
            "感慨们": 片.感慨段落们(),
            "推荐语": 片.推荐语,
            "推荐指数": 片.推荐指数,
            "封面": 片.封面.url if 片.封面 else "",
            "本地": 片.视频文件.url if 片.视频文件 else "",
            "B站号": "" if 片.视频文件 else 片.B站号,
        }
        for 片 in 片们
    ]
    数据 = 带通用数据(
        请求,
        {
            "片们": 片们,
            "当前片": 当前,
            "片单们": _计数(片.片单 for 片 in 片们 if 片.片单),
            "放映清单": 清单,
            "片拍立得": 贴拍立得(片们),
            "星位": range(1, 6),
            "五星数": sum(1 for 片 in 片们 if 片.推荐指数 == 5),
            "本地片数": sum(1 for 片 in 片们 if 片.视频文件),
            "B站片数": sum(1 for 片 in 片们 if not 片.视频文件),
            "最近添片": max((片.添加时间 for 片 in 片们), default=None),
        },
        栏目="视频",
    )
    数据.update(今日手帐抬头())
    return render(请求, "视频.html", 数据)


def 商店(请求):
    数据 = 带通用数据(请求, {}, 栏目="商店")
    return render(请求, "占位.html", dict(数据, 字样="网站商店", 说明="这里以后放我自己做的小东西。"))


def emo(请求):
    """emo时间 = 深夜音乐台：黑胶唱片机 + 歌词卡 + 磁带歌单。

    和放映室一样：没有 JS 时磁带是 ?首=编号 的链接；有 JS 时点磁带直接换歌。
    """
    歌们 = list(歌曲.objects.filter(已上架=True))
    当前 = _按编号挑(歌们, 请求.GET.get("首"))
    清单 = [
        {
            "编号": 歌.pk,
            "歌名": 歌.歌名,
            "歌手": 歌.歌手,
            "心情": 歌.心情,
            "想说的话": 歌.想说的话,
            "封面": 歌.封面.url if 歌.封面 else "",
            "本地": 歌.音频.url if 歌.音频 else "",
            "网易云": "" if 歌.音频 else 歌.网易云编号,
        }
        for 歌 in 歌们
    ]
    数据 = 带通用数据(
        请求,
        {
            "歌们": 歌们,
            "当前歌": 当前,
            "心情们": _计数(歌.心情 for 歌 in 歌们 if 歌.心情),
            "播放清单": 清单,
            "歌拍立得": 贴拍立得(歌们),
            "本地数": sum(1 for 歌 in 歌们 if 歌.音频),
            "网易云数": sum(1 for 歌 in 歌们 if not 歌.音频),
            "最早添歌": min((歌.添加时间 for 歌 in 歌们), default=None),
            "最近添歌": max((歌.添加时间 for 歌 in 歌们), default=None),
        },
        栏目="emo",
    )
    数据.update(今日手帐抬头())
    return render(请求, "emo.html", 数据)


def _按编号挑(对象们, 编号):
    """?首=3 / ?部=3 指定的那一个；没指定或找不到就第一个。"""
    if 编号 and str(编号).isdigit():
        for 对象 in 对象们:
            if 对象.pk == int(编号):
                return 对象
    return 对象们[0] if 对象们 else None


def _计数(值们):
    """按第一次出现的顺序数一数：[{"名": "深夜", "数": 2}, …]。索引贴上要显示每类几首 / 几部。"""
    结果 = []
    for 值 in 值们:
        for 项 in 结果:
            if 项["名"] == 值:
                项["数"] += 1
                break
        else:
            结果.append({"名": 值, "数": 1})
    return 结果


# ---------------------------------------------------------------- 留言
def 提交留言(请求, 别名):
    对象 = get_object_or_404(文章, 别名=别名)
    if 请求.method != "POST":
        return redirect(对象.网址() + "#留言簿")

    昵称 = (请求.POST.get("昵称") or "").strip()[:40]
    内容 = (请求.POST.get("内容") or "").strip()[:2000]
    邮箱 = (请求.POST.get("邮箱") or "").strip()[:200]

    # 登录过的访客：昵称默认取账号名；站长自己的留言直接通过，不用自己审自己
    作者 = 请求.user if 请求.user.is_authenticated else None
    if 作者 and not 昵称:
        昵称 = 作者.username
    if 作者 and not 邮箱:
        邮箱 = 作者.email or ""

    if not 昵称 or not 内容:
        messages.error(请求, "昵称和内容都要填。")
        return redirect(对象.网址() + "#留言簿")

    # 留言限流：同 IP 10 分钟最多 10 条。
    # 就算全都要审核，也不能让脚本一分钟灌几百条把后台撑爆。
    from . import 限流

    能, 等 = 限流.还能试吗("留言", 请求, 10, 600)
    if not 能:
        messages.error(请求, "留言太频繁了，歇 %d 分钟再来吧。" % max(1, 等 // 60))
        return redirect(对象.网址() + "#留言簿")
    限流.数一下("留言", 请求, 10, 600)

    是站长 = bool(作者 and 作者.is_staff)
    留言.objects.create(
        文章=对象,
        作者=作者,
        昵称=昵称,
        邮箱=邮箱,
        内容=内容,
        # 站长发言不用审；访客的照旧等审核，挡垃圾评论
        已通过=是站长,
        来源IP=_取IP(请求),
    )
    if 是站长:
        messages.success(请求, "留言已经贴上墙了。")
    else:
        messages.success(请求, "留言收到了，等我看过就会显示出来。")
    return redirect(对象.网址() + "#留言簿")


def _取IP(请求):
    转发 = 请求.META.get("HTTP_X_FORWARDED_FOR", "")
    if 转发:
        return 转发.split(",")[0].strip()[:45]
    return (请求.META.get("REMOTE_ADDR") or "")[:45] or None


# ---------------------------------------------------------------- 杂项
def robots(请求):
    前缀 = 取前缀(请求)
    行们 = [
        "User-agent: *",
        "Allow: /",
        "Disallow: %s/后台/" % 前缀,
        "Disallow: %s/登录/" % 前缀,
        "",
        "Sitemap: https://%s%s/sitemap.xml" % (请求.get_host(), 前缀),
    ]
    return HttpResponse("\n".join(行们), content_type="text/plain; charset=utf-8")


def sitemap(请求):
    from django.utils import timezone

    前缀 = 取前缀(请求)
    主机 = 请求.get_host()
    行们 = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for 对象 in 文章.objects.filter(已发布=True).order_by("-发布时间")[:500]:
        行们.append(
            "<url><loc>https://%s%s%s</loc><lastmod>%s</lastmod></url>"
            % (主机, 前缀, 对象.网址(), 对象.修改时间.strftime("%Y-%m-%d"))
        )
    行们.append("</urlset>")
    return HttpResponse("\n".join(行们), content_type="application/xml; charset=utf-8")
