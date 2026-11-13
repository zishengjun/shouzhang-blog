# -*- coding: utf-8 -*-
"""前台页面视图。所有页面都套同一个 基页.html（左侧栏 + 主区）。"""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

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
    """所有页面都要的侧栏数据（分类、标签、最新文章、统计）。"""
    请求._当前栏目 = 栏目
    数据.setdefault("前缀", 取前缀(请求))
    数据.setdefault(
        "侧栏分类",
        分类.objects.annotate(数=Count("文章集", filter=Q(文章集__已发布=True))).order_by("排序", "id"),
    )
    数据.setdefault(
        "侧栏标签",
        标签.objects.annotate(数=Count("文章集", filter=Q(文章集__已发布=True)))
        .filter(数__gt=0)
        .order_by("-数")[:20],
    )
    数据.setdefault("侧栏最新", 文章.objects.filter(已发布=True).order_by("-发布时间")[:6])
    数据.setdefault("文章总数", 文章.objects.filter(已发布=True).count())
    数据.setdefault("栏目", 栏目)
    return 数据


# ---------------------------------------------------------------- 首页
def 首页(请求):
    """满屏 hero + 下面接文章列表。"""
    qs = 文章.objects.filter(已发布=True).select_related("分类").prefetch_related("标签")
    分页 = Paginator(qs, 8)
    页 = 分页.get_page(请求.GET.get("页"))
    数据 = 带通用数据(请求, {"页": 页, "是首页": True}, 栏目="主页")
    return render(请求, "首页.html", 数据)


def 文章列表(请求):
    qs = 文章.objects.filter(已发布=True).select_related("分类").prefetch_related("标签")
    关键词 = (请求.GET.get("找") or "").strip()
    if 关键词:
        qs = qs.filter(Q(标题__icontains=关键词) | Q(正文__icontains=关键词) | Q(摘要__icontains=关键词))
    分页 = Paginator(qs, 12)
    数据 = 带通用数据(
        请求, {"页": 分页.get_page(请求.GET.get("页")), "关键词": 关键词}, 栏目="动态"
    )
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
