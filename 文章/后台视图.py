# -*- coding: utf-8 -*-
"""写作后台。不用 Django admin，自己做一套和前台同风格的界面。

为什么不用 admin：
    用户要的是 Typecho/Purple 那种「数据卡 + 侧栏分组 + Markdown 编辑器」
    的后台。admin 是给数据库管理员用的，长不出这个样。
    admin 还留着（/后台/），两者并存，互不影响。
"""
import json
import re

from django.contrib import messages
from django.contrib.auth import authenticate, login as 登录, logout as 退出
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

import 配置 as 本机配置
from .models import 分类, 友链, 留言, 文章, 标签


def 要登录(视图):
    """没登录就跳我们自己的登录页（不是 admin 的）。

    跳转用 reverse() 而不是拼 "/写/登录/"，这样部署在 /zisheng/ 前缀下
    也能跳到正确地址（reverse 会自动带上脚本前缀）。
    """

    def 包装(请求, *参数, **关键字):
        if not 请求.user.is_authenticated:
            # get_full_path() 返回的已经是百分号编码好的路径，不能再 quote 一次，
            # 否则 /写/ 会变成 %25E5%2586%2599（双重编码），跳回来就是 404。（踩过）
            return redirect(reverse("后台登录") + "?下一步=" + 请求.get_full_path())
        return 视图(请求, *参数, **关键字)

    包装.__name__ = 视图.__name__
    return 包装


# ================================================================ 登录
def _安全的下一步(值):
    """只允许站内路径，避免 ?下一步=https://坏站点 把人带走（开放重定向）。

    //evil.com 和 /\evil.com 都会被浏览器当成另一个站，所以也要挡。
    """
    值 = (值 or "").strip()
    if 值.startswith("/") and not 值.startswith("//") and not 值.startswith("/\\"):
        return 值
    return ""


def 后台登录(请求):
    if 请求.user.is_authenticated:
        return redirect("后台首页")

    下一步 = _安全的下一步(请求.GET.get("下一步") or 请求.POST.get("下一步"))
    错误 = ""
    if 请求.method == "POST":
        用户名 = (请求.POST.get("username") or "").strip()
        密码 = 请求.POST.get("password") or ""
        用户 = authenticate(请求, username=用户名, password=密码)
        if 用户 is not None and 用户.is_staff:
            登录(请求, 用户)
            return redirect(下一步 or "后台首页")
        错误 = "用户名或密码不对" if 用户 is None else "这个账号没有后台权限"

    return render(请求, "后台登录.html", {"错误": 错误, "下一步": 下一步})


def 后台退出(请求):
    退出(请求)
    return redirect("后台登录")


# ================================================================ 首页
@要登录
def 后台首页(请求):
    现在 = timezone.now()
    统计 = {
        "文章总数": 文章.objects.count(),
        "已发布": 文章.objects.filter(已发布=True).count(),
        "草稿": 文章.objects.filter(已发布=False).count(),
        "评论总数": 留言.objects.count(),
        "待审核": 留言.objects.filter(已通过=False).count(),
        "分类总数": 分类.objects.count(),
        "标签总数": 标签.objects.count(),
        "本月新文": 文章.objects.filter(
            创建时间__year=现在.year, 创建时间__month=现在.month
        ).count(),
    }
    数据 = {
        "统计": 统计,
        "最近文章": 文章.objects.select_related("分类").order_by("-创建时间")[:6],
        "最近留言": 留言.objects.select_related("文章").order_by("-创建时间")[:5],
        "后台栏目": "首页",
    }
    return render(请求, "后台首页.html", 数据)


# ================================================================ 文章
@要登录
def 文章管理(请求):
    关键词 = (请求.GET.get("找") or "").strip()
    状态 = 请求.GET.get("状态") or ""
    qs = 文章.objects.select_related("分类").prefetch_related("标签").order_by("-创建时间")

    if 关键词:
        qs = qs.filter(Q(标题__icontains=关键词) | Q(正文__icontains=关键词))
    if 状态 == "已发布":
        qs = qs.filter(已发布=True)
    elif 状态 == "草稿":
        qs = qs.filter(已发布=False)
    elif 状态 == "置顶":
        qs = qs.filter(置顶=True)

    分页 = Paginator(qs, 15)
    页 = 分页.get_page(请求.GET.get("页"))
    return render(
        请求,
        "后台文章列表.html",
        {"页": 页, "关键词": 关键词, "状态": 状态, "后台栏目": "内容"},
    )


