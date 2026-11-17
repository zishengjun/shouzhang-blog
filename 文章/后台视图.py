# -*- coding: utf-8 -*-
"""写作后台。不用 Django admin，自己做一套和前台同风格的界面。

为什么不用 admin：
    用户要的是 Typecho/Purple 那种「数据卡 + 侧栏分组 + Markdown 编辑器」
    的后台。admin 是给数据库管理员用的，长不出这个样。
    admin 还留着（/后台/），两者并存，互不影响。
"""
import json
import os
import re

from django.conf import settings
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
from .models import 分类, 友链, 推荐视频, 歌曲, 歌单, 留言, 文章, 标签


def 要登录(视图):
    """没登录就跳我们自己的登录页（不是 admin 的）。

    跳转用 reverse() 而不是拼 "/写/登录/"，这样部署在 /zisheng/ 前缀下
    也能跳到正确地址（reverse 会自动带上脚本前缀）。

    **必须同时要求 is_staff。** 之前这里只判断 is_authenticated，导致
    放开访客注册以后，任何一个注册用户都能进写作后台改文章 —— 前台只需要
    「能留言、能点赞」，后台一律留给站长。
    """

    def 包装(请求, *参数, **关键字):
        if not 请求.user.is_authenticated:
            # get_full_path() 返回的已经是百分号编码好的路径，不能再 quote 一次，
            # 否则 /写/ 会变成 %25E5%2586%2599（双重编码），跳回来就是 404。（踩过）
            return redirect(reverse("后台登录") + "?下一步=" + 请求.get_full_path())
        if not 请求.user.is_staff:
            # 登录了但只是访客：不给他看后台，领回自己的账户页
            messages.error(请求, "写作后台只有站长能进，你的账号可以留言和点赞。")
            return redirect(reverse("我的账户"))
        return 视图(请求, *参数, **关键字)

    包装.__name__ = 视图.__name__
    return 包装


