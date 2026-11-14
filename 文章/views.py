# -*- coding: utf-8 -*-
"""前台页面视图。所有页面都套同一个 基页.html（左侧栏 + 主区）。"""
import re

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import 分类, 友链, 留言, 文章, 标签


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


# 拼图的块节奏。
# 为什么按「位置」定尺寸而不是按内容：
#   内容长短参差，按内容排会得到忽大忽小、毫无韵律的拼图。
#   按固定节奏排，整面墙有起伏但不乱 —— 参考 blog.zhheo.com 的做法：
#   第一行「大块 + 小块」，第二行「两半」，第三行「三块」，交替下去。
#
# 12 栅格里：
#   大 = 8 列（占 2/3 宽）   小 = 4 列
#   半 = 6 列（正好一半）     三 = 4 列（三块并排）
块节奏 = [
    "块-大",
    "块-小",
    "块-半",
    "块-半",
    "块-三",
    "块-三",
    "块-三",
    "块-半",
    "块-半",
    "块-大",
    "块-小",
]

# 色块用的配色。没有封面的文章会做成纯色排版块，
# 颜色从标题哈希里稳定地取，同一篇永远同一个色。
色板 = [
    ("#8b7cf6", "#6f8cf6"),  # 紫 → 蓝
    ("#f472b6", "#c084fc"),  # 粉 → 紫
    ("#34d399", "#22d3ee"),  # 绿 → 青
    ("#fbbf24", "#f97316"),  # 黄 → 橙
    ("#60a5fa", "#38bdf8"),  # 蓝 → 天蓝
    ("#f87171", "#fb923c"),  # 红 → 橙
    ("#a78bfa", "#f0abfc"),  # 淡紫 → 淡粉
    ("#2dd4bf", "#4ade80"),  # 青 → 绿
]


def 排拼图(条目们):
    """给每篇文章套上拼图块尺寸和配色。

    规则：
      · 顺序不动 —— 文章还是按发布时间排，改顺序等于篡改时间线
      · 尺寸按「位置」循环取节奏
      · 没有封面的做成色块（纯色渐变 + 大首字），配色由标题哈希决定
      · 有封面的块显示图片，罩一层同色系的暗渐变保证白字可读
    """
    import hashlib

    结果 = []
    for i, 篇 in enumerate(条目们):
        尺寸类 = 块节奏[i % len(块节奏)]
        色块 = not 篇.封面

        种子 = int(hashlib.md5(篇.标题.encode("utf-8")).hexdigest()[:8], 16)
        色1, 色2 = 色板[种子 % len(色板)]

        结果.append(
            {
                "篇": 篇,
                "尺寸类": 尺寸类,
                "色块": 色块,
                "色1": 色1,
                "色2": 色2,
                "首字": (篇.标题 or "文")[0],
            }
        )
    return 结果


def 文章列表(请求):
    # annotated 一次算好评论数，别在模板里对每篇再 count 一次（N+1 查询）
    # 排序显式写出来：Paginator 遇到无序 queryset 会警告，而且翻页顺序会飘
    qs = (
        文章.objects.filter(已发布=True)
        .select_related("分类")
        .prefetch_related("标签")
        .annotate(评论数=Count("留言集", filter=Q(留言集__已通过=True)))
        .order_by("-置顶", "-发布时间")
    )
    关键词 = (请求.GET.get("找") or "").strip()
    if 关键词:
        qs = qs.filter(Q(标题__icontains=关键词) | Q(正文__icontains=关键词) | Q(摘要__icontains=关键词))
    分页 = Paginator(qs, 12)
    页对象 = 分页.get_page(请求.GET.get("页"))
    数据 = 带通用数据(
        请求, {"页": 页对象, "关键词": 关键词}, 栏目="动态"
    )
    数据.update(右侧栏数据())

    # 模板里第一篇要单独做成「头条」，网格从第二篇开始。
    # 在视图里切好再交给模板，比在模板里用 forloop.first 跳过干净 ——
    # 后者会留下空网格单元（踩过）。
    列表 = list(页对象.object_list)
    数据["拼图"] = 排拼图(列表)

    return render(请求, "列表.html", 数据)


def 动态(请求):
    """短想法、碎碎念，比文章轻。先用文章里标了「动态」分类的顶上。"""
    qs = (
        文章.objects.filter(已发布=True, 分类__别名__in=["动态", "emo"])
        .select_related("分类")
        .order_by("-发布时间")
    )
    分页 = Paginator(qs, 20)
    数据 = 带通用数据(请求, {"页": 分页.get_page(请求.GET.get("页"))}, 栏目="动态")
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

    数据 = 带通用数据(
        请求,
        {
            "文章": 对象,
            "留言集": 对象.留言集.filter(已通过=True),
            "上一篇": 对象.上一篇(),
            "下一篇": 对象.下一篇(),
        },
        栏目=对象.分类.别名 if 对象.分类 else "主页",
    )
    return render(请求, "文章.html", 数据)


def 分类页(请求, 别名):
    分类对象 = get_object_or_404(分类, 别名=别名)
    qs = (
        文章.objects.filter(已发布=True, 分类=分类对象)
        .select_related("分类")
        .prefetch_related("标签")
    )
    分页 = Paginator(qs, 12)
    数据 = 带通用数据(
        请求,
        {"页": 分页.get_page(请求.GET.get("页")), "分类对象": 分类对象},
        栏目=分类对象.别名,
    )
    return render(请求, "分类.html", 数据)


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
    数据 = 带通用数据(请求, {}, 栏目="视频")
    return render(请求, "占位.html", dict(数据, 字样="视频推荐", 说明="这里以后放我推荐的视频。"))


def 商店(请求):
    数据 = 带通用数据(请求, {}, 栏目="商店")
    return render(请求, "占位.html", dict(数据, 字样="网站商店", 说明="这里以后放我自己做的小东西。"))


def emo(请求):
    数据 = 带通用数据(请求, {}, 栏目="emo")
    return render(请求, "占位.html", dict(数据, 字样="emo时间", 说明="心情不好的时候写两句的地方。"))


# ---------------------------------------------------------------- 留言
def 提交留言(请求, 别名):
    对象 = get_object_or_404(文章, 别名=别名)
    if 请求.method != "POST":
        return redirect(对象.网址())

    昵称 = (请求.POST.get("昵称") or "").strip()[:40]
    内容 = (请求.POST.get("内容") or "").strip()[:2000]
    邮箱 = (请求.POST.get("邮箱") or "").strip()[:200]

    if not 昵称 or not 内容:
        messages.error(请求, "昵称和内容都要填。")
        return redirect(对象.网址())

    留言.objects.create(
        文章=对象,
        昵称=昵称,
        邮箱=邮箱,
        内容=内容,
        已通过=False,
        来源IP=_取IP(请求),
    )
    messages.success(请求, "留言收到了，等我看过就会显示出来。")
    return redirect(对象.网址())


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