@要登录
def 写文章(请求, 编号=None):
    对象 = get_object_or_404(文章, pk=编号) if 编号 else None

    if 请求.method == "POST":
        数据 = 请求.POST
        标题 = (数据.get("标题") or "").strip()
        if not 标题:
            messages.error(请求, "标题不能为空")
        else:
            if 对象 is None:
                对象 = 文章(作者=请求.user)

            对象.标题 = 标题
            对象.别名 = (数据.get("别名") or "").strip()
            对象.摘要 = (数据.get("摘要") or "").strip()
            对象.正文 = 数据.get("正文") or ""
            对象.已发布 = 数据.get("已发布") == "1"
            对象.置顶 = 数据.get("置顶") == "1"

            # 封面：勾了「去掉封面」就清空，传了新图就换，什么都没动就保持原样
            if 数据.get("去封面") == "1":
                对象.封面 = None
            elif 请求.FILES.get("封面"):
                对象.封面 = 请求.FILES["封面"]

            分类编号 = 数据.get("分类") or ""
            对象.分类 = 分类.objects.filter(pk=分类编号).first() if 分类编号 else None

            发布 = (数据.get("发布时间") or "").strip()
            if 发布:
                try:
                    对象.发布时间 = timezone.datetime.fromisoformat(发布)
                except ValueError:
                    pass

            对象.save()

            # 标签：逗号分隔，没有就建
            标签文字 = 数据.get("标签") or ""
            签们 = []
            for 名 in re.split(r"[,，\s]+", 标签文字):
                名 = 名.strip()
                if not 名:
                    continue
                签, _ = 标签.objects.get_or_create(
                    名字=名, defaults={"别名": 名.lower().replace(" ", "-")}
                )
                签们.append(签)
            对象.标签.set(签们)

            messages.success(请求, "《%s》已保存" % 对象.标题)
            if 数据.get("继续写") == "1":
                return redirect("写文章改", 编号=对象.pk)
            return redirect("后台文章")

    数据 = {
        "文章": 对象,
        "分类们": 分类.objects.all(),
        "标签串": "，".join(对象.标签.values_list("名字", flat=True)) if 对象 else "",
        "后台栏目": "写文章",
    }
    return render(请求, "后台写文章.html", 数据)


@要登录
@require_POST
def 删除文章(请求, 编号):
    对象 = get_object_or_404(文章, pk=编号)
    标题 = 对象.标题
    对象.delete()
    messages.success(请求, "已删除《%s》" % 标题)
    return redirect("后台文章")


@要登录
@require_POST
def 切换发布(请求, 编号):
    """列表页上一点就发布/取消发布，不用进编辑页。"""
    对象 = get_object_or_404(文章, pk=编号)
    对象.已发布 = not 对象.已发布
    对象.save(update_fields=["已发布", "修改时间"])
    return JsonResponse({"ok": True, "已发布": 对象.已发布})


# ================================================================ 分类 / 标签
@要登录
def 分类管理(请求):
    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        if 动作 == "新增":
            名 = (请求.POST.get("名字") or "").strip()
            if 名:
                分类.objects.get_or_create(
                    名字=名,
                    defaults={
                        "别名": (请求.POST.get("别名") or 名).strip(),
                        "描述": (请求.POST.get("描述") or "").strip(),
                         "排序": int(请求.POST.get("排序") or 0),
                    },
                )
                messages.success(请求, "分类「%s」已加上" % 名)
        elif 动作 == "删除":
            对象 = 分类.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                对象.delete()
                messages.success(请求, "已删除分类「%s」" % 名)
        return redirect("后台分类")

    分类们 = 分类.objects.annotate(
        数=Count("文章集"),
        已发=Count("文章集", filter=Q(文章集__已发布=True)),
    ).order_by("排序", "id")
    return render(请求, "后台分类.html", {"分类们": 分类们, "后台栏目": "分类"})


@要登录
def 标签管理(请求):
    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        if 动作 == "新增":
            名 = (请求.POST.get("名字") or "").strip()
            if 名:
                标签.objects.get_or_create(
                    名字=名, defaults={"别名": 名.lower().replace(" ", "-")}
                )
                messages.success(请求, "标签「%s」已加上" % 名)
        elif 动作 == "删除":
            对象 = 标签.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                对象.delete()
                messages.success(请求, "已删除标签「%s」" % 名)
        return redirect("后台标签")

    标签们 = 标签.objects.annotate(数=Count("文章集")).order_by("-数", "名字")
    return render(请求, "后台标签.html", {"标签们": 标签们, "后台栏目": "标签"})