# ================================================================ 登录
def _安全的下一步(值):
    """只允许站内路径，避免 ?下一步=https://坏站点 把人带走（开放重定向）。

    //evil.com 和 /\\evil.com 都会被浏览器当成另一个站，所以也要挡。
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
        "歌曲总数": 歌曲.objects.count(),
        "视频总数": 推荐视频.objects.count(),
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
    """内容管理：按状态、分类、标签、关键词筛。

    为什么加分类筛选：文章一多，一屏十几条翻起来找不到东西。
    点某个分类只看那一叠（默认把它的子分类也带上，
    否则点「考研英语学习」是空的 —— 文章都挂在「考研单词」下面）。
    """
    关键词 = (请求.GET.get("找") or "").strip()
    状态 = 请求.GET.get("状态") or ""
    分类号 = (请求.GET.get("类") or "").strip()
    标签号 = (请求.GET.get("签") or "").strip()
    含下级 = 请求.GET.get("含下级") != "0"     # 默认包含子分类

    当前分类 = 分类.objects.filter(pk=分类号).first() if 分类号.isdigit() else None
    当前标签 = 标签.objects.filter(pk=标签号).first() if 标签号.isdigit() else None

    qs = 文章.objects.select_related("分类").prefetch_related("标签").order_by("-创建时间")

    if 关键词:
        qs = qs.filter(Q(标题__icontains=关键词) | Q(正文__icontains=关键词))
    if 状态 == "已发布":
        qs = qs.filter(已发布=True)
    elif 状态 == "草稿":
        qs = qs.filter(已发布=False)
    elif 状态 == "置顶":
        qs = qs.filter(置顶=True)
    if 当前分类:
        if 含下级:
            范围 = [类.pk for 类 in 当前分类.子孙们()]
        else:
            范围 = [当前分类.pk]
        qs = qs.filter(分类__in=范围)
    if 当前标签:
        qs = qs.filter(标签=当前标签)

    分页 = Paginator(qs, 15)
    页 = 分页.get_page(请求.GET.get("页"))

    # 每个分类带「含下级」的文章数，筛选栏上要显示
    树 = _分类树()
    for 类 in 树:
        类.含下级数 = 类.文章数(含下级=True)
        类.本级数 = 类.文章数()

    标签们 = (
        标签.objects.annotate(数=Count("文章集")).filter(数__gt=0).order_by("-数", "名字")
    )

    # 当前筛选条件拼成查询串，翻页和取消筛选都要带着
    参 = {"找": 关键词, "状态": 状态, "类": 分类号, "签": 标签号,
          "含下级": "" if 含下级 else "0"}
    参 = {键: 值 for 键, 值 in 参.items() if 值}

    from urllib.parse import urlencode

    筛选串 = ("?" + urlencode(参)) if 参 else ""
    在筛选 = bool(关键词 or 状态 or 当前分类 or 当前标签)

    return render(
        请求,
        "后台文章列表.html",
        {
            "页": 页,
            "关键词": 关键词,
            "状态": 状态,
            "当前分类": 当前分类,
            "当前标签": 当前标签,
            "含下级": 含下级,
            "分类树": 树,
            "标签们": 标签们,
            "在筛选": 在筛选,
            "筛选串": 筛选串,
            "全部数": 文章.objects.count(),
            "后台栏目": "内容",
        },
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
        # 分类要按树形给：写文章时选分类同样得看出层级，
        # 全平铺一排「考研单词」根本不知道它属于哪科（和分类管理页同一个问题）
        "分类们": _分类树(),
        "标签串": "，".join(对象.标签.values_list("名字", flat=True)) if 对象 else "",
        "后台栏目": "写文章",
    }
    return render(请求, "后台写文章.html", 数据)


def _分类树():
    """把分类排成树，每项带 层 / 全名 / 有子，模板里好缩进、好折叠。"""
    全部 = list(分类.objects.select_related("上级").order_by("排序", "id"))
    分组 = {}
    for 类 in 全部:
        分组.setdefault(类.上级_id, []).append(类)

    树 = []

    def 递归(父号, 层):
        for 类 in 分组.get(父号, []):
            类.层 = 层
            类.全名 = 类.路径()
            类.有子 = bool(分组.get(类.pk))     # 有没有下级，决定显示不显示折叠箭头
            树.append(类)
            if 层 < 6:
                递归(类.pk, 层 + 1)

    递归(None, 0)

    # 万一有分类因为数据问题没被收进树，兜底追加，别让它凭空消失
    已收 = {类.pk for 类 in 树}
    for 类 in 全部:
        if 类.pk not in 已收:
            类.层 = 0
            类.全名 = 类.路径()
            类.有子 = False
            树.append(类)
    return 树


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
    """分类管理，像文件管理器那样一层一层看。

    为什么改成「逐层浏览」而不是一张全展开的表格：
        之前把所有分类平铺在一张表里，靠缩进和标签区分层级，
        结果一级二级混在一起看不出来（用户原话：太反人类）。
        文件夹的做法反而直观：一次只看这一层有什么、几个子文件夹、
        从哪儿进来的（顶部路径），想往下就点进去。

    路径参数 ?在=<分类id>：看哪个分类下面；空 = 根目录。
    """
    看谁 = (请求.GET.get("在") or "").strip()
    当前 = 分类.objects.filter(pk=看谁).first() if 看谁 else None
    if 看谁 and 当前 is None:
        # 参数乱传（分类被删了之类），退回根目录，别报错
        当前 = None

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作") or ""
        # 操作完回到「刚才停留的那一层」，而不是跳回根目录
        回哪 = request_回哪(请求)

        if 动作 == "新建":
            名 = (请求.POST.get("名字") or "").strip()
            上级号 = (请求.POST.get("上级") or "").strip()
            上级 = 分类.objects.filter(pk=上级号).first() if 上级号 else None
            if not 名:
                messages.error(请求, "名字不能空着。")
            elif 分类.objects.filter(名字=名).exists():
                messages.info(请求, "已经有叫「%s」的分类了，换个名字。" % 名)
            else:
                别名 = (请求.POST.get("别名") or "").strip() or 名
                if 分类.objects.filter(别名=别名).exists():
                    messages.error(请求, "别名「%s」已经被别的分类用了。" % 别名)
                else:
                    分类.objects.create(
                        名字=名,
                        别名=别名,
                        描述=(请求.POST.get("描述") or "").strip(),
                        排序=int(请求.POST.get("排序") or 0),
                        上级=上级,
                    )
                    messages.success(
                        请求, "建好了「%s」%s" % (
                            名, ("，在「%s」里面" % 上级.名字) if 上级 else "（顶级）")
                    )
            return redirect(回哪)

        if 动作 == "改名":
            对象 = 分类.objects.filter(pk=请求.POST.get("编号")).first()
            新名 = (请求.POST.get("名字") or "").strip()
            if not 对象:
                messages.error(请求, "找不到这个分类")
            elif not 新名:
                messages.error(请求, "名字不能空着")
            elif 分类.objects.exclude(pk=对象.pk).filter(名字=新名).exists():
                messages.error(请求, "已经有叫「%s」的分类了" % 新名)
            else:
                旧名 = 对象.名字
                对象.名字 = 新名
                对象.描述 = (请求.POST.get("描述") or "").strip()
                try:
                    对象.排序 = int(请求.POST.get("排序") or 0)
                except ValueError:
                    pass
                对象.save()
                messages.success(请求, "「%s」改好了" % 旧名)
            return redirect(回哪)

        if 动作 == "移动":
            # 像把文件夹拖进另一个文件夹
            对象 = 分类.objects.filter(pk=请求.POST.get("编号")).first()
            目标号 = (请求.POST.get("上级") or "").strip()
            目标 = 分类.objects.filter(pk=目标号).first() if 目标号 else None
            if not 对象:
                messages.error(请求, "找不到这个分类")
            elif 对象.换上级会成环吗(目标):
                messages.error(请求, "不能把它移到自己或自己的子分类里面，会打转。")
            else:
                对象.上级 = 目标
                对象.save(update_fields=["上级"])
                messages.success(
                    请求, "「%s」移到了 %s" % (
                        对象.名字, "「%s」里面" % 目标.名字 if 目标 else "顶层")
                )
            return redirect(回哪)

        if 动作 == "删除":
            对象 = 分类.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                子数 = 对象.子分类.count()
                文章数 = 对象.文章集.count()
                对象.delete()   # 子分类跟着删（CASCADE），文章变成没分类
                messages.success(
                    请求, "删掉了「%s」%s%s" % (
                        名,
                        ("，连同 %d 个子分类" % 子数) if 子数 else "",
                        ("；%d 篇文章已变成没分类" % 文章数) if 文章数 else "",
                    )
                )
            return redirect(回哪)

        return redirect(回哪)

    # ---- 当前这一层有哪些分类
    本层 = list(
        分类.objects.filter(上级=当前)
        .annotate(
            数=Count("文章集"),
            已发=Count("文章集", filter=Q(文章集__已发布=True)),
        )
        .order_by("排序", "id")
    )

    # 每个分类旁边标出它有几个子分类、一共收了多少篇文章（含下级）
    for 类 in 本层:
        类.子数 = 类.子分类.count()
        类.总文章 = 类.文章数(含下级=True)

    # 顶部路径：全部 / 考研英语学习 / 考研单词
    路径 = []
    上 = 当前
    层 = 0
    while 上 is not None and 层 < 10:
        路径.insert(0, 上)
        上 = 上.上级
        层 += 1

    # 「移动到哪里」的下拉：所有分类，排除自己和自己的子孙（否则成环）
    可移去 = []
    if 当前:
        禁 = {类.pk for 类 in 当前.子孙们()}
    else:
        禁 = set()
    for 类 in 分类.objects.all().order_by("排序", "id"):
        if 类.pk not in 禁:
            可移去.append(类)

    本层文章 = 当前.文章集.count() if 当前 else 0

    return render(
        请求,
        "后台分类.html",
        {
            "当前": 当前,
            "路径": 路径,
            "本层": 本层,
            "可移去": 可移去,
            "本层文章": 本层文章,
            "后台栏目": "分类",
        },
    )


def request_回哪(请求):
    """操作完跳回哪：优先用表单里的「回哪」，没有就用「在」参数。

    「在」= 刚才停留的那一层。没有它的话，在子分类里新建一个，
    页面会跳回根目录 —— 想继续在那一层加东西还得重新点进去（踩过）。

    只有「新建」才拿「上级」兜底：新建子分类时表单里两个都有；
    移动操作不能这么兜底，否则会跳进刚移进去的那个分类，让人以为页面乱了。
    """
    回 = (请求.POST.get("回哪") or "").strip()
    if 回.startswith("/写/"):
        return 回
    在 = (请求.POST.get("在") or "").strip()
    if not 在 and (请求.POST.get("动作") or "") == "新建":
        在 = (请求.POST.get("上级") or "").strip()
    return reverse("后台分类") + (("?在=" + 在) if 在 else "")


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
        # 只改表单上这几项，其它项（头像、写作令牌、数据库……）原样保留。
        # 之前是整份重写，每加一个新配置项都得同步改这里，忘了就被冲掉（踩过）。
        改 = 请求.POST
        for 键, 默认 in [
            ("站点名", "子书梦夏的秘密基地"),
            ("站点副标题", "因为热爱，所以才有动力"),
            ("站点域名", "zishumengxia.xyz"),
            ("一句话", "风带来了故事的种子，时间使之发芽~"),
            ("备案号", ""),
            ("头像下字", "记录我的成长"),
            # 「关于这个站」页的正文也能在这儿改：副题一行，正文写 Markdown
            ("关于副题", "与众期待，共同成长 —— 写给路过这里的你。"),
        ]:
            _写配置项(键, (改.get(键) or 默认).strip())

        # 正文允许留空（留空就回到模板里的默认那封信），所以不给默认值，
        # 而且不能 strip 掉 —— 保留用户写的首尾空行，Markdown 靠它分段。
        _写配置项("关于正文", 改.get("关于正文") or "")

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
            "关于副题": getattr(本机配置, "关于副题", ""),
            "关于正文": getattr(本机配置, "关于正文", ""),
        },
        "后台栏目": "设置",
    }
    return render(请求, "后台设置.html", 数据)


@要登录
def 个人中心(请求):
    if 请求.method == "POST":
        动作 = 请求.POST.get("动作") or ""

        if 动作 == "换头像":
            换, 说明 = _换头像(请求.FILES.get("头像"))
            (messages.success if 换 else messages.error)(请求, 说明)
            return redirect("后台个人")

        if 动作 == "恢复头像":
            旧 = (getattr(本机配置, "头像", "") or "").strip()
            _写配置项("头像", "")
            # 把上传的那张删掉，别留垃圾；默认静态图不删
            if 旧:
                全 = os.path.join(settings.MEDIA_ROOT, 旧.replace("/", os.sep))
                if os.path.isfile(全):
                    try:
                        os.remove(全)
                    except OSError:
                        pass
            messages.success(请求, "换回默认头像了。")
            return redirect("后台个人")

        # 没写动作 = 改密码（老表单没有这个隐藏字段，保持兼容）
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
            "能恢复默认头像": bool((getattr(本机配置, "头像", "") or "").strip()),
            "后台栏目": "个人",
        },
    )


def _换头像(文件):
    """把上传的图存成头像，并把路径写回 配置.py。返回 (成不成, 一句话)。"""
    if not 文件:
        return False, "没收到图片。"
    if 文件.size > 图片上限:
        return False, "图片太大了（上限 20MB）。"

    名 = _安全文件名(文件.name)
    扩展 = os.path.splitext(名)[1].lower()
    if 扩展 not in 图片后缀:
        return False, "只收图片（%s）。" % "、".join(sorted(图片后缀))
    if not _看起来是图片(文件):
        return False, "这个文件的内容不是图片（只看后缀判断不了）。"

    目录 = os.path.join(settings.MEDIA_ROOT, "头像")
    os.makedirs(目录, exist_ok=True)
    # 固定叫「头像」，后缀跟着新图走：换头像时旧文件顺手删掉，不留一堆历史头像
    目标名 = "头像" + 扩展
    目标 = os.path.join(目录, 目标名)
    with open(目标, "wb") as 写:
        for 块 in 文件.chunks():
            写.write(块)

    # 换了后缀的话，把同名旧后缀的清掉
    for 旧扩展 in 图片后缀:
        if 旧扩展 != 扩展:
            旧文件 = os.path.join(目录, "头像" + 旧扩展)
            if os.path.isfile(旧文件):
                try:
                    os.remove(旧文件)
                except OSError:
                    pass

    _写配置项("头像", "头像/" + 目标名)
    return True, "头像换好了，刷新前台就能看到。"


def _写配置项(键, 值):
    """改 配置.py 里的某一项（只改这一行，别整份重写）。

    为什么不用 网站设置 那段整份生成：那样每加一个配置项都要同步改两处，
    早晚会忘（导出的配置里少了新项，保存一次就丢了）。这里只动目标行。
    """
    路径 = os.path.join(本机配置.根目录, "配置.py")
    with open(路径, "r", encoding="utf-8") as 读:
        行们 = 读.read().split("\n")

    # 空值也写成空串，读回来才是 ""，不是「文件里没这一项」
    新行 = "%s = %r" % (键, 值 or "")
    找到 = False
    for 序, 行 in enumerate(行们):
        if 行.startswith(键 + " ") or 行.startswith(键 + "=") or 行.startswith(键 + "\t"):
            行们[序] = 新行
            找到 = True
            break
    if not 找到:
        行们.append(新行)

    with open(路径, "w", encoding="utf-8") as 写:
        写.write("\n".join(行们))

    # 本进程里立刻生效，不用等重启
    import importlib

    importlib.reload(本机配置)


# ================================================================ 上传
# 允许的图片后缀。别信浏览器给的 Content-Type，那玩意儿随便改。
# 注意没有 svg：SVG 本质是 XML，能内嵌 <script> 和 onload，等于允许上传网页。
# 上传目录是公开可读的，放一个能执行脚本的文件上去就是自找 XSS。要用 SVG 请先转成 PNG。
图片后缀 = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".avif"}
# 单个文件上限：图片 20MB，其它附件 50MB
图片上限 = 20 * 1024 * 1024
附件上限 = 50 * 1024 * 1024

# 附件里不允许出现的后缀。上传目录是公开可读的（/上传/ 直接发文件），
# 让人传个 .py/.exe/.html 上去就等于开了个投毒点。
危险后缀 = {
    ".py", ".pyc", ".pyo", ".sh", ".bat", ".cmd", ".com", ".exe", ".dll",
    ".ps1", ".vbs", ".js", ".mjs", ".jar", ".php", ".asp", ".aspx", ".jsp",
    ".html", ".htm", ".xhtml", ".svgz", ".msi", ".scr", ".hta", ".cgi",
}


def _安全文件名(原名):
    """只保留汉字、字母、数字、点、横线、下划线。

    为什么：文件名会变成 URL 的一部分，也是磁盘路径的一部分。
    原始的 ../ 之类会把文件写到上传目录外面去。
    """
    名 = os.path.basename(原名 or "")
    主, 扩展 = os.path.splitext(名)
    主 = re.sub(r"[^\w\u4e00-\u9fa5\-]", "_", 主).strip("_.")[:60] or "文件"
    扩展 = re.sub(r"[^\w.]", "", 扩展).lower()
    return 主 + 扩展


def _看起来是图片(文件):
    """看文件头判断是不是真图片。别信浏览器报的 Content-Type，那个随便改。

    为什么值得多这一步：上传目录是公开可读的，把一个带 HTML 的「.png」
    传上去，浏览器按后缀当图片渲染，但如果哪里 sniff 成 HTML 就能挂 XSS。
    """
    文件.seek(0)
    头 = 文件.read(32)
    文件.seek(0)
    return _按文件头认图(头) is not None


def _按文件头认图(头):
    """认文件头，返回该用什么后缀存；认不出返回 None。

    上传和「自动抓网站图标」共用这一套，两边判定标准必须一致。
    """
    特征 = [
        (b"\x89PNG\r\n\x1a\n", ".png"),
        (b"\xff\xd8\xff", ".jpg"),
        (b"GIF87a", ".gif"),
        (b"GIF89a", ".gif"),
        (b"BM", ".bmp"),
        (b"\x00\x00\x01\x00", ".ico"),  # Windows 图标，浏览器都认
        (b"\x00\x00\x02\x00", ".ico"),  # 光标文件，同族，一起当图标
    ]
    for 魔数, 后缀 in 特征:
        if 头.startswith(魔数):
            return 后缀
    # WebP: RIFF....WEBP
    if 头[:4] == b"RIFF" and 头[8:12] == b"WEBP":
        return ".webp"
    # AVIF / HEIC：ftyp 盒子
    if 头[4:8] == b"ftyp":
        return ".avif"
    return None


# ---------------------------------------------------------------- 抓网站图标
# 这些主机名 / 网段是「内网」，不许抓：不然填个 127.0.0.1 就能让服务器
# 替人去探内网服务（SSRF）。这是自用站，风险不大，但顺手挡掉更省心。
_内网主机 = re.compile(
    r"^(localhost|127\.|0\.0\.0\.0|10\.|192\.168\.|169\.254\.|"
    r"172\.(1[6-9]|2\d|3[01])\.|\[?::1\]?$|.*\.local$)",
    re.IGNORECASE,
)
图标上限 = 1024 * 1024  # 抓回来的图标最多 1MB，再大就不是图标了


def _抓网站图标(地址):
    """去目标网站抓它的图标，存进 上传/安利/。返回 (相对路径 or None, 一句话)。

    两种找法，按优先级：
      1. 读首页 HTML，找 <link rel="icon"> / apple-touch-icon —— 现代站点都在这里写明
      2. 退回老规矩 /favicon.ico ——二十年前的做法，现在还有一大半站管用

    抓不到、是 SVG、或者不是图片内容，都老实返回失败，让前台退回首字贴纸。
    """
    from urllib.parse import urljoin, urlparse

    import urllib.request

    地址 = (地址 or "").strip()
    if not 地址:
        return None, "先填网址，才知道去哪儿抓图标。"
    if not 地址.startswith(("http://", "https://")):
        地址 = "https://" + 地址

    解析 = urlparse(地址)
    if 解析.scheme not in ("http", "https") or not 解析.netloc:
        return None, "这个网址看不懂，填个完整的试试。"
    if _内网主机.match(解析.hostname or ""):
        return None, "内网地址不给抓（本机、局域网都不行）。"

    请求头 = {"User-Agent": "Mozilla/5.0 (compatible; blog-icon-fetcher/1.0)"}
    # User-Agent 一类的 HTTP 头只能是 latin-1，写中文会当场 UnicodeEncodeError（踩过）。
    # 这里一律用纯英文，别为了好看塞中文进去。

    def 下载(网址):
        try:
            响应 = urllib.request.urlopen(
                urllib.request.Request(网址, headers=请求头), timeout=8
            )
            数据 = 响应.read(图标上限 + 1)
        except Exception:
            return None
        if not 数据 or len(数据) > 图标上限:
            return None
        return 数据

    # 1. 先去首页找 <link rel="...icon...">
    候选 = []
    try:
        响应 = urllib.request.urlopen(
            urllib.request.Request(地址, headers=请求头), timeout=8
        )
        网页 = 响应.read(400_000)
        编码 = 响应.headers.get_content_charset() or "utf-8"
        文本 = 网页.decode(编码, errors="ignore")
        # 不用 HTML 解析器：只要找出所有 <link ...>，挑 rel 里有 icon 的
        for 标签 in re.findall(r"<link\b[^>]*>", 文本, flags=re.IGNORECASE):
            if not re.search(r'rel\s*=\s*["\']?[^"\'>]*icon', 标签, re.IGNORECASE):
                continue
            命中 = re.search(r'href\s*=\s*["\']([^"\']+)["\']', 标签, re.IGNORECASE)
            if 命中:
                候选.append(urljoin(地址, 命中.group(1).strip()))
        # apple-touch-icon 往往是大图，放前面优先用
        候选.sort(key=lambda u: 0 if "apple-touch-icon" in u else 1)
    except Exception:
        pass  # 首页打不开也没事，还有 /favicon.ico 这条退路

    候选.append(urljoin(地址, "/favicon.ico"))

    见过 = set()
    for 图址 in 候选:
        if 图址 in 见过:
            continue
        见过.add(图址)
        if 图址.lower().split("?")[0].endswith(".svg"):
            continue  # SVG 不收：本质是 XML，能内嵌脚本，上传目录又是公开可读的
        数据 = 下载(图址)
        if not 数据:
            continue
        后缀 = _按文件头认图(数据[:32])
        if not 后缀:
            continue

        # 文件名用域名，同一个站再抓一次就覆盖自己那一个，不留满地垃圾
        主名 = _安全文件名((解析.hostname or "图标").replace(".", "_"))[:40] or "图标"
        目录 = os.path.join(settings.MEDIA_ROOT, "安利")
        os.makedirs(目录, exist_ok=True)
        文件名 = 主名 + 后缀
        with open(os.path.join(目录, 文件名), "wb") as 写:
            写.write(数据)
        # 换后缀了就把旧后缀那份清掉（比如先从 .ico 抓到 .png）
        for 旧后缀 in 图片后缀 | {".ico"}:
            if 旧后缀 != 后缀:
                旧路径 = os.path.join(目录, 主名 + 旧后缀)
                if os.path.isfile(旧路径):
                    try:
                        os.remove(旧路径)
                    except OSError:
                        pass
        return "安利/" + 文件名, "图标抓到了。"

    return None, "没抓到这个站的图标（它可能只给了 SVG，或者挡了外部请求），手动传一张也行。"


def _落盘(文件, 子目录, 上限):
    """把上传的文件存进 上传/<子目录>/，返回 (相对路径 or None, 错误 or None)。

    相对路径是相对 MEDIA_ROOT 的，模板里用 /上传/ + 它 就能访问。
    """
    if not 文件:
        return None, "没有收到文件"
    if 文件.size > 上限:
        return None, "文件太大了（上限 %d MB）" % (上限 // 1024 // 1024)

    名 = _安全文件名(文件.name)
    扩展 = os.path.splitext(名)[1].lower()
    if 子目录 == "文内图":
        if 扩展 not in 图片后缀:
            return None, "只收图片（%s）" % "、".join(sorted(图片后缀))
        if not _看起来是图片(文件):
            return None, "这个文件的内容不是图片（只看后缀判断不了）"
    elif 扩展 in 危险后缀:
        return None, "这个后缀不允许上传：%s" % 扩展

    目标目录 = os.path.join(settings.MEDIA_ROOT, 子目录)
    os.makedirs(目标目录, exist_ok=True)

    # 重名就加序号，别覆盖别人的文件
    目标 = os.path.join(目标目录, 名)
    序号 = 2
    while os.path.exists(目标):
        主, 扩展2 = os.path.splitext(名)
        目标 = os.path.join(目标目录, "%s-%d%s" % (主, 序号, 扩展2))
        序号 += 1

    with open(目标, "wb") as 写:
        for 块 in 文件.chunks():
            写.write(块)

    return 子目录 + "/" + os.path.basename(目标), None


@要登录
@require_POST
def 上传文件(请求):
    """正文插图 / 附件共用的上传接口，返回 JSON。

    返回值里同时给「相对路径」和「可直接用的 URL」：
      · Markdown 里写 ![](上传/文内图/x.png) —— 用 路径
      · 浏览器预览 / 附件下载 —— 用 网址

    为什么返回双份：模板里 MEDIA_URL 会随部署前缀变化（/zisheng/上传/），
    但正文里存绝对路径会在换前缀时失效，所以存相对路径、展示用完整网址。
    """
    种类 = 请求.POST.get("种类") or "图"
    子目录 = "文内图" if 种类 == "图" else "附件"
    上限 = 图片上限 if 种类 == "图" else 附件上限

    相对, 错误 = _落盘(请求.FILES.get("文件"), 子目录, 上限)
    if 错误:
        return JsonResponse({"ok": False, "错误": 错误}, status=400)

    # 正文里要存的是「相对站点根」的路径，也就是带 上传/ 前缀的那种。
    # 为什么不用完整的 /上传/... ：正文里存绝对路径，一旦部署前缀变了
    # （域名根 / 与 /zisheng/ 两种），老文章里的图就全挂了。
    正文路径 = "上传/" + 相对
    网址 = settings.MEDIA_URL + 相对
    return JsonResponse(
        {
            "ok": True,
            "路径": 正文路径,  # 存进 Markdown 用这个
            "网址": 网址,  # 页面上显示 / 附件链接用这个
            "文件名": os.path.basename(相对),
            "是不是图": 子目录 == "文内图",
        }
    )


@要登录
def 附件管理(请求):
    """列出 上传/ 下的东西：看有什么、设权限、删掉不要的。

    权限只对「附件」目录有效 —— 封面 / 文内图这些是文章正文要引用的，
    必须公开，给它们设门槛会把文章搞出破图。
    """
    from .models import 附件权限

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作") or ""

        if 动作 == "设权限":
            相对 = (请求.POST.get("路径") or "").strip().replace("\\", "/")
            if not 相对.startswith("附件/"):
                messages.error(请求, "只有 上传/附件/ 下的文件需要设权限。")
                return redirect("附件管理")
            全路径 = os.path.abspath(os.path.join(settings.MEDIA_ROOT, 相对))
            if not os.path.isfile(全路径):
                messages.error(请求, "这个文件不存在。")
                return redirect("附件管理")

            级别 = 请求.POST.get("级别") or "公开"
            if 级别 not in dict(附件权限._meta.get_field("级别").choices):
                messages.error(请求, "不认识的权限。")
                return redirect("附件管理")
            try:
                天数 = max(1, int(请求.POST.get("需要签到天数") or 7))
            except ValueError:
                天数 = 7

            规矩, _新建 = 附件权限.objects.update_or_create(
                路径=相对,
                defaults={
                    "级别": 级别,
                    "需要签到天数": 天数,
                    "说明": (请求.POST.get("说明") or "").strip()[:200],
                },
            )
            messages.success(请求, "「%s」现在：%s" % (os.path.basename(相对), 规矩.get_级别_display()))
            return redirect("附件管理")

        相对 = (请求.POST.get("删") or "").strip()
        # 只允许删上传目录里的东西，别让 ../ 跑出去
        全路径 = os.path.abspath(os.path.join(settings.MEDIA_ROOT, 相对))
        根 = os.path.abspath(settings.MEDIA_ROOT)
        if 全路径.startswith(根 + os.sep) and os.path.isfile(全路径):
            os.remove(全路径)
            # 顺手把它的权限记录删掉，别留孤儿
            附件权限.objects.filter(路径=相对.replace(os.sep, "/")).delete()
            messages.success(请求, "删掉了 %s" % os.path.basename(全路径))
        else:
            messages.error(请求, "删不了：这个文件不在上传目录里")
        return redirect("附件管理")

    规矩表 = {规.路径: 规 for 规 in 附件权限.objects.all()}

    文件们 = []
    for 当前, _子, 名字们 in os.walk(settings.MEDIA_ROOT):
        for 名 in 名字们:
            全 = os.path.join(当前, 名)
            相对 = os.path.relpath(全, settings.MEDIA_ROOT).replace(os.sep, "/")
            是附件 = 相对.startswith("附件/")
            规 = 规矩表.get(相对)
            文件们.append(
                {
                    "路径": 相对,
                    "网址": settings.MEDIA_URL + 相对,
                    "大小": os.path.getsize(全),
                    "时间": timezone.datetime.fromtimestamp(os.path.getmtime(全)),
                    "是不是图": os.path.splitext(名)[1].lower() in 图片后缀,
                    "是附件": 是附件,
                    "级别": 规.级别 if 规 else "公开",
                    "需要签到天数": 规.需要签到天数 if 规 else 7,
                    "说明": 规.说明 if 规 else "",
                    "没设过": 规 is None,
                }
            )
    文件们.sort(key=lambda 项: 项["时间"], reverse=True)

    总大小 = sum(项["大小"] for 项 in 文件们)
    附件数 = sum(1 for 项 in 文件们 if 项["是附件"])
    return render(
        请求,
        "后台附件.html",
        {
            "文件们": 文件们,
            "总大小": 总大小,
            "附件数": 附件数,
            "级别们": 附件权限._meta.get_field("级别").choices,
            "后台栏目": "附件",
        },
    )


# ================================================================ 多媒体：歌单 / 视频
# 两张表的增删改查长得一样，用一份「说明书」驱动同一套视图和模板：
#   · 表单用 ModelForm，校验直接复用模型里的 clean()（BV 号格式、二选一……）
#   · 列表页上的「上架」开关和排序数字原地改，不用进编辑页
from django import forms  # noqa: E402


class 歌曲表单(forms.ModelForm):
    class Meta:
        model = 歌曲
        # 歌单们 是这次新加的多对多：不在后台能选，歌就永远进不了自己建的单
        fields = ["歌名", "歌手", "封面", "网易云编号", "音频", "歌单们",
                  "心情", "想说的话", "已上架", "排序"]
        widgets = {
            "想说的话": forms.Textarea(attrs={"rows": 4}),
            "歌单们": forms.CheckboxSelectMultiple,
        }
        labels = {"歌单们": "放进哪些歌单"}


class 视频表单(forms.ModelForm):
    class Meta:
        model = 推荐视频
        fields = ["标题", "封面", "B站号", "视频文件", "片单", "片长", "推荐指数", "一句话", "推荐语", "已上架", "排序"]
        widgets = {"推荐语": forms.Textarea(attrs={"rows": 6})}


class 安利表单(forms.ModelForm):
    class Meta:
        model = 友链
        fields = ["种类", "名字", "地址", "描述", "分组", "封面", "已上架", "排序"]
        widgets = {"地址": forms.URLInput(attrs={"placeholder": "https://"})}


媒体种类 = {
    "歌": {
        "模型": 歌曲,
        "表单": 歌曲表单,
        "栏目": "歌单",
        "列表路由": "后台歌单",
        "编辑路由": "后台歌曲改",
        "新增路由": "后台歌曲新",
        "叫法": "歌",
        "量词": "首",
        "标题字段": "歌名",
        "页名": "歌单管理",
        "说明": "emo时间里放的歌。网易云歌曲 ID 和本地音频填一个就行，两个都填优先放本地的。",
        "前台路由": "emo",
        # 表单分组：(组名, 提示, 字段们)
        "分组": [
            ("这首歌", "", ["歌名", "歌手", "封面"]),
            ("从哪儿放", "二选一：网易云 ID，或者上传一个本地音频", ["网易云编号", "音频"]),
            ("归到哪一单", "不勾也行，那样它就只出现在前台的「全部收藏」里", ["歌单们"]),
            ("那天的心情", "", ["心情", "想说的话"]),
            ("上架", "", ["已上架", "排序"]),
        ],
    },
    "片": {
        "模型": 推荐视频,
        "表单": 视频表单,
        "栏目": "视频",
        "列表路由": "后台视频",
        "编辑路由": "后台视频改",
        "新增路由": "后台视频新",
        "叫法": "视频",
        "量词": "部",
        "标题字段": "标题",
        "页名": "视频管理",
        "说明": "视频推荐里放的片子。B站 BV 号和本地视频填一个就行，两个都填优先放本地的。",
        "前台路由": "视频",
        "分组": [
            ("这部片子", "", ["标题", "封面", "片单", "片长"]),
            ("从哪儿放", "二选一：B站 BV 号，或者上传一个本地视频", ["B站号", "视频文件"]),
            ("推荐", "", ["推荐指数", "一句话", "推荐语"]),
            ("上架", "", ["已上架", "排序"]),
        ],
    },
    "安": {
        "模型": 友链,
        "表单": 安利表单,
        "栏目": "安利",
        "列表路由": "后台安利",
        "编辑路由": "后台安利改",
        "新增路由": "后台安利新",
        "叫法": "安利",
        "量词": "条",
        "标题字段": "名字",
        "页名": "安利管理",
        "说明": "前台侧栏「安利」页里的东西：自己收藏的好网站，和小伙伴的友链。上面切换看哪一块。",
        "前台路由": "安利",
        # 列表页上方按「种类」分两栏切换；新增时默认落在当前那一栏
        "分栏": ("种类", 友链.种类选项),
        "分组": [
            ("这是哪儿", "", ["种类", "名字", "地址"]),
            ("安利一句", "收藏的网站填个分组，前台会按分组装进不同的抽屉", ["描述", "分组", "封面"]),
            ("上架", "", ["已上架", "排序"]),
        ],
    },
}


def _分栏(请求, 说明书):
    """有「分栏」的（安利：收藏 / 友链）从 ?栏= 里取当前那一栏；取不到就是第一栏。"""
    if "分栏" not in 说明书:
        return None, None
    字段, 选项 = 说明书["分栏"]
    值们 = [值 for 值, _ in 选项]
    当前 = 请求.GET.get("栏") or 请求.POST.get("栏") or ""
    return 字段, (当前 if 当前 in 值们 else 值们[0])


def _回列表(说明书, 栏=None):
    地址 = reverse(说明书["列表路由"])
    if 栏:
        from urllib.parse import quote

        地址 += "?栏=" + quote(栏)
    return redirect(地址)


def _媒体列表(请求, 种):
    说明书 = 媒体种类[种]
    模型 = 说明书["模型"]
    分栏字段, 当前栏 = _分栏(请求, 说明书)

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        对象 = 模型.objects.filter(pk=请求.POST.get("编号")).first()
        名 = getattr(对象, 说明书["标题字段"], "") if 对象 else ""
        if 对象 and 动作 == "删除":
            对象.delete()
            messages.success(请求, "已删除「%s」" % 名)
        elif 对象 and 动作 == "切换上架":
            对象.已上架 = not 对象.已上架
            对象.save(update_fields=["已上架"])
            messages.success(请求, "「%s」已%s" % (名, "上架" if 对象.已上架 else "下架"))
        elif 对象 and 动作 == "排序":
            try:
                对象.排序 = int(请求.POST.get("排序") or 0)
                对象.save(update_fields=["排序"])
                messages.success(请求, "「%s」的排序改成 %d" % (名, 对象.排序))
            except ValueError:
                messages.error(请求, "排序只能填整数")
        return _回列表(说明书, 当前栏)

    关键词 = (请求.GET.get("找") or "").strip()
    全部 = 模型.objects.all()
    栏们 = []
    if 分栏字段:
        for 值, 名 in 说明书["分栏"][1]:
            栏们.append({"值": 值, "名": 名, "数": 全部.filter(**{分栏字段: 值}).count(), "当前": 值 == 当前栏})
        全部 = 全部.filter(**{分栏字段: 当前栏})
    qs = 全部
    if 关键词:
        qs = qs.filter(**{说明书["标题字段"] + "__icontains": 关键词})
    return render(
        请求,
        "后台媒体列表.html",
        {
            "说明书": 说明书,
            "种": 种,
            "条目们": qs,
            "关键词": 关键词,
            "上架数": 全部.filter(已上架=True).count(),
            "总数": 全部.count(),
            "栏们": 栏们,
            "当前栏": 当前栏,
            "后台栏目": 说明书["栏目"],
        },
    )


def _媒体编辑(请求, 种, 编号=None):
    说明书 = 媒体种类[种]
    对象 = get_object_or_404(说明书["模型"], pk=编号) if 编号 else None
    分栏字段, 当前栏 = _分栏(请求, 说明书)

    if 请求.method == "POST":
        表单 = 说明书["表单"](请求.POST, 请求.FILES, instance=对象)
        if 表单.is_valid():
            对象 = 表单.save()
            已传图 = bool(请求.FILES.get("封面"))
            抓说明 = ""
            # 安利：没传图的时候，要么用户点了「自动获取图标」，要么保存时顺手补一张。
            两样都要 = 种 == "安" and not 已传图
            if 两样都要:
                手动抓 = 请求.POST.get("抓图标") == "1"
                # 「保存时自动补」只补从来没图的那条，别把用户挑好的图冲掉
                该补 = 手动抓 or not (对象.封面 and 对象.封面.name)
                if 该补:
                    相对路径, 抓说明 = _抓网站图标(对象.地址)
                    if 相对路径:
                        对象.封面 = 相对路径
                        对象.save(update_fields=["封面"])
            messages.success(请求, "「%s」已保存" % getattr(对象, 说明书["标题字段"]))
            if 抓说明:
                (messages.success if 对象.封面 else messages.warning)(请求, 抓说明)
            if 请求.POST.get("继续") == "1":
                return redirect(说明书["编辑路由"], 编号=对象.pk)
            return _回列表(说明书, getattr(对象, 分栏字段) if 分栏字段 else None)
        messages.error(请求, "有几处没填对，看看红字")
    else:
        # 新增时，默认落在列表页当前那一栏（从「小伙伴的友链」点进来就默认是友链）
        初值 = {分栏字段: 当前栏} if (分栏字段 and not 对象) else None
        表单 = 说明书["表单"](instance=对象, initial=初值)

    分组们 = [
        {"名": 组名, "提示": 提示, "字段们": [表单[字段] for 字段 in 字段们]}
        for 组名, 提示, 字段们 in 说明书["分组"]
    ]
    return render(
        请求,
        "后台媒体编辑.html",
        {
            "说明书": 说明书,
            "种": 种,
            "对象": 对象,
            "表单": 表单,
            "分组们": 分组们,
            "后台栏目": 说明书["栏目"],
        },
    )


@要登录
def 歌单管理(请求):
    return _媒体列表(请求, "歌")


@要登录
def 歌单夹管理(请求):
    """管「歌单」本身（emo时间左边那一列），和「歌单管理」是两回事：

        歌单管理 /写/歌单/    = 管**歌**（一首首的曲目）
        歌单夹管理 /写/歌单夹/ = 管**歌单**（把歌分到哪些单里）

    为什么单独开一页：歌单是这次新加的表，之前后台根本没有地方建它，
    前台左栏就永远只有脚本自动生成的那两三个。用户要的是「能自己建歌单」。
    """
    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        if 动作 == "新增":
            名 = (请求.POST.get("名字") or "").strip()
            说明 = (请求.POST.get("说明") or "").strip()
            if not 名:
                messages.error(请求, "歌单得有个名字")
            elif 歌单.objects.filter(名字=名).exists():
                messages.warning(请求, "已经有一个叫「%s」的歌单了" % 名)
            else:
                # 新歌单排在最后：不想让新建的挤到「全部收藏」前面去
                尾 = 歌单.objects.order_by("-排序").values_list("排序", flat=True).first() or 0
                歌单.objects.create(名字=名, 说明=说明, 排序=尾 + 1)
                messages.success(请求, "歌单「%s」建好了，去歌单管理里把歌加进来" % 名)
        elif 动作 == "改名":
            对象 = 歌单.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                新名 = (请求.POST.get("名字") or "").strip()
                if not 新名:
                    messages.error(请求, "名字不能空着")
                elif 歌单.objects.filter(名字=新名).exclude(pk=对象.pk).exists():
                    messages.warning(请求, "已经有一个叫「%s」的歌单了" % 新名)
                else:
                    旧名 = 对象.名字
                    对象.名字 = 新名
                    对象.说明 = (请求.POST.get("说明") or "").strip()
                    对象.save(update_fields=["名字", "说明"])
                    messages.success(请求, "「%s」改成「%s」了" % (旧名, 新名))
        elif 动作 == "删除":
            对象 = 歌单.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                对象.delete()   # 只断关联，歌本身不动（多对多的 delete 语义）
                messages.success(请求, "歌单「%s」删了，里面的歌都还在" % 名)
        elif 动作 == "排序":
            try:
                对象 = 歌单.objects.filter(pk=请求.POST.get("编号")).first()
                if 对象:
                    对象.排序 = int(请求.POST.get("排序") or 0)
                    对象.save(update_fields=["排序"])
                    messages.success(请求, "「%s」的排序改成 %d" % (对象.名字, 对象.排序))
            except ValueError:
                messages.error(请求, "排序只能填整数")
        return redirect("后台歌单夹")

    单们 = 歌单.objects.all()
    return render(
        请求,
        "后台歌单夹.html",
        {"单们": 单们, "后台栏目": "歌单夹", "可用歌数": 歌曲.objects.filter(已上架=True).count()},
    )


@要登录
def 编辑歌曲(请求, 编号=None):
    return _媒体编辑(请求, "歌", 编号)


@要登录
def 视频管理(请求):
    return _媒体列表(请求, "片")


@要登录
def 编辑视频(请求, 编号=None):
    return _媒体编辑(请求, "片", 编号)


@要登录
def 安利管理(请求):
    return _媒体列表(请求, "安")


@要登录
def 编辑安利(请求, 编号=None):
    return _媒体编辑(请求, "安", 编号)


# ================================================================ 正文实时预览
# 写文章页左边写、右边看。为什么不用前端库渲染 Markdown：
#   本站的渲染不只是「Markdown → HTML」，还做了三件额外的事
#     · 包裸 HTML（让 <div> 这类直接写在正文里的标签也能生效）
#     · 扶围栏（把没写 ` 的代码块救回来）
#     · 媒体预处理（!音频() 这类自定义语法、演示 iframe）
#   前端抄一套必然和最终页面不一致 —— 预览的价值就在于「所见即最终」。
#   所以预览走后端：把正文丢进同一个 渲染()，原样返回 HTML。
预览上限 = 400_000   # 40 万字封顶，防止手滑粘一整个数据库进来把进程拖死


@要登录
@require_POST
def 预览正文(请求):
    from 站点.工具 import 渲染

    正文 = 请求.POST.get("正文") or ""
    if len(正文) > 预览上限:
        return JsonResponse(
            {
                "成功": False,
                "错误": {
                    "信息": "正文太长（%d 字），预览只处理 %d 字以内"
                    % (len(正文), 预览上限)
                },
            },
            status=413,
        )

    try:
        HTML = 渲染(正文)
    except Exception as 错:  # 渲染炸了不该让整页 500，把原因送回编辑区
        return JsonResponse(
            {"成功": False, "错误": {"信息": "渲染出错：%s" % 错}}
        )

    return JsonResponse({"成功": True, "数据": {"HTML": HTML}})