# ================================================================ 评论
@要登录
def 评论管理(请求):
    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        编号 = 请求.POST.get("编号")
        对象 = 留言.objects.filter(pk=编号).first()
        if 对象:
            if 动作 == "通过":
                对象.已通过 = True
                对象.save(update_fields=["已通过"])
                messages.success(请求, "已通过")
            elif 动作 == "隐藏":
                对象.已通过 = False
                对象.save(update_fields=["已通过"])
                messages.success(请求, "已隐藏")
            elif 动作 == "删除":
                对象.delete()
                messages.success(请求, "已删除")
        return redirect("后台评论")

    状态 = 请求.GET.get("状态") or ""
    留言们 = 留言.objects.select_related("文章").order_by("-创建时间")
    if 状态 == "待审":
        留言们 = 留言们.filter(已通过=False)
    elif 状态 == "已通过":
        留言们 = 留言们.filter(已通过=True)

    分页 = Paginator(留言们, 20)
    return render(
        请求,
        "后台评论.html",
        {"页": 分页.get_page(请求.GET.get("页")), "状态": 状态, "后台栏目": "评论"},
    )


# ================================================================ 设置
@要登录
def 网站设置(请求):
    if 请求.method == "POST":
        # 直接把 配置.py 里的几项改掉（写文件，改完立刻生效）
        改 = 请求.POST
        内容 = ['# -*- coding: utf-8 -*-', '"""博客的本地配置。由后台「网站设置」生成。"""', ""]
        内容.append("站点名 = %r" % (改.get("站点名") or "子书梦夏的秘密基地"))
        内容.append("站点副标题 = %r" % (改.get("站点副标题") or "因为热爱，所以才有动力"))
        内容.append("站点域名 = %r" % (改.get("站点域名") or "zishumengxia.xyz"))
        内容.append("一句话 = %r" % (改.get("一句话") or "风带来了故事的种子，时间使之发芽~"))
        内容.append("备案号 = %r" % (改.get("备案号") or ""))
        内容.append("")
        内容.append("头像下字 = %r" % (改.get("头像下字") or "记录我的成长"))
        内容.append("")
        # 下面这些保持不变
        内容.append("# 数据库（后台不改这些）")
        内容.append('数据库 = {"引擎": "django.db.backends.mysql", "名字": "博客", "用户": "blog",')
        内容.append('         "密码": "已从历史移除", "主机": "127.0.0.1", "端口": "3307"}')
        内容.append("")
        内容.append('管理员 = {"用户名": "zisheng", "密码": "已从历史移除", "邮箱": "zisheng@example.com"}')
        内容.append('密钥 = %r' % 本机配置.密钥)
        内容.append("")
        内容.append('import os')
        内容.append('根目录 = os.path.dirname(os.path.abspath(__file__))')

        open(本机配置.根目录 + "/配置.py", "w", encoding="utf-8").write("\n".join(内容) + "\n")
        messages.success(请求, "已保存。刷新前台就能看到。")
        return redirect("后台设置")

    数据 = {
        "能改的": {
            "站点名": 本机配置.站点名,
            "站点副标题": 本机配置.站点副标题,
            "站点域名": 本机配置.站点域名,
            "一句话": 本机配置.一句话,
            "备案号": 本机配置.备案号,
            "头像下字": getattr(本机配置, "头像下字", "记录我的成长"),
        },
        "后台栏目": "设置",
    }
    return render(请求, "后台设置.html", 数据)


@要登录
def 个人中心(请求):
    if 请求.method == "POST":
        旧 = 请求.POST.get("旧密码") or ""
        新 = 请求.POST.get("新密码") or ""
        再 = 请求.POST.get("再输一次") or ""
        if not 请求.user.check_password(旧):
            messages.error(请求, "旧密码不对")
        elif len(新) < 6:
            messages.error(请求, "新密码至少 6 位")
        elif 新 != 再:
            messages.error(请求, "两次输入不一样")
        else:
            请求.user.set_password(新)
            请求.user.save()
            登录(请求, 请求.user)
            messages.success(请求, "密码改好了")
        return redirect("后台个人")

    我的文章 = 文章.objects.filter(作者=请求.user).count()
    return render(
        请求,
        "后台个人.html",
        {
            "我的文章数": 我的文章,
            "总数": 文章.objects.count(),
            "后台栏目": "个人",
        },
    )
