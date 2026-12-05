# -*- coding: utf-8 -*-
"""写作后台。不用 Django admin，自己做一套和前台同风格的界面。

为什么不用 admin：
    用户要的是 Typecho/Purple 那种「数据卡 + 侧栏分组 + Markdown 编辑器」
    的后台。admin 是给数据库管理员用的，长不出这个样。
    admin 还留着（/后台/），两者并存，互不影响。
"""
import io
import json
import os
import re
from urllib.parse import quote, urlencode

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
# 侧栏的顺序/改名规则跟前台是同一套逻辑，直接复用，别在后台再写一遍 ——
# 写两遍的话，以后加了新栏目，两边迟早对不上。
import 站点.上下文 as 上下文模块
from .models import 分类, 友链, 推荐视频, 歌曲, 歌单, 留言, 文章, 标签
from .models import 心情分组, 片单分组, 心情选项, 片单选项
from .models import 安利分类, 用户等级, 取用户等级
from .models import 片外分类, 片外收藏
from .models import 友链申请


def 要登录(视图):
    """没登录就跳我们自己的登录页（不是 admin 的）。

    跳转用 reverse() 而不是拼 "/写/登录/"，这样部署在 /zisheng/ 前缀下
    也能跳到正确地址（reverse 会自动带上脚本前缀）。

    **必须同时要求 is_staff。** 之前这里只判断 is_authenticated，导致
    放开访客注册以后，任何一个注册用户都能进写作后台改文章 —— 前台只需要
    「能留言、能点赞」，后台一律留给站长。
    安利那几页是例外（一级用户被授权管理收藏），走 要登录一级。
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


def 要登录一级(视图):
    """站长或一级用户能进（目前只给安利那几页用）。

    和 要登录 的差别：
      · 一级用户（站长在「用户等级」页授权过的）也放行
      · 没登录跳的是**前台登录页**而不是后台登录页 —— 后台登录只认
        is_staff，一级用户在那里永远登不进去；前台登录页登完按
        ?下一步= 原样送回来，正好。
    """

    def 包装(请求, *参数, **关键字):
        if not 请求.user.is_authenticated:
            return redirect(reverse("登录") + "?下一步=" + 请求.get_full_path())
        if 取用户等级(请求.user) > 1:
            messages.error(请求, "这一页要站长授权的一级用户才能进。")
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

    # select_related("分类__上级__上级")：模板里每行要显示「学习 / 前端 / Vue3」这种全路径，
    # 而 路径() 是顺着 .上级 一层层往上走的。只 select_related("分类") 的话，
    # 第二级往上每行都要再查一次库（30 行 × 2 次 = 60 条）——
    # 2026-11-25 量出来的 190 条查询里有一大半是这儿。
    # 分类层级最深按 3 级算（够用；再深就让它查，那种情况极少）。
    qs = (
        文章.objects
        .select_related("分类", "分类__上级", "分类__上级__上级")
        .prefetch_related("标签")
        .order_by("-创建时间")
    )

    if 关键词:
        qs = qs.filter(Q(标题__icontains=关键词) | Q(正文__icontains=关键词))
    if 状态 == "已发布":
        qs = qs.filter(已发布=True)
    elif 状态 == "草稿":
        qs = qs.filter(已发布=False)
    elif 状态 == "置顶":
        qs = qs.filter(置顶=True)
    # 按可见范围筛（2026-11-25）：站长要能一眼捞出「哪些只给了自己 / 哪些给了一级用户」。
    # 空串当公开，是兼容迁移前的老数据。
    elif 状态 == "仅自己":
        qs = qs.filter(已发布=True, 可见范围="仅自己")
    elif 状态 == "一级":
        qs = qs.filter(已发布=True, 可见范围="一级")
    elif 状态 == "仅公开":
        qs = qs.filter(已发布=True).filter(Q(可见范围="公开") | Q(可见范围=""))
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

    # 每个分类带「含下级」的文章数，筛选栏上要显示。
    #
    # 2026-11-25 性能修复：原来是
    #     for 类 in 树: 类.含下级数 = 类.文章数(含下级=True); 类.本级数 = 类.文章数()
    # 每个分类 2 次 count()，加上 子孙们()/路径() 各自又是查询 ——
    # 分类一多（现在 30 个）就变成 190+ 条 SQL，整页 228ms。
    # 现在改成：一次聚合拿到「每个分类有多少篇」，再在内存里按树累加，
    # 总查询数从 190 降到个位数。
    本级数表 = {
        行["分类_id"]: 行["数"]
        for 行 in 文章.objects.filter(已发布=True, 分类__isnull=False)
        .values("分类_id").annotate(数=Count("id"))
    }

    树 = _分类树()
    # 先记下每个分类的「本级数」，再自底向上把子分类的数加到父级，
    # 这样「含下级数」是一次遍历算出来的，不再查库。
    子们表 = {}
    for 类 in 树:
        子们表.setdefault(类.上级_id, []).append(类)
        # 用已经取到的父对象算全名，避免 路径() 里再顺着 上级 查一次
        类.本级数 = 本级数表.get(类.pk, 0)

    def 累加(父号):
        合计 = 本级数表.get(父号, 0)
        for 子 in 子们表.get(父号, []):
            合计 += 累加(子.pk)
        return 合计

    for 类 in 树:
        类.含下级数 = 累加(类.pk)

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
            # 可见范围（2026-11-25）：三个选项，认不出来就退回「公开」。
            # 为什么要在服务端兜一道：下拉是可以被改的，传个不存在的值进来
            # 会让 能看吗 落到 else 分支（返回 False），文章莫名变成谁也看不见。
            范围 = (数据.get("可见范围") or "").strip()
            对象.可见范围 = 范围 if 范围 in ("公开", "一级", "仅自己") else "公开"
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


# 「谁能看」的三档，按点一下往下轮一圈的顺序排（2026-11-25）。
# 为什么是循环切换而不是弹出下拉：列表页一行一个，弹下拉要重新定位、
# 还要处理「点外面关掉」，在手机上尤其别扭。循环点是列表页最省事的做法，
# 轮一圈正好回到原样，误点也能点回来。
可见范围轮 = ["公开", "一级", "仅自己"]

可见范围短名 = {"公开": "公开", "一级": "一级可看", "仅自己": "仅自己"}


@要登录
@require_POST
def 切换可见范围(请求, 编号):
    """列表页点一下「谁能看」，在三档之间轮换。

    为什么不用 GET：这是个写操作，GET 会被浏览器/爬虫预取，
    也可能被「刷新页面」重放 —— 一刷就把私密文章变公开是很糟的事。
    """
    对象 = get_object_or_404(文章, pk=编号)

    # 允许前端直接指定目标值（比如从下拉里选），没指定就轮下一个
    要的 = (请求.POST.get("到") or "").strip()
    if 要的 in 可见范围轮:
        新 = 要的
    else:
        当前 = 对象.可见范围 if 对象.可见范围 in 可见范围轮 else "公开"
        新 = 可见范围轮[(可见范围轮.index(当前) + 1) % len(可见范围轮)]

    对象.可见范围 = 新
    对象.save(update_fields=["可见范围", "修改时间"])
    return JsonResponse({
        "ok": True,
        "可见范围": 新,
        "短名": 可见范围短名.get(新, 新),
        # 草稿状态下这一栏其实不生效，前端据此提示一句，别让人以为已经公开了
        "已发布": 对象.已发布,
    })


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
            ("站点名", "我的博客"),
            # 站点昵称（2026-12-05）：印章、自称里那两个字。
            # 原来模板里到处写死「梦夏」（梦夏藏书 / 梦夏亲笔 / 梦夏影院…），
            # 开源以后别人想换成自己的名字，只能一个个改模板 —— 现在这里一处就够。
            ("站点昵称", "梦夏"),
            ("站点副标题", "因为热爱，所以才有动力"),
            ("站点域名", "example.com"),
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

        # ---- 首页封面聚焦点：两个滑杆各给左右/上下一个 0~100 的整数
        _存焦点("首屏焦点横屏", 改, "焦点横屏横", "焦点横屏纵", (50, 26))
        _存焦点("首屏焦点竖屏", 改, "焦点竖屏横", "焦点竖屏纵", (47, 50))

        # ---- 侧栏：顺序 + 改名
        # 顺序用「键名列表」存，刚好和 组侧栏() 读的 侧栏顺序 对上。
        # 前端是一排可拖动/上下移的条目，每项带 <input name="侧栏键">。
        键们 = [键.strip() for 键 in 改.getlist("侧栏键") if 键.strip()]
        认识的 = {项["键"] for 项 in 上下文模块.默认导航}
        键们 = [键 for 键 in 键们 if 键 in 认识的]
        if 键们:
            _写配置项("侧栏顺序", 键们)

        # 改名：每项一个 <input name="侧栏名_键">，空串表示用默认名
        新命名 = {}
        for 项 in 上下文模块.默认导航:
            新名 = (改.get("侧栏名_" + 项["键"]) or "").strip()
            if 新名 and 新名 != 项["名"]:
                新命名[项["键"]] = 新名
        _写配置项("侧栏命名", 新命名)

        messages.success(请求, "已保存。刷新前台就能看到。")
        return redirect("后台设置")

    数据 = {
        "能改的": {
            "站点名": 本机配置.站点名,
            "站点昵称": getattr(本机配置, "站点昵称", "梦夏"),
            "站点副标题": 本机配置.站点副标题,
            "站点域名": 本机配置.站点域名,
            "一句话": 本机配置.一句话,
            "备案号": 本机配置.备案号,
            "头像下字": getattr(本机配置, "头像下字", "记录我的成长"),
            "关于副题": getattr(本机配置, "关于副题", ""),
            "关于正文": getattr(本机配置, "关于正文", ""),
        },
        # 后台表单要显示「当前排在哪、现在叫什么」
        "侧栏项们": 上下文模块.组侧栏(本机配置),
        "焦点横屏": 上下文模块.取焦点(本机配置, "首屏焦点横屏", (50, 26)),
        "焦点竖屏": 上下文模块.取焦点(本机配置, "首屏焦点竖屏", (47, 50)),
        "后台栏目": "设置",
    }
    return render(请求, "后台设置.html", 数据)


def _存焦点(项名, 表单, 横键, 纵键, 兜底):
    """把一个聚焦点写进 配置.py，值形如 (50, 26)。

    为什么两个数都要夹在 0~100：
        滑杆只能给这个范围，但 POST 是可以伪造的。超出范围不报错，
        直接夹住 —— 配置项坏掉会让首页背景错位，比夹一下难受得多。
    """
    def 取(键, 默认):
        try:
            return max(0, min(100, int(round(float(表单.get(键, 默认))))))
        except (TypeError, ValueError):
            return 默认

    横 = 取(横键, 兜底[0])
    纵 = 取(纵键, 兜底[1])
    _写配置项(项名, (横, 纵))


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


def _读视频秒数(字段):
    """读上传视频的真实时长（秒）。读不到返回 0。

    为什么不怕失败：时长只服务「随机播放从中间接上」，读不到就从头放，
    完全不影响播放本身。所以这里任何异常都吞掉、返回 0，
    绝不让一次读时长失败把「保存成功」变成 500。
    """
    try:
        import json
        import subprocess

        from django.conf import settings

        路径 = os.path.join(settings.MEDIA_ROOT, str(字段))
        if not os.path.isfile(路径):
            return 0
        # 用 ffprobe（如果装了）。没装就返回 0，用户还能手填。
        结果 = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", 路径],
            capture_output=True, timeout=20,
        )
        if 结果.returncode != 0:
            return 0
        数据 = json.loads(结果.stdout.decode("utf-8", "replace") or "{}")
        for 流 in 数据.get("streams") or []:
            if 流.get("codec_type") == "video":
                时长 = 流.get("duration") or (数据.get("format") or {}).get("duration")
                if 时长:
                    return max(0, int(round(float(时长))))
    except Exception:
        return 0
    return 0


def _写配置项(键, 值):
    """改 配置.py 里的某一项（只改这一行，别整份重写）。

    为什么不用 网站设置 那段整份生成：那样每加一个配置项都要同步改两处，
    早晚会忘（导出的配置里少了新项，保存一次就丢了）。这里只动目标行。
    """
    路径 = os.path.join(本机配置.根目录, "配置.py")
    with open(路径, "r", encoding="utf-8") as 读:
        行们 = 读.read().split("\n")

    # 空值也写成对应的空容器，别一律退化成空串（2026-11-24）：
    #   原来写的是 `值 or ""`，于是空的列表 / 字典会被写成 ''，
    #   读回来变成字符串 —— 侧栏顺序和改名要存 [] / {}，
    #   被降级成字符串后类型就对不上了（虽然读的地方有兜底，但那是补丁不是正解）。
    # 判断用 `是 None`，不用 `or ""`：空列表本身是合法值，不该被替换掉。
    if 值 is None:
        值 = ""
    新行 = "%s = %r" % (键, 值)

    找到 = False
    for 序, 行 in enumerate(行们):
        # 行首必须是「键 + 空格/=」，否则 «站点名» 会误伤 «站点名字» 这种同前缀的项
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


def _抓原页面封面(地址):
    """读取原页面的 og:image/twitter:image，返回可直接使用的封面外链。"""
    from urllib.parse import urljoin, urlparse
    import urllib.request

    地址 = (地址 or "").strip()
    if not 地址:
        return None, "先填原页面地址。"
    if not 地址.startswith(("http://", "https://")):
        地址 = "https://" + 地址
    解析 = urlparse(地址)
    if 解析.scheme not in ("http", "https") or not 解析.netloc:
        return None, "这个原页面地址无效。"
    if _内网主机.match(解析.hostname or ""):
        return None, "内网地址不给抓。"
    请求头 = {"User-Agent": "Mozilla/5.0 (compatible; blog-cover-fetcher/1.0)"}
    try:
        响应 = urllib.request.urlopen(urllib.request.Request(地址, headers=请求头), timeout=8)
        文本 = 响应.read(800_000).decode(响应.headers.get_content_charset() or "utf-8", errors="ignore")
    except Exception:
        return None, "原页面暂时打不开。"
    候选 = []
    for 属性 in ("og:image", "twitter:image", "twitter:image:src"):
        命中 = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']+)' % re.escape(属性), 文本, re.I)
        if 命中:
            候选.append(urljoin(地址, 命中.group(1).strip()))
    for 图址 in 候选:
        if urlparse(图址).scheme in ("http", "https"):
            return 图址, "原页面封面抓到了。"
    return None, "原页面没有提供可用的封面。"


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
        # 心情夹 是外键（能自建分组）；旧的 心情 文本不在表单里 ——
        # 它由 save() 自动同步，露出来给人改反而会两边打架。
        fields = ["歌名", "歌手", "封面", "封面外链", "网易云编号", "音频", "歌词", "歌词翻译",
                  "时长", "歌单们", "心情夹", "想说的话", "已上架", "排序"]
        widgets = {
            "想说的话": forms.Textarea(attrs={"rows": 4}),
            "歌单们": forms.CheckboxSelectMultiple,
            "心情夹": forms.Select(attrs={"class": "下拉"}),
            # 歌词是 LRC 原文，好几百行，得给个能看能改的框
            "歌词": forms.Textarea(attrs={"rows": 10, "class": "文本域"}),
            "歌词翻译": forms.Textarea(attrs={"rows": 6, "class": "文本域"}),
            "封面外链": forms.URLInput(attrs={"placeholder": "https://p2.music.126.net/…"}),
        }
        labels = {"歌单们": "放进哪些歌单", "心情夹": "心情", "歌词": "歌词（LRC）"}


class 视频表单(forms.ModelForm):
    class Meta:
        model = 推荐视频
        # 片单夹 同上：外键，能自建
        # 时长秒（2026-11-25）：随机播放要在片子的真实时长里抽起播点，
        # 「片长」那栏是人写的自由文本（「1 小时 32 分」），解析不可靠，所以单列一个准数。
        # 外站直链 / 外站嵌页 / 集号 / 可见范围：2026-11-25 新增，
        # 用来接「用资源站的播放器放，不走我们的带宽」这条路。
        fields = ["标题", "封面", "封面外链", "B站号", "视频文件",
                  "外站直链", "外站嵌页", "集号", "可见范围",
                  "片单夹", "片长", "时长秒",
                  "推荐指数", "作者", "原页", "一句话", "推荐语", "已上架", "排序"]
        widgets = {
            "推荐语": forms.Textarea(attrs={"rows": 6}),
            "片单夹": forms.Select(attrs={"class": "下拉"}),
            "可见范围": forms.Select(attrs={"class": "下拉"}),
            "封面外链": forms.URLInput(attrs={"placeholder": "https://i0.hdslb.com/…"}),
            "时长秒": forms.NumberInput(attrs={"placeholder": "整数秒，例如 5520 = 1 小时 32 分"}),
            "外站直链": forms.URLInput(attrs={"placeholder": "https://…/index.m3u8"}),
            "外站嵌页": forms.URLInput(attrs={"placeholder": "https://…/vodplay/19478-1-2.html"}),
            "集号": forms.TextInput(attrs={"placeholder": "S01E02 或 第02集"}),
        }
        labels = {"片单夹": "片单"}


class 片外收藏表单(forms.ModelForm):
    class Meta:
        model = 片外收藏
        fields = ["标题", "简介", "分类", "原页面地址", "封面", "封面外链", "已上架", "排序"]
        widgets = {
            "简介": forms.Textarea(attrs={"rows": 4}),
            "分类": forms.Select(attrs={"class": "下拉"}),
            "原页面地址": forms.URLInput(attrs={"placeholder": "https://"}),
            "封面外链": forms.URLInput(attrs={"placeholder": "https://"}),
        }


class 安利表单(forms.ModelForm):
    class Meta:
        model = 友链
        # 分类夹 是外键（能自建分类）；旧的 分组 文本不在表单里 ——
        # 它由 save() 自动同步，露出来给人改反而会两边打架。
        fields = ["种类", "名字", "地址", "描述", "分类夹", "隐藏", "封面", "已上架", "排序"]
        widgets = {
            "地址": forms.URLInput(attrs={"placeholder": "https://"}),
            "分类夹": forms.Select(attrs={"class": "下拉"}),
        }
        labels = {"分类夹": "分类"}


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
        # ---- 分类查看：一首歌按哪个字段归类，左边那列子目就按它的选项列出来
        # 注意这里换成了 心情夹（外键）：原来按文本 心情 筛，分组改了名就对不上
        "分类字段": "心情夹",
        "分类选项": [],          # 运行时从 心情分组 现取（见 _可选分类）
        "分类动态": True,
        "分类关系": "外键",
        "分类文本字段": "心情",
        "分类名": "心情",
        "分组模型": 心情分组,
        "搜索字段": ["歌名", "歌手"],
        "默认序": "排",
        # 来源筛选：本地音频 vs 只有网易云 ID（外链）
        "来源字段": "音频",
        "来源选项": [("有", "本站有音频"), ("空", "只有网易云")],
        # 归属筛选：属于哪个歌单。这个不走 _分类项，因为歌单是另一张表、可增可减
        "归属字段": "歌单们",
        # 表单分组：(组名, 提示, 字段们)
        "分组": [
            ("这首歌", "", ["歌名", "歌手", "封面", "封面外链"]),
            ("从哪儿放", "二选一：网易云 ID，或者上传一个本地音频。填了 ID 可以点「拉信息」自动填", ["网易云编号", "音频"]),
            ("歌词", "点「拉信息」会把网易云的歌词连时间轴一起拿过来，有翻译也一起；留空就显示「纯音乐，请欣赏」", ["歌词", "歌词翻译", "时长"]),
            ("归到哪一单", "不勾也行，那样它就只出现在前台的「全部收藏」里", ["歌单们"]),
            ("那天的心情", "可选。下拉里没有想要的？先去「歌单分组」页建一个", ["心情夹", "想说的话"]),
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
        "分类字段": "片单夹",
        "分类选项": [],
        "分类动态": True,
        "分类关系": "外键",
        "分类文本字段": "片单",
        "分类名": "片单",
        "分组模型": 片单分组,
        "搜索字段": ["标题", "作者"],
        "默认序": "排",
        "来源字段": "视频文件",
        "来源选项": [("有", "本站有视频"), ("空", "只在 B 站")],
        "分组": [
            ("这部片子", "填了 BV 号可以点「拉信息」自动填标题、UP 主、原链接、片长、封面外链", ["标题", "封面", "封面外链", "片单夹", "片长", "时长秒"]),
            ("从哪儿放", "四种选一个填就行（本地 > 外站直链 > 外站播放页 > B站）。"
                       "「外站直链」填 m3u8/mp4 地址：前台直接用 <video> 播它，视频流量全走资源站，"
                       "不经我们；放不出来会自动换成「外站播放页」那个 iframe。"
                       "「集号」写 S01E02 这种，同一部剧的各集靠它区分",
             ["B站号", "视频文件", "外站直链", "外站嵌页", "集号"]),
            ("出处", "B 站 / 外站的片子要写清是谁做的、原页在哪，前台会显示成可点的出处", ["作者", "原页"]),
            ("推荐", "", ["推荐指数", "一句话", "推荐语"]),
            ("上架", "「谁能看」选「只给站长和一级用户看」时，访客在排片表里看不到这部", ["已上架", "可见范围", "排序"]),
        ],
    },
    "片外": {
        "模型": 片外收藏,
        "表单": 片外收藏表单,
        "栏目": "片外收藏",
        "列表路由": "后台片外收藏",
        "编辑路由": "后台片外收藏改",
        "新增路由": "后台片外收藏新",
        "叫法": "片外收藏",
        "量词": "条",
        "标题字段": "标题",
        "页名": "片外收藏管理",
        "说明": "这里收录只推荐、点击后去原页面观看的内容；不会进入本站视频播放器。",
        "前台路由": "视频",
        "分类字段": "分类",
        "分类选项": [],
        "分类动态": True,
        "分类关系": "外键",
        "分类名": "片外分类",
        "不设分类文本字段": True,
        "分组模型": 片外分类,
        "搜索字段": ["标题", "简介"],
        "默认序": "排",
        "分组": [
            ("收藏内容", "点击后会直接打开原页面，不在本站播放", ["标题", "简介", "分类", "原页面地址", "封面", "封面外链"]),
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
        # 分类从自由文本升级成了外键（安利分类 表）：下拉里选、后台能建能改名，
        # 「工具」和「工具类」不会再被前台当成两个抽屉
        "分类字段": "分类夹",
        "分类选项": [],          # 运行时从 安利分类 现取（见 _动态分类选项）
        "分类动态": True,
        "分类关系": "外键",
        "分类文本字段": "分组",
        "分类名": "分类",
        "分组模型": 安利分类,
        "搜索字段": ["名字", "地址", "描述"],
        "默认序": "排",
        # 来源筛选：公开的 vs 只给站长和一级用户看的
        "来源字段": "隐藏",
        "来源选项": [("隐", "只看私藏"), ("开", "只看公开")],
        # 列表页上方按「种类」分两栏切换；新增时默认落在当前那一栏
        "分栏": ("种类", 友链.种类选项),
        "分组": [
            ("这是哪儿", "", ["种类", "名字", "地址"]),
            ("安利一句", "收藏的网站选个分类，前台会按分类装进不同的抽屉", ["描述", "分类夹", "封面"]),
            ("给谁看", "打开「隐藏」后，只有站长和一级用户能在安利页看到这一条", ["隐藏"]),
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


def _回列表(说明书, 栏=None, 请求=None):
    """操作完跳回列表。

    为什么要把当前筛选条件带回去：
        在「心情=深夜、只看已下架」这一屏里点了个上架，如果不带条件回去，
        会一下跳到「全部、默认排序」的第 1 页，刚才筛的东西全丢了，
        用户得重新点四遍。带上 ?类=&态=&页= 就停在原地。
    """
    地址 = reverse(说明书["列表路由"])
    参数 = {}
    if 栏:
        参数["栏"] = 栏
    if 请求 is not None:
        # 只搬运筛选要用的那几个键，别把 动作/编号 之类也塞进地址
        for 键 in ("类", "源", "态", "单", "序", "找", "页"):
            值 = (请求.GET.get(键) or 请求.POST.get(键) or "").strip()
            if 值:
                参数[键] = 值
    if 参数:
        from urllib.parse import urlencode

        地址 += "?" + urlencode(参数)
    return redirect(地址)


媒体每页条数 = 40


def _分类项(说明书, 当前, 键="类", 选了空=False):
    """把「按什么归类」这一组做成一列可点的子目，每个带数量。

    为什么数量要按「除自己以外所有筛选条件」算：
        点「深夜」的时候如果有 0 首，那这个子目就是死路。
        所以每算一项，都先套上当前其它所有筛选（关键词、上架、来源……），
        再单独把这一项自己的条件摘掉 —— 这样数字永远是真点进去能看到的数。
    有 0 条的子目不隐藏，灰着显示：让人知道「这一类目前是空的」，
    比整块消失好（消失会让人以为筛选坏了）。

    两种取值方式：
        · 固定选项（歌曲的心情、视频的片单）：选项写在 说明书["分类选项"] 里
        · 动态取值（安利的分组是自由文本）：用 _动态分类选项 从库里现数
    """
    字段 = 说明书.get("分类字段")
    if not 字段:
        return None

    if 说明书.get("分类动态"):
        选项们 = _动态分类选项(说明书, 字段)
    else:
        选项们 = 说明书["分类选项"]

    基准 = 说明书["_基准"]

    行们 = []
    # 第一项永远是「全部」，它不带这个字段的条件
    行们.append({
        "值": "", "名": "全部", "数": 基准.count(), "当前": 当前 == "",
    })
    for 值, 名 in 选项们:
        if 说明书.get("分类关系") == "外键":
            # 外键的「没归类」是 NULL，值 是分组主键
            子查 = 基准.filter(**{字段 + "__isnull": True}) if 值 == "" \
                else 基准.filter(**{字段 + "_id": int(值)})
        else:
            子查 = 基准.filter(**{字段: 值})
        数 = 子查.count()
        # 「没归类」也是一项，但它的值同样是空串：光看 当前 == 值 会和「全部」同时选中。
        # 所以用「有没有传这个参数」区分：传了 ?类=（带等号、值空）= 选了没归类；
        # 完全不传 = 全部。（模板里 全部 链到 ?类=，没归类 链到 ?类=&…，见下）
        是当前 = (当前 == 值) if 值 else (当前 == "" and 选了空)
        行们.append({
            "值": 值,
            "名": ("没归类" if 值 == "" else 名),
            "数": 数,
            "当前": 是当前,
            "灰": 数 == 0 and not 是当前,
        })
    return {"字段": 字段, "键": 键, "名": 说明书["分类名"], "行们": 行们, "当前": 当前}


def _动态分类选项(说明书, 字段):
    """分类的选项从哪儿来。两种：

        · 外键分类（歌曲的心情、视频的片单）：读 分组模型 里的每一行，
          值是主键（字符串），名是分组名。这样后台新建的分组立刻出现在筛选项里。
        · 自由文本（安利的分组）：把库里现有用词去重列出来。

    为什么外键要单独一条分支而不是共用一个 "现取"：
        外键的合法值是「分组表里的主键」，不是「歌曲表里出现过的值」——
        一个刚建好、还没有歌归进去的分组也必须列出来，否则没法往里放第一首。
    """
    from django.db.models import Count as 计数

    if 说明书.get("分类关系") == "外键":
        模型组 = 说明书["分组模型"]
        选项们 = [(str(组.pk), 组.名字) for 组 in 模型组.objects.all()]
        # 「没归类」也要能点：值用空串，视图里认成 NULL。
        # 不补这一项，那些还没归类的记录就只能在「全部」里翻。
        选项们.append(("", "没归类"))
        return 选项们

    模型 = 说明书["模型"]
    行们 = (
        模型.objects.values(字段)
        .annotate(数=计数("id"))
        .order_by("-数")
    )
    选项们 = []
    有空的 = False
    for 行 in 行们:
        值 = (行[字段] or "").strip()
        if not 值:
            有空的 = True
            continue
        选项们.append((值, 值))
    if 有空的:
        选项们.append(("", "没归类"))
    return 选项们


def _套来源(qs, 说明书, 当前来源):
    """「本站有没有文件」这一筛。

    为什么不直接用 __isnull：
        FileField 在没传文件时存的是空字符串，**不是 NULL**。
        实测 419 首里 182 首没有本地音频，它们的 音频 全是 ''，
        所以 filter(音频__isnull=True) 永远是 0 条 —— 这个坑不明显，
        表现是「点了『只有网易云』结果是空的」。

    为什么用 Q 而不是 union：
        union 出来的结果集不能再 filter（分类子目还要在上面数数量），
        会报 NotSupportedError: Calling QuerySet.filter() after union() is not supported。
        Q 就是一个普通条件，后面随便接着筛。

    安利的「来源」是布尔字段（隐藏），不是文件字段，单独一支：
        隐 = 只看隐藏收藏；开 = 只看公开的。
    """
    字段 = 说明书["来源字段"]
    if 字段 == "隐藏":
        return qs.filter(隐藏=(当前来源 == "隐"))
    空 = Q(**{字段: ""}) | Q(**{字段 + "__isnull": True})
    return qs.filter(空) if 当前来源 == "空" else qs.exclude(空)


def _可选分类(说明书):
    """这个媒体种类「按什么归类」的合法选项列表。固定选项和动态取值都从这里走。"""
    if 说明书.get("分类动态"):
        return _动态分类选项(说明书, 说明书["分类字段"])
    return 说明书["分类选项"]


def _媒体列表(请求, 种):
    说明书 = 媒体种类[种]
    模型 = 说明书["模型"]
    分栏字段, 当前栏 = _分栏(请求, 说明书)

    # 准入（2026-11-25 扩过一次）：
    #   · 安利：一级用户本来就能管
    #   · 歌 / 片：一级用户能**看**（用户要「像安利那样，站长和一级用户都能看的地方」），
    #     但不能改 —— 只读身份在下面 只读 那个变量里，模板据此隐藏所有按钮。
    #   · 别的种类（片外收藏等）：仍只有站长。
    只读 = not 请求.user.is_staff
    if 种 not in ("安", "歌", "片") and 只读:
        messages.error(请求, "这一页只有站长能进。")
        return redirect(reverse("我的账户"))

    # 只读身份不许写：不然「只能看」只是把按钮藏了，手拼一个 POST 照样能删。
    # 这是权限该落的地方 —— 界面隐藏是给人看的，服务端拦截才是真的拦住。
    if 请求.method == "POST" and 只读:
        messages.error(请求, "你只能浏览，改动要请站长来。")
        return _回列表(说明书, 当前栏, 请求)

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")

        # ---------------------------------------------------------- 批量
        # 一次勾好几行再动手。为什么按「同一类动作 + 同一批勾选」做：
        #   419 首歌里想把「没归类」的几十首一次性补上心情，逐个点进去改是不现实的。
        if 动作 in ("批量上架", "批量下架", "批量删除", "批量归类", "批量隐藏", "批量公开"):
            勾了 = 请求.POST.getlist("勾")
            对象们 = 模型.objects.filter(pk__in=[号 for 号 in 勾了 if 号.isdigit()])
            数 = 对象们.count()
            if not 数:
                messages.warning(请求, "没勾任何一条")
                return _回列表(说明书, 当前栏)
            if 动作 == "批量上架":
                对象们.update(已上架=True)
                messages.success(请求, "%d %s已上架" % (数, 说明书["量词"]))
            elif 动作 == "批量下架":
                对象们.update(已上架=False)
                messages.success(请求, "%d %s已下架" % (数, 说明书["量词"]))
            elif 动作 == "批量删除":
                对象们.delete()
                messages.success(请求, "已删除 %d %s" % (数, 说明书["量词"]))
            elif 动作 in ("批量隐藏", "批量公开"):
                # 只有安利有「隐藏」字段；别的种类传了这个动作也不该炸
                if 说明书.get("来源字段") != "隐藏":
                    messages.error(请求, "这一类没有隐藏功能")
                    return _回列表(说明书, 当前栏, 请求)
                藏 = 动作 == "批量隐藏"
                对象们.update(隐藏=藏)
                messages.success(
                    请求, "%d %s已设为「%s」" % (数, 说明书["量词"],
                    "只给站长和一级用户看" if 藏 else "所有人可见"),
                )
            else:
                # 批量归类：把勾中的都改成下拉里选的那一类
                字段 = 说明书["分类字段"]
                新值 = 请求.POST.get("新分类") or ""
                合法 = {值 for 值, _ in _可选分类(说明书)}
                if 新值 not in 合法:
                    messages.error(请求, "选一个有效的「%s」" % 说明书["分类名"])
                else:
                    if 说明书.get("分类关系") == "外键":
                        # 外键：值 是分组主键；空值 = 清空（NULL）
                        # 注意不能用 update(心情夹=...) 之后不管 心情 文本 ——
                        # update() 绕过 save()，同步不会发生，所以这里手动带上文本
                        组 = 说明书["分组模型"].objects.filter(pk=int(新值)).first() if 新值 else None
                        改 = {字段: 组}
                        if 说明书.get("分类文本字段") and not 说明书.get("不设分类文本字段"):
                            改[说明书["分类文本字段"]] = 组.名字 if 组 else ""
                    else:
                        改 = {字段: 新值}
                    对象们.update(**改)
                    messages.success(
                        请求, "%d %s的「%s」改成「%s」"
                        % (数, 说明书["量词"], 说明书["分类名"],
                           (组.名字 if 说明书.get("分类关系") == "外键" and 组 else 新值) or "没归类"),
                    )
            return _回列表(说明书, 当前栏, 请求)

        # ---------------------------------------------------------- 单条
        # 提交协议（和模板里那张大表配套）：
        #   列表、上架钮、排序框、删都塞在同一个 <form> 里 —— 因为批量勾选需要
        #   复选框和它们同表。一个 <form> 里不能有多个同名文本框，所以：
        #     · 动作走 <button name="动作" value="切换上架|删除|排序">（哪个按钮被点交哪个值）
        #     · 编号走 <button name="编号" value="{{ 条.pk }}">（每行一个，只有被点的那行的按钮会提交）
        #     · 排序值走该行的 <input name="排序值">，只有一个，不会冲突
        #   这就是为什么这里用 请求.POST.get("编号") 就能精确指到被点的那一行。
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
                对象.排序 = int(请求.POST.get("排序值") or 0)
                对象.save(update_fields=["排序"])
                messages.success(请求, "「%s」的排序改成 %d" % (名, 对象.排序))
            except ValueError:
                messages.error(请求, "排序只能填整数")
        return _回列表(说明书, 当前栏, 请求)

    # ---------------------------------------------------------- 读条件
    关键词 = (请求.GET.get("找") or "").strip()
    # 「没归类」和「全部」的值都是空串，只能靠「参数在不在」区分：
    #   ?类=        → 选了「没归类」（key 存在、值为空）
    #   没有 类 参数 → 什么都没选（全部）
    选了分类 = "类" in 请求.GET
    当前分类 = (请求.GET.get("类") or "").strip()
    当前来源 = (请求.GET.get("源") or "").strip()
    当前状态 = (请求.GET.get("态") or "").strip()
    当前归属 = (请求.GET.get("单") or "").strip()
    当前序 = (请求.GET.get("序") or "").strip() or 说明书["默认序"]
    当前星 = (请求.GET.get("星") or "").strip()

    全部 = 模型.objects.all()
    栏们 = []
    if 分栏字段:
        for 值, 名 in 说明书["分栏"][1]:
            栏们.append({"值": 值, "名": 名, "数": 全部.filter(**{分栏字段: 值}).count(), "当前": 值 == 当前栏})
        全部 = 全部.filter(**{分栏字段: 当前栏})

    总数 = 全部.count()
    上架数 = 全部.filter(已上架=True).count()

    # ---------------------------------------------------------- 左栏附加块
    # 这三块（心情 / 歌单 / 推荐指数）要「数字按其它条件算、自己摘掉」，
    # 所以基准一律先扣掉自己那一项，见每一块自己的 filter。
    基础 = 全部

    歌单们 = []
    if 种 == "歌":
        for 单 in 歌单.objects.all():
            数 = 基础.filter(歌单们=单).count()
            歌单们.append({
                "值": str(单.pk), "名": 单.名字, "数": 数,
                "当前": 当前归属 == str(单.pk), "灰": 数 == 0,
            })
        没归数 = 基础.filter(歌单们__isnull=True).count()
        if 没归数:
            歌单们.append({
                "值": "无", "名": "没归任何单", "数": 没归数,
                "当前": 当前归属 == "无", "灰": False,
            })

    星们 = []
    if 种 == "片":
        for 值, 名 in 推荐视频.推荐指数选项:
            数 = 基础.filter(推荐指数=值).count()
            星们.append({
                "值": str(值), "名": 名 + "（%d 星）" % 值, "数": 数,
                "当前": 当前星 == str(值), "灰": 数 == 0,
            })

    # 分类子目的数量要按「其它条件都套上、只摘掉自己」算，所以这里先算一份基准
    说明书["_基准"] = 全部.filter(**{说明书["标题字段"] + "__icontains": 关键词}) if 关键词 else 全部
    if 当前来源 and 说明书.get("来源字段"):
        说明书["_基准"] = _套来源(说明书["_基准"], 说明书, 当前来源)
    if 当前状态:
        说明书["_基准"] = 说明书["_基准"].filter(已上架=(当前状态 == "上架"))
    分类块 = _分类项(说明书, 当前分类, 选了空=选了分类)

    # 批量条上「改分类」的下拉：动态分类（心情 / 片单 / 安利分类）的选项
    # 要从库里现取。原来模板直接读 说明书.分类选项，而那三份都是 [] 占位，
    # 下拉一直是空的（老 bug，这次顺手修）。浅拷一份说明书再填，
    # 不往全局字典里塞请求级的数据。
    批量分类选项 = _可选分类(说明书) if 说明书.get("分类字段") else []

    # ---------------------------------------------------------- 套条件
    qs = 全部
    if 关键词:
        # 歌能按歌名或歌手搜；只搜歌名的话，记得住歌手记不住歌名就白找了
        查法 = 说明书.get("搜索字段") or [说明书["标题字段"]]
        或 = Q()
        for 字段 in 查法:
            或 |= Q(**{字段 + "__icontains": 关键词})
        qs = qs.filter(或)
    if (当前分类 or 选了分类) and 说明书.get("分类字段"):
        字段 = 说明书["分类字段"]
        外键 = 说明书.get("分类关系") == "外键"
        if 当前分类:
            if 当前分类.isdigit():
                # 外键：值是分组的主键。不存在的号交给 filter 自己返回空，
                # 但先确认一下分组还在，免得删了组之后这个筛选变成死链接
                if 外键 and not 说明书["分组模型"].objects.filter(pk=int(当前分类)).exists():
                    当前分类 = ""
                    选了分类 = False
                else:
                    qs = qs.filter(**{字段 + ("_id" if 外键 else ""): int(当前分类) if 外键 else 当前分类})
            else:
                合法 = {值 for 值, _ in _可选分类(说明书) if 值}
                if 当前分类 in 合法:
                    qs = qs.filter(**{字段: 当前分类})
                else:
                    # 传了个不认识的类（手改地址、老书签）：退回全部，
                    # 别给一个空列表让人以为数据没了
                    当前分类 = ""
                    选了分类 = False
        else:
            # 传了 ?类=（带等号、值空）= 要「没归类」这一栏。
            # 注意不能先判断 `当前分类 in 合法` 再判断这里：
            # 空串本身就在选项里（它代表「没归类」），那样永远走不到这一支。
            # 而且外键的「没归类」是 NULL，不是空字符串 —— 两种写法不一样
            qs = qs.filter(**{字段 + "__isnull": True}) if 外键 else qs.filter(**{字段: ""})
    if 当前状态:
        qs = qs.filter(已上架=(当前状态 == "上架"))
    if 当前来源 and 说明书.get("来源字段"):
        qs = _套来源(qs, 说明书, 当前来源)
    if 当前归属 and 说明书.get("归属字段"):
        if 当前归属 == "无":
            qs = qs.filter(**{说明书["归属字段"] + "__isnull": True})
        elif 当前归属.isdigit():
            qs = qs.filter(**{说明书["归属字段"]: int(当前归属)})
        else:
            当前归属 = ""
    if 当前星 and 种 == "片" and 当前星.isdigit():
        qs = qs.filter(推荐指数=int(当前星))
    elif 当前星:
        当前星 = ""

    # ---------------------------------------------------------- 排序
    qs = {
        "-新": qs.order_by("-添加时间"),
        "名": qs.order_by(说明书["标题字段"]),
    }.get(当前序, qs.order_by("排序", "-添加时间"))
    if 当前序 not in ("-新", "名"):
        当前序 = "排"

    # ---------------------------------------------------------- 分页
    # 419 首歌一页铺到底就是这个页面 895KB 的原因：每次打开都要把四百行 HTML
    # 全部发下来，滚也滚不完。分成 40 条一页，翻页的条件全部带着走。
    #
    # prefetch_related("歌单们")（2026-11-25 性能）：模板里每行要画这首歌
    # 属于哪些歌单（`条.歌单们.all`），不预取就是每首歌一次多对多查询 ——
    # 40 行多 40 条 SQL。预取之后固定 1 条。
    # 用 is_related 判断，只有歌曲模型才有这个字段，别让别的种类炸掉。
    if 种 == "歌":
        qs = qs.prefetch_related("歌单们")
    分页 = Paginator(qs, 媒体每页条数)
    页对象 = 分页.get_page(请求.GET.get("页"))

    条件 = {}
    # 「类」选了「没归类」时值是空串，但它是**选中了筛选**，
    # 所以单独记一笔，别被 `if 值` 漏掉（漏掉的话，点歌单就会把它丢掉）。
    if 选了分类:
        条件["类"] = 当前分类
    for 键, 值 in (("栏", 当前栏), ("态", 当前状态),
                   ("源", 当前来源), ("单", 当前归属), ("星", 当前星),
                   ("序", "" if 当前序 == "排" else 当前序), ("找", 关键词)):
        if 值:
            条件[键] = 值

    def 留(键, 值=None):
        """「保留其它所有筛选、只把 键 改成 值」拼出地址。

        为什么要这么一层：
            左栏点「深夜」不能把「只看本站有音频」丢了，否则一叠加就回到全部，
            用户得每次把条件重打一遍。这里统一从一个 dict 复制再改一项，
            就不会出现「有的链接带条件、有的忘了带」这种半残状态。
        值传 None 表示「把这一项删掉」（点回「全部」时用）。
        值传 "" 且这一项是「类」时，表示「没归类」—— 要带等号留着，不能删。
        """
        新 = dict(条件)
        if 值 is None:
            新.pop(键, None)
        elif 值 == "" and 键 != "类":
            新.pop(键, None)
        else:
            新[键] = 值
        return "?" + urlencode(新) if 新 else "?"

    # 给每个可点的项预先算好地址。模板里没法给 Python 函数传参，
    # 所以链接必须在视图里算完，模板只管把 href 贴上去。
    if 分类块:
        键 = 分类块["键"]
        for 行 in 分类块["行们"]:
            if 行["名"] == "全部":
                # 点「全部」= 把这一项彻底去掉（不是设成空串）
                新条件 = {k: v for k, v in 条件.items() if k != 键}
                行["址"] = "?" + urlencode(新条件) if 新条件 else "?"
                行["是全部"] = True
                # 「全部」只在真的什么都没选时才算选中；
                # ?类=（选没归类）时它不该亮着，否则两行同时高亮
                行["当前"] = not 选了分类
            elif 行["值"] == "":
                # 「没归类」：要传一个空值的 类 参数，靠「带上等号」和「全部」区分
                行["址"] = 留(键, "")
                行["是全部"] = False
            else:
                行["址"] = 留(键, 行["值"])
                行["是全部"] = False

    for 单 in 歌单们:
        单["址"] = 留("单", 单["值"])
    for 星 in 星们:
        星["址"] = 留("星", 星["值"])

    序选项 = [
        {"值": "排", "名": "按排序"},
        {"值": "-新", "名": "最新加的"},
        {"值": "名", "名": "按名字"},
    ]
    for 序 in 序选项:
        序["址"] = 留("序", None if 序["值"] == "排" else 序["值"])

    态址 = {
        "全": 留("态", None),
        "上": 留("态", "上架"),
        "下": 留("态", "下架"),
    }
    源址们 = [
        {"值": 值, "名": 名, "址": 留("源", None if 当前来源 == 值 else 值)}
        for 值, 名 in (说明书.get("来源选项") or [])
    ]

    # 翻页也要把条件带上：翻到第 2 页不能退回「全部」
    上页址 = 留("页", str(页对象.previous_page_number())) if 页对象.has_previous() else "?"
    下页址 = 留("页", str(页对象.next_page_number())) if 页对象.has_next() else "?"

    return render(
        请求,
        "后台媒体列表.html",
        {
            "说明书": 说明书,
            "种": 种,
            "条目们": 页对象.object_list,
            "页": 页对象,
            "关键词": 关键词,
            "上架数": 上架数,
            "总数": 总数,
            "栏们": 栏们,
            "当前栏": 当前栏,
            "当前分类": 当前分类,
            "选了分类": 选了分类,
            "当前来源": 当前来源,
            "当前状态": 当前状态,
            "当前归属": 当前归属,
            "当前序": 当前序,
            "当前星": 当前星,
            "分类块": 分类块,
            "批量分类选项": 批量分类选项,
            "歌单们": 歌单们,
            "星们": 星们,
            "序们": 序选项,
            "态址": 态址,
            "源址们": 源址们,
            "清址": ("?" + urlencode({"栏": 当前栏})) if 当前栏 else "?",
            "上页址": 上页址,
            "下页址": 下页址,
            "条件": 条件,
            "在筛选": bool(条件) or 选了分类,
            "留": 留,
            # 只读：一级用户能看歌 / 片，但不该看到任何改动按钮（模板据此隐藏）
            "只读": 只读,
            "后台栏目": 说明书["栏目"],
        },
    )


def _媒体编辑(请求, 种, 编号=None):
    说明书 = 媒体种类[种]
    # 一级用户只开放安利（双保险，视图装饰器已拦一道）
    if 种 != "安" and not 请求.user.is_staff:
        messages.error(请求, "这一页只有站长能进。")
        return redirect(reverse("我的账户"))
    对象 = get_object_or_404(说明书["模型"], pk=编号) if 编号 else None
    分栏字段, 当前栏 = _分栏(请求, 说明书)

    if 请求.method == "POST":
        表单 = 说明书["表单"](请求.POST, 请求.FILES, instance=对象)
        if 表单.is_valid():
            对象 = 表单.save()

            # 本地视频的精确时长：传上来时顺手读一次（2026-11-25）。
            # 为什么服务端读：浏览器端要加载元数据、还要把结果回传一次，
            # 多两个来回；而这里文件已经在手上了，读一次最省事。
            # 读不到就保持用户手填的值（B 站片全靠手填），不覆盖成 0。
            if 种 == "片" and 请求.FILES.get("视频文件"):
                读到 = _读视频秒数(对象.视频文件)
                if 读到 and 读到 != 对象.时长秒:
                    对象.时长秒 = 读到
                    对象.save(update_fields=["时长秒"])
                    messages.success(请求, "已从视频里读到时长：%d 秒" % 读到)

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
            if 种 == "片外" and not 已传图:
                手动抓封面 = 请求.POST.get("抓原页封面") == "1"
                if 手动抓封面 or not 对象.封面外链:
                    封面地址, 封面说明 = _抓原页面封面(对象.原页面地址)
                else:
                    封面地址, 封面说明 = None, ""
                if 封面地址:
                    对象.封面外链 = 封面地址
                    对象.save(update_fields=["封面外链"])
                    抓说明 = 封面说明
                elif 手动抓封面:
                    抓说明 = 封面说明
            messages.success(请求, "「%s」已保存" % getattr(对象, 说明书["标题字段"]))
            if 抓说明:
                (messages.success if (对象.封面 or (种 == "片外" and 对象.封面外链)) else messages.warning)(请求, 抓说明)

            # 拉信息拉回来的封面：浏览器不给 JS 直接设置 file 输入框，所以
            # 拉信息时后端已经把图存成本地文件，这里认那个隐藏字段把它写进封面。
            # 判断放在最后，是因为「用户自己传了图」的优先级最高（已传图就不动）。
            拉到的封面 = (请求.POST.get("拉到的封面") or "").strip()
            if 拉到的封面 and not 已传图 and not (对象.封面 and 对象.封面.name):
                对象.封面 = 拉到的封面
                对象.save(update_fields=["封面"])
                messages.success(请求, "封面也一起填上了")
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


@要登录一级
def 歌单管理(请求):
    """管「歌」。

    2026-11-25 起一级用户也能进，但只能看（只读身份在 _媒体列表 里判定，
    模板据此隐藏按钮，POST 也会被挡）。为什么用 要登录一级 而不是 要登录：
      站长在「用户等级」页授权的一级用户拿不到 is_staff，走 要登录 会被弹回
      「我的账户」—— 用户要的是「像安利那样，一级用户也能看」。
    """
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


# 心情 / 片单分组共用一套增删改查，靠这份说明书区分
分组说明书 = {
    "心情": {
        "模型": 心情分组,
        "栏目": "心情分组",
        "叫法": "心情",
        "量词": "首",
        "说明": "emo时间里的歌按心情归类，后台左侧那一列就是它们。删掉一个心情，歌还在，只是变回「没归类」。",
        "列表路由": "后台歌单",
        "前台路由": "",
        "反向名": "歌曲们",
    },
    "片单": {
        "模型": 片单分组,
        "栏目": "片单分组",
        "叫法": "片单",
        "量词": "部",
        "说明": "视频推荐里的片子按片单归类。删掉一个片单，片子还在，只是变回「没归类」。",
        "列表路由": "后台视频",
        "前台路由": "视频",
        "反向名": "片们",
    },
}


@要登录
def 分组管理(请求, 种="心情"):
    说 = 分组说明书[种]
    模型 = 说["模型"]
    回哪 = reverse("后台分组", args=[种])

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        if 动作 == "新增":
            名 = (请求.POST.get("名字") or "").strip()
            说明 = (请求.POST.get("说明") or "").strip()
            if not 名:
                messages.error(请求, "%s得有个名字" % 说["叫法"])
            elif 模型.objects.filter(名字=名).exists():
                messages.warning(请求, "已经有一个叫「%s」的%s了" % (名, 说["叫法"]))
            else:
                尾 = 模型.objects.order_by("-排序").values_list("排序", flat=True).first() or 0
                模型.objects.create(名字=名, 说明=说明, 排序=尾 + 1)
                messages.success(请求, "「%s」建好了，现在去加歌/片时下拉里就能选它" % 名)
        elif 动作 == "改名":
            对象 = 模型.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                新名 = (请求.POST.get("名字") or "").strip()
                if not 新名:
                    messages.error(请求, "名字不能空着")
                elif 模型.objects.filter(名字=新名).exclude(pk=对象.pk).exists():
                    messages.warning(请求, "已经有一个叫「%s」的了" % 新名)
                else:
                    旧名 = 对象.名字
                    对象.名字 = 新名
                    对象.说明 = (请求.POST.get("说明") or "").strip()
                    对象.save(update_fields=["名字", "说明"])
                    # 改名以后，挂在它下面的记录里那份「旧文本」也要跟着改，
                    # 否则前台按文本读到的还是老名字（前台目前读的是文本列）
                    _同步改名(种, 对象)
                    messages.success(请求, "「%s」改成「%s」了" % (旧名, 新名))
        elif 动作 == "删除":
            对象 = 模型.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                数 = getattr(对象, 说["反向名"]).count()
                对象.delete()   # SET_NULL：记录本身不动，只是变回「没归类」
                _清空文本(种, 名)
                messages.success(
                    请求, "「%s」删了，原来在里面的 %d %s还在，只是变回「没归类」"
                    % (名, 数, 说["量词"]),
                )
        elif 动作 == "排序":
            try:
                对象 = 模型.objects.filter(pk=请求.POST.get("编号")).first()
                if 对象:
                    对象.排序 = int(请求.POST.get("排序") or 0)
                    对象.save(update_fields=["排序"])
                    messages.success(请求, "「%s」的排序改成 %d" % (对象.名字, 对象.排序))
            except ValueError:
                messages.error(请求, "排序只能填整数")
        return redirect(回哪)

    组们 = list(模型.objects.all())
    for 组 in 组们:
        组.条数 = getattr(组, 说["反向名"]).count()
    return render(
        请求,
        "后台分组.html",
        {
            "种": 种,
            "说明书": 说,
            "组们": 组们,
            # 拖拽排序用（2026-11-25）：模板把它写进 data-可拖，
            # 拖动脚本拿这个值告诉 /写/排序/ 该动哪张表。
            # 这里用「种」本身；后端 拖拽可排的 白名单里正好是 心情/片单/片外分类 这几个键。
            "拖拽种": 种,
            "后台栏目": 说["栏目"],
            "总量": getattr(说.get("记录模型"), "objects").count() if 说.get("记录模型") else (歌曲.objects.count() if 种 == "心情" else 推荐视频.objects.count()),
        },
    )


def _同步改名(种, 组):
    """分组改了名，把挂着的记录里那份旧文本也改掉。

    为什么要这一步：前台（views / 模板 / 播放器）读的是 歌曲.心情、推荐视频.片单
    这两个**文本列**，不是外键。分组改名后不同步，前台还显示老名字。
    save() 里那条同步只在「通过模型保存」时生效，这里用 update() 批量改，所以要手动做。
    """
    if 种 == "心情":
        歌曲.objects.filter(心情夹=组).update(心情=组.名字)
    elif 种 == "片单":
        推荐视频.objects.filter(片单夹=组).update(片单=组.名字)
    # 片外收藏分类只存外键，无需维护重复的分类文本列。


def _清空文本(种, 旧名):
    """分组删掉后，把还写着这个旧名字的文本列清空（外键已被 SET_NULL 置空）。"""
    if 种 == "心情":
        歌曲.objects.filter(心情=旧名, 心情夹__isnull=True).update(心情="")
    elif 种 == "片单":
        推荐视频.objects.filter(片单=旧名, 片单夹__isnull=True).update(片单="")


@要登录一级
def 视频管理(请求):
    """管「片」。一级用户也能进，但只能看（理由同 歌单管理）。"""
    return _媒体列表(请求, "片")


@要登录
def 编辑视频(请求, 编号=None):
    # 编辑页保持站长专用：一级用户能「看」片单，但不能改片子。
    # 为什么这里仍用 要登录（而不是 要登录一级 + 只读判断）：
    #   编辑页是个大表单，只读版要改造的地方比列表页多得多；
    #   而一级用户在列表页已经能看到全部内容，需要改的时候找站长即可。
    return _媒体编辑(请求, "片", 编号)


@要登录
def 片外收藏管理(请求):
    return _媒体列表(请求, "片外")


@要登录
def 编辑片外收藏(请求, 编号=None):
    return _媒体编辑(请求, "片外", 编号)


@要登录
def 片外分类管理(请求):
    回哪 = reverse("后台片外分类")
    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        if 动作 == "新增":
            名 = (请求.POST.get("名字") or "").strip()
            说明 = (请求.POST.get("说明") or "").strip()
            if not 名:
                messages.error(请求, "分类得有个名字")
            elif 片外分类.objects.filter(名字=名).exists():
                messages.warning(请求, "已经有一个叫「%s」的分类了" % 名)
            else:
                尾 = 片外分类.objects.order_by("-排序").values_list("排序", flat=True).first() or 0
                片外分类.objects.create(名字=名, 说明=说明, 排序=尾 + 1)
                messages.success(请求, "「%s」分类已建立" % 名)
        elif 动作 == "改名":
            对象 = 片外分类.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                新名 = (请求.POST.get("名字") or "").strip()
                if not 新名:
                    messages.error(请求, "名字不能空着")
                elif 片外分类.objects.filter(名字=新名).exclude(pk=对象.pk).exists():
                    messages.warning(请求, "已经有一个叫「%s」的了" % 新名)
                else:
                    对象.名字 = 新名
                    对象.说明 = (请求.POST.get("说明") or "").strip()
                    对象.save(update_fields=["名字", "说明"])
                    messages.success(请求, "分类已改名为「%s」" % 新名)
        elif 动作 == "删除":
            对象 = 片外分类.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                数 = 对象.收藏们.count()
                对象.delete()
                messages.success(请求, "「%s」分类已删除，%d 条收藏仍保留为未分类" % (名, 数))
        elif 动作 == "排序":
            try:
                对象 = 片外分类.objects.filter(pk=请求.POST.get("编号")).first()
                if 对象:
                    对象.排序 = int(请求.POST.get("排序") or 0)
                    对象.save(update_fields=["排序"])
                    messages.success(请求, "「%s」排序已更新" % 对象.名字)
            except ValueError:
                messages.error(请求, "排序只能填整数")
        return redirect(回哪)

    组们 = list(片外分类.objects.all())
    for 组 in 组们:
        组.条数 = 组.收藏数()
    return render(请求, "后台分组.html", {
        "种": "片外",
        "说明书": {
            "栏目": "片外分类", "叫法": "片外分类", "量词": "条",
            "说明": "只用于整理点击后前往原页面观看的片外收藏，不与站内视频片单混用。",
            "列表路由": "后台片外收藏", "前台路由": "视频", "反向名": "收藏们", "记录模型": 片外收藏,
        },
        "组们": 组们,
        "后台栏目": "片外分类",
        "总量": 片外收藏.objects.count(),
    })


@要登录一级
def 安利管理(请求):
    return _媒体列表(请求, "安")


@要登录一级
def 编辑安利(请求, 编号=None):
    return _媒体编辑(请求, "安", 编号)


# ================================================================ 安利分类
@要登录一级
def 安利分类管理(请求):
    """管收藏网站的分类抽屉（工具 / 学习 / 素材……）。

    和 分组管理（心情 / 片单）是同一套增删改查，但单独一个视图：
      · 准入不同：一级用户也能管（那两个只有站长）
      · 改名 / 删除要同步 友链.分组 那份文本（前台按它装抽屉）
    """
    回哪 = reverse("安利分类管理")

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        if 动作 == "新增":
            名 = (请求.POST.get("名字") or "").strip()
            说明 = (请求.POST.get("说明") or "").strip()
            if not 名:
                messages.error(请求, "分类得有个名字")
            elif 安利分类.objects.filter(名字=名).exists():
                messages.warning(请求, "已经有一个叫「%s」的分类了" % 名)
            else:
                尾 = 安利分类.objects.order_by("-排序").values_list("排序", flat=True).first() or 0
                安利分类.objects.create(名字=名, 说明=说明, 排序=尾 + 1)
                messages.success(请求, "「%s」建好了，现在去加收藏时下拉里就能选它" % 名)
        elif 动作 == "改名":
            对象 = 安利分类.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                新名 = (请求.POST.get("名字") or "").strip()
                if not 新名:
                    messages.error(请求, "名字不能空着")
                elif 安利分类.objects.filter(名字=新名).exclude(pk=对象.pk).exists():
                    messages.warning(请求, "已经有一个叫「%s」的了" % 新名)
                else:
                    旧名 = 对象.名字
                    对象.名字 = 新名
                    对象.说明 = (请求.POST.get("说明") or "").strip()
                    对象.save(update_fields=["名字", "说明"])
                    # 前台读的是 友链.分组 文本列，改名要跟着同步（update 绕过 save）
                    友链.objects.filter(分类夹=对象).update(分组=新名)
                    messages.success(请求, "「%s」改成「%s」了" % (旧名, 新名))
        elif 动作 == "删除":
            对象 = 安利分类.objects.filter(pk=请求.POST.get("编号")).first()
            if 对象:
                名 = 对象.名字
                数 = 对象.站们.count()
                对象.delete()   # SET_NULL：收藏本身不动，只是变回「没归类」
                友链.objects.filter(分组=名, 分类夹__isnull=True).update(分组="")
                messages.success(请求, "「%s」删了，原来在里面的 %d 处收藏还在，只是变回「没归类」" % (名, 数))
        elif 动作 == "排序":
            try:
                对象 = 安利分类.objects.filter(pk=请求.POST.get("编号")).first()
                if 对象:
                    对象.排序 = int(请求.POST.get("排序") or 0)
                    对象.save(update_fields=["排序"])
                    messages.success(请求, "「%s」的排序改成 %d" % (对象.名字, 对象.排序))
            except ValueError:
                messages.error(请求, "排序只能填整数")
        return redirect(回哪)

    组们 = list(安利分类.objects.all())
    for 组 in 组们:
        组.条数 = 组.站们.count()
    return render(
        请求,
        "后台安利分类.html",
        {
            "组们": 组们,
            "总量": 友链.objects.filter(种类="收藏").count(),
            "隐藏数": 友链.objects.filter(种类="收藏", 隐藏=True).count(),
            # 单独的栏目名：不能复用「安利」，否则侧栏的「安利管理」也会亮
            "后台栏目": "安利分类",
        },
    )


# ================================================================ 用户等级（只有站长）
@要登录
def 用户等级管理(请求):
    """站长给注册用户授权「一级」的地方。

    一级用户能：看安利页里隐藏的收藏、进安利管理那几页后台。
    二级（默认）就是普通注册用户，不用建记录 —— 这张表里只有被
    站长动过的账号，列表干净。

    安全线：
      · 不能对站长账号（is_staff）操作 —— 站长本来就全都能看，
        给他建一条「二级」记录反而制造混乱
      · 不能对自己操作 —— 防止站长手滑把自己降级锁在门外
    """
    回哪 = reverse("用户等级管理")

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作")
        账号 = User.objects.filter(pk=请求.POST.get("编号")).first()
        if not 账号:
            messages.error(请求, "没有这个账号")
        elif 账号.is_staff or 账号.pk == 请求.user.pk:
            messages.error(请求, "站长账号不用授权，本来就全都能看")
        elif 动作 == "升一级":
            记录, 新建 = 用户等级.objects.get_or_create(
                用户=账号, defaults={"等级": 1, "授权人": 请求.user},
            )
            if not 新建:
                记录.等级 = 1
                记录.授权人 = 请求.user
                记录.授权时间 = timezone.now()
            记录.备注 = (请求.POST.get("备注") or "").strip()
            记录.save()
            messages.success(请求, "「%s」已授权为一级用户：能看隐藏收藏、能进安利管理" % 账号.username)
        elif 动作 == "降二级":
            用户等级.objects.filter(用户=账号).delete()
            messages.success(请求, "「%s」已收回授权，回到普通二级用户" % 账号.username)
        elif 动作 == "备注":
            记录 = 用户等级.objects.filter(用户=账号).first()
            if 记录:
                记录.备注 = (请求.POST.get("备注") or "").strip()
                记录.save(update_fields=["备注"])
                messages.success(请求, "「%s」的备注改好了" % 账号.username)
        return redirect(回哪)

    关键词 = (请求.GET.get("找") or "").strip()
    一级们 = list(
        用户等级.objects.filter(等级=1).select_related("用户", "授权人")
    )
    一级号们 = {记录.用户_id for 记录 in 一级们}
    候选们 = User.objects.filter(is_staff=False).exclude(pk__in=一级号们).order_by("-date_joined")
    if 关键词:
        候选们 = 候选们.filter(username__icontains=关键词)
        一级们 = [r for r in 一级们 if 关键词.lower() in r.用户.username.lower()]
    return render(
        请求,
        "后台用户等级.html",
        {
            "一级们": 一级们,
            "候选们": 候选们[:50],
            "候选总数": 候选们.count(),
            "关键词": 关键词,
            "用户总数": User.objects.filter(is_staff=False).count(),
            "后台栏目": "用户等级",
        },
    )


@要登录
@require_POST
def 拉信息(请求):
    """后台编辑页那个「拉信息」按钮的后端。

    为什么做成接口而不是在保存时默默补：
        用户想先看一眼拉到的东西对不对（歌名歌手有没有认错、封面是不是这张），
        确认了再保存。所以是「点一下 → 填进表单 → 人看着改 → 再存」。

    返回的字段名和后端表单字段名一致，前端直接按名字回填就行。
    """
    from .拉信息 import 拉B站, 拉网易云, 拉取失败

    种 = (请求.POST.get("种") or "").strip()
    值 = (请求.POST.get("值") or "").strip()
    try:
        if 种 == "歌":
            数据 = 拉网易云(值)
        elif 种 == "片":
            数据 = 拉B站(值)
        else:
            return JsonResponse({"成功": False, "错误": {"信息": "不知道要拉什么"}})
    except 拉取失败 as 错:
        return JsonResponse({"成功": False, "错误": {"信息": str(错)}})
    except Exception as 错:  # 兜底：别让后台弹一个 500 白页
        return JsonResponse({"成功": False, "错误": {"信息": "拉取出错：%s" % 错}})
    return JsonResponse({"成功": True, "数据": 数据})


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


# ================================================================ 空间应用（商店货架）
# 仅站长（要登录）：上架的东西要在本站域名下跑，权限不给一级用户。
# 静态包上传 / 服务部署启停都在这里；写作 API 复用 空间应用包.py 的同一套函数。


@要登录
def 空间应用管理(请求):
    """商店货架：列表 + 上架/下架 + 排序 + 删除。"""
    from .models import 空间应用, 空间安装

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作") or ""
        对象 = 空间应用.objects.filter(pk=请求.POST.get("编号")).first()

        if 动作 == "上下架" and 对象:
            对象.上架 = not 对象.上架
            对象.save(update_fields=["上架"])
            if 对象.上架:
                messages.success(请求, "「%s」已上架，商店里能看到了（装过的人袋里那张纸也会回来）" % 对象.名)
            else:
                messages.success(请求, "「%s」已下架：商店不显示、不能再装、已装用户的纸也收走（安装记录保留）" % 对象.名)
        elif 动作 == "排序" and 对象:
            try:
                对象.排序 = int(请求.POST.get("排序") or 0)
                对象.save(update_fields=["排序"])
            except ValueError:
                messages.error(请求, "排序要填数字")
        elif 动作 == "改名" and 对象:
            # 行内改名（2026-11-29 加）：名字和一句话说明直接在列表里改，
            # 不用每次都点进编辑页 —— 用户要「安利分类那种」的列表。
            名 = (请求.POST.get("名") or "").strip()
            if not 名:
                messages.error(请求, "名字不能空着。")
            else:
                对象.名 = 名[:40]
                对象.说明 = (请求.POST.get("说明") or "").strip()[:200]
                对象.save(update_fields=["名", "说明"])
                messages.success(请求, "「%s」改好了" % 对象.名)
        elif 动作 == "删除" and 对象:
            if 对象.是内置():
                # 内置应用（聊天 / 留言板 / 照片墙）：撑着它的是代码里的路由和模板，
                # 删了这行记录，前台就对不上键、装过的人那几张纸全断。
                # 下架已经能做到「商店不显示、全员收走」，对外人看效果一样。
                messages.error(
                    请求,
                    "「%s」是内置应用（站内页面），只能下架不能删。"
                    "下架就够了：商店不显示、装过的人袋里那张纸也收走。" % 对象.名,
                )
            elif 对象.键 == "商店":
                messages.error(请求, "「商店」那张说明纸不能删，删了空袋子就是纯空白。")
            else:
                名 = 对象.名
                # 服务类：先把进程、隧道、目录拆干净再删记录
                if 对象.类型 == "服务" and 对象.服务名:
                    from .空间应用包 import 拆服务

                    成, 输出 = 拆服务(对象)
                    if not 成:
                        messages.warning(请求, "拆站点脚本有报错（记录照删，云端可能留了规则）：%s" % 输出[-300:])
                # 静态包：删掉解压目录
                if 对象.来源 == "包" and os.path.isdir(对象.包目录()):
                    import shutil

                    shutil.rmtree(对象.包目录(), ignore_errors=True)
                空间安装.objects.filter(应用键=对象.键).delete()
                对象.delete()
                messages.success(请求, "「%s」删掉了（连同所有人的安装记录）" % 名)
        return redirect("空间应用管理")

    应用们 = list(空间应用.objects.all())
    # 每个应用多少人装着（列表里给个数，删之前心里有底）
    装数 = {}
    for 行 in 空间安装.objects.values("应用键").annotate(数=Count("id")):
        装数[行["应用键"]] = 行["数"]
    for 应用 in 应用们:
        应用.装数 = 装数.get(应用.键, 0)
    return render(请求, "后台空间应用.html", {
        "应用们": 应用们,
        "后台栏目": "空间应用",
    })


def _空间应用表单校验(请求, 对象):
    """编辑页保存：把表单字段读进对象（不 save）。返回错误说明或空串。"""
    名 = (请求.POST.get("名") or "").strip()
    if not 名:
        return "名字不能空着。"
    对象.名 = 名[:40]
    对象.符号 = (请求.POST.get("符号") or "纸").strip()[:4] or "纸"
    色 = (请求.POST.get("色") or "").strip()
    对象.色 = 色 if re.fullmatch(r"#[0-9a-fA-F]{3,8}", 色) else "#4a7fb5"
    对象.说明 = (请求.POST.get("说明") or "").strip()[:200]
    # 作者 / 作者链接：商店卡片上署名 + 点回原作者那儿。
    # 链接只收 http/https：这栏是手填的，javascript: / data: 直接渲染成 href
    # 就是一个站内的 XSS 洞（会让访客账号干任意事）。宁可存空、报个错。
    对象.作者 = (请求.POST.get("作者") or "").strip()[:60]
    链接 = (请求.POST.get("作者链接") or "").strip()[:300]
    if 链接 and not re.match(r"^https?://", 链接, re.IGNORECASE):
        return "作者链接要写完整的 http:// 或 https:// 地址（留空也行）。"
    对象.作者链接 = 链接
    对象.大 = bool(请求.POST.get("大"))
    try:
        对象.排序 = int(请求.POST.get("排序") or 0)
    except ValueError:
        对象.排序 = 0

    类型 = 请求.POST.get("类型") or "静态"
    if 类型 not in ("静态", "服务", "未做"):
        return "不认识的类型。"
    对象.类型 = 类型

    if 类型 == "静态":
        来源 = 请求.POST.get("来源") or "登记"
        if 来源 not in ("登记", "包"):
            return "不认识的文件来源。"
        # 传过包的应用不许切回「登记」以外再切回来时丢包：包目录还在就还能用
        对象.来源 = 来源
        if 来源 == "登记":
            路径 = (请求.POST.get("静态路径") or "").strip().replace("\\", "/").lstrip("/")
            if 路径:
                if ".." in 路径.split("/"):
                    return "路径里不许有 .."
                if not os.path.isfile(os.path.join(str(settings.STATICFILES_DIRS[0]), 路径.replace("/", os.sep))):
                    return "静态目录下没有这个文件：%s（先把文件放进 静态/ 再登记）" % 路径
            对象.静态路径 = 路径
        else:
            入口 = (请求.POST.get("入口文件") or "").strip().replace("\\", "/").lstrip("/")
            if 入口 and not os.path.isfile(os.path.join(对象.包目录(), 入口.replace("/", os.sep))):
                return "包里没有这个入口文件：%s（先传包，或从包里现有的 html 选）" % 入口
            对象.入口文件 = 入口
    elif 类型 == "服务":
        from .空间应用包 import 服务名合法

        服务名 = (请求.POST.get("服务名") or "").strip()
        if 服务名 and not 服务名合法(服务名):
            return "站点名要用字母开头，只含字母数字下划线短横线（2~30 位）。"
        if 服务名 and 服务名 != 对象.服务名 and 对象.本机端口:
            return "已经部署过的应用不能改站点名（隧道和云端规则都挂着旧名）。要换名先「拆掉站点」。"
        对象.服务名 = 服务名
        方式 = 请求.POST.get("启动方式") or "入口"
        if 方式 not in ("入口", "命令"):
            return "不认识的启动方式。"
        对象.启动方式 = 方式
        对象.入口 = (请求.POST.get("入口") or "").strip()[:120]
        对象.命令 = (请求.POST.get("命令") or "").strip()[:300]
        对象.对象名 = (请求.POST.get("对象名") or "").strip()[:40]
        对象.解释器 = (请求.POST.get("解释器") or "").strip()[:200]
    return ""


@要登录
def 编辑空间应用(请求, 编号=None):
    """新建 / 编辑一个空间应用。键创建后不可改（安装记录靠它对上）。"""
    from .models import 空间应用

    对象 = get_object_or_404(空间应用, pk=编号) if 编号 else None
    新建 = 对象 is None

    if 请求.method == "POST":
        if 新建:
            键 = (请求.POST.get("键") or "").strip()
            if not re.fullmatch(r"[\w\u4e00-\u9fa5-]{1,40}", 键):
                messages.error(请求, "应用键只能用汉字、字母、数字、下划线、短横线（40 字以内）。")
                return render(请求, "后台空间应用编辑.html", {
                    "对象": None, "表单": 请求.POST, "后台栏目": "空间应用"})
            if 空间应用.objects.filter(键=键).exists():
                messages.error(请求, "已经有键为「%s」的应用了。" % 键)
                return render(请求, "后台空间应用编辑.html", {
                    "对象": None, "表单": 请求.POST, "后台栏目": "空间应用"})
            对象 = 空间应用(键=键, 上架=bool(请求.POST.get("上架")))
        else:
            对象.上架 = bool(请求.POST.get("上架"))

        错 = _空间应用表单校验(请求, 对象)
        if 错:
            messages.error(请求, 错)
            return render(请求, "后台空间应用编辑.html", {
                "对象": 对象 if not 新建 else None, "表单": 请求.POST,
                "后台栏目": "空间应用"})
        对象.save()
        messages.success(请求, "「%s」保存好了%s" % (对象.名, "，已上架" if 对象.上架 else "（还没上架）"))
        return redirect("编辑空间应用", 编号=对象.pk)

    # GET：包里的 html 清单（给入口下拉用）
    包内页们 = []
    if 对象 and 对象.来源 == "包" and os.path.isdir(对象.包目录()):
        for 根, 目录们, 文件们 in os.walk(对象.包目录()):
            for 件 in 文件们:
                if 件.lower().endswith((".html", ".htm")):
                    相对 = os.path.relpath(os.path.join(根, 件), 对象.包目录())
                    包内页们.append(相对.replace("\\", "/"))
        包内页们.sort()
    return render(请求, "后台空间应用编辑.html", {
        "对象": 对象, "表单": None, "包内页们": 包内页们,
        "后台栏目": "空间应用",
    })


@要登录
@require_POST
def 空间应用传包(请求, 编号):
    """收 zip / 单 HTML。静态 → 上传/空间应用/<键>/；服务 → 空间应用目录/<键>/。"""
    from .models import 空间应用
    from .空间应用包 import (包上限, 解开包, 收单页, 挑入口, 静态后缀, 服务后缀)

    对象 = get_object_or_404(空间应用, pk=编号)
    文件 = 请求.FILES.get("文件")
    if not 文件:
        messages.error(请求, "没有收到文件。")
        return redirect("编辑空间应用", 编号=对象.pk)
    if 文件.size > 包上限:
        messages.error(请求, "包太大（上限 %d MB）。" % (包上限 // 1024 // 1024))
        return redirect("编辑空间应用", 编号=对象.pk)

    if 对象.类型 == "服务":
        目标 = 对象.服务目录()
        候选, 错 = 解开包(文件, 目标, 服务后缀)
        if 错:
            messages.error(请求, 错)
        else:
            对象.包版本 += 1
            对象.save(update_fields=["包版本"])
            messages.success(请求, "服务包已解压到 %s（%d 个页面文件）。改过代码记得「重启服务」。" % (目标, len(候选)))
        return redirect("编辑空间应用", 编号=对象.pk)

    # 静态：zip 或单 HTML
    目标 = 对象.包目录()
    if (文件.name or "").lower().endswith((".html", ".htm")):
        候选, 错 = 收单页(文件, 目标)
        # 单页落盘固定叫 入口.html：别再拿旧包的入口（index.html）去挑，
        # 新包里根本没有那个文件，会挑空（实测踩过）
        旧入口 = ""
    else:
        候选, 错 = 解开包(文件, 目标, 静态后缀)
        旧入口 = 请求.POST.get("入口文件") or 对象.入口文件
    if 错:
        messages.error(请求, 错)
        return redirect("编辑空间应用", 编号=对象.pk)

    入口 = 挑入口(候选, 旧入口)
    if not 入口:
        messages.error(请求, "包里没有一个 html 文件，装进袋子会是白纸。包解开了，但入口没设。")
    对象.来源 = "包"
    对象.入口文件 = 入口
    对象.包版本 += 1
    对象.save(update_fields=["来源", "入口文件", "包版本"])
    if 入口:
        messages.success(请求, "包收好了，入口：%s（版本 v%d，浏览器会自动拿新的）" % (入口, 对象.包版本))
    return redirect("编辑空间应用", 编号=对象.pk)


@要登录
@require_POST
def 空间应用服务(请求, 编号):
    """服务类应用的 部署 / 启动 / 停止 / 重启 / 拆掉。都是站长按钮，串行执行。"""
    from .models import 空间应用
    from .空间应用包 import 部署服务, 起服务, 停服务, 拆服务

    对象 = get_object_or_404(空间应用, pk=编号)
    if 对象.类型 != "服务":
        messages.error(请求, "只有服务类应用才有这些按钮。")
        return redirect("编辑空间应用", 编号=对象.pk)

    动作 = 请求.POST.get("动作") or ""
    if 动作 == "部署":
        成, 说明, 本机, 云端 = 部署服务(对象)
        if 本机:
            对象.本机端口 = 本机
        if 云端:
            对象.云端端口 = 云端
        对象.要运行 = 成
        对象.save(update_fields=["本机端口", "云端端口", "要运行"])
        if 成:
            messages.success(请求, "部署成功：本机 %d → 云端 %d，公网入口 %s/%s/" % (本机, 云端, (getattr(settings, "站点公网入口", "") or "（未配置）"), 对象.服务名))
        else:
            messages.error(请求, 说明)
    elif 动作 == "启动":
        成, 说明 = 起服务(对象)
        对象.要运行 = 成
        对象.save(update_fields=["要运行"])
        (messages.success if 成 else messages.error)(请求, 说明)
    elif 动作 == "停止":
        成, 说明 = 停服务(对象)
        对象.要运行 = False
        对象.save(update_fields=["要运行"])
        messages.success(请求, 说明 + "（守护不会再自动拉起，直到你点「启动」）")
    elif 动作 == "重启":
        停服务(对象)
        成, 说明 = 起服务(对象)
        对象.要运行 = 成
        对象.save(update_fields=["要运行"])
        (messages.success if 成 else messages.error)(请求, "重启：" + 说明)
    elif 动作 == "拆掉":
        成, 说明 = 拆服务(对象)
        对象.要运行 = False
        对象.本机端口 = 0
        对象.云端端口 = 0
        对象.save(update_fields=["要运行", "本机端口", "云端端口"])
        (messages.success if 成 else messages.warning)(请求, "拆站点：%s" % 说明)
    return redirect("编辑空间应用", 编号=对象.pk)


@要登录
def 空间应用服务状态(请求, 编号):
    """编辑页轮询用：进程/隧道在不在跑 + 日志尾巴。JSON。"""
    from .models import 空间应用
    from .空间应用包 import 服务状态, 读服务日志

    对象 = get_object_or_404(空间应用, pk=编号)
    if 对象.类型 != "服务" or not 对象.服务名:
        return JsonResponse({"ok": True, "状态": {"进程": False, "隧道": False}, "日志": {}})
    return JsonResponse({"ok": True, "状态": 服务状态(对象),
                         "日志": 读服务日志(对象, 行数=30)})


# ================================================================ 写作接口
# 给 AI / 外部程序用的限时令牌：在这儿领、在这儿看还剩多久、在这儿作废。
#
# 为什么令牌要在这儿领，而不是继续写在 配置.py 里：
#   配置里那个是永不过期的，泄漏了就一直能写。限时令牌把风险压到 1~5 小时，
#   而且明文只显示这一次 —— 关了页面就只剩哈希，谁也翻不出来。
@要登录
def 写作接口管理(请求):
    from .models import 写作令牌

    # 明文只在领取的那一次放进 messages，不落库、不进 URL、刷新就没了。
    # 所以这里用 session 临时存一下，让模板能显示一个「可复制」的框。
    if 请求.method == "POST":
        动作 = (请求.POST.get("动作") or "").strip()

        if 动作 == "领取":
            时长 = 请求.POST.get("时长") or "1"
            时长小时 = 5 if 时长 == "5" else 1

            # 顺手把已经没法用的旧记录标成作废，列表里不堆一堆灰色行。
            # 注意：只标「已过期」的，没到期的不动 —— 除非站长勾了「顶掉旧的」。
            写作令牌.清理过期()

            if 请求.POST.get("顶掉旧的"):
                # 站长明确要求「新的生效，旧的立刻失效」：把还在有效期内的全作废。
                写作令牌.objects.filter(
                    作废时间__isnull=True, 到期时间__gt=timezone.now()
                ).update(作废时间=timezone.now())

            记录, 明文 = 写作令牌.造一个(
                领取人=请求.user, 时长小时=时长小时,
                备注=(请求.POST.get("备注") or "").strip()[:200],
            )
            请求.session["新令牌"] = {
                "明文": 明文,
                "时长小时": 时长小时,
                "到期": 记录.到期时间.strftime("%Y-%m-%d %H:%M:%S"),
            }
            messages.success(
                请求,
                "领好了，%d 小时内有效（到 %s 作废）。下面那个框里就是令牌，"
                "复制给对方，关掉本页后就再也看不到了。"
                % (时长小时, 记录.到期时间.strftime("%m-%d %H:%M")),
            )
            return redirect("写作接口管理")

        if 动作 == "作废":
            编号 = 请求.POST.get("编号")
            对象 = 写作令牌.objects.filter(pk=编号).first()
            if 对象 and not 对象.作废时间:
                对象.作废时间 = timezone.now()
                对象.save(update_fields=["作废时间"])
                messages.success(请求, "已作废，这个令牌立刻就不好使了。")
            else:
                messages.warning(请求, "没找到那个令牌，或者它早就作废了。")
            return redirect("写作接口管理")

        if 动作 == "全部作废":
            数 = 写作令牌.objects.filter(作废时间__isnull=True).update(作废时间=timezone.now())
            messages.success(请求, "已作废 %d 张令牌。" % 数)
            return redirect("写作接口管理")

        if 动作 == "收起":
            # 明文看过了就手动收掉：不留在 session 里过夜
            请求.session.pop("新令牌", None)
            return redirect("写作接口管理")

    # 刚领的那张（如果有）—— 模板上只显示这一次
    新令牌 = 请求.session.get("新令牌")

    # 列表：有效期内的排前面，然后是按时间倒序的历史
    现在 = timezone.now()
    有效 = list(写作令牌.objects.filter(
        作废时间__isnull=True, 到期时间__gt=现在).order_by("到期时间"))
    历史 = list(写作令牌.objects.exclude(
        pk__in=[对象.pk for 对象 in 有效]).order_by("-领取时间")[:20])

    前缀 = settings.FORCE_SCRIPT_NAME or ""
    站点根 = "%s://%s%s" % (请求.scheme, 请求.get_host(), 前缀)

    return render(
        请求,
        "后台写作接口.html",
        {
            "新令牌": 新令牌,
            "有效的": 有效,
            "历史的": 历史,
            "接口根": 站点根 + "/api/",
            "文档地址": 站点根 + "/api/文档/",
            "文档纯文本": 站点根 + "/api/文档/?format=md",
            "清单地址": 站点根 + "/api/",
            "后台栏目": "写作接口",
        },
    )


# ---------------------------------------------------------------- 拖拽排序
# 分类 / 片单 / 歌单 这些「一排可排序的分组」，后台原来只能在每行里填数字改排序。
# 用户的要求（2026-11-25）：「能不能是拖动移动位置」——
#   要把「爱情公寓」拖到「闭眼聆听」前面、把「生活」拖到「学习」前面，
#   填数字得先知道对方是几、还得连带改一串，谁都不愿意用。
#
# 做法：拖完把整排的新顺序一次性交给下面这个接口，
#       后台按「第几个 × 10」重写 排序（10、20、30……留出空隙方便以后插队）。
#       为什么整排提交而不是只提交被拖的那一个：
#         · 只改一个的话，和别人的数字撞上了还得再协商，容易乱
#         · 整排重写的结果是确定的：拖到第 3 位就是第 3 位，不会差一格
# 哪些表允许排：白名单写死，别让 POST 里的 种类 直接拼进模型名。
拖拽可排的 = {
    "歌单": 歌单,
    "片单": 片单分组,
    "心情": 心情分组,
    "分类": 分类,
    "安利分类": 安利分类,
    "片外分类": 片外分类,
    # 2026-11-29：空间商店的货架也能拖（用户要把货架也做成安利分类那种可拖的）
    "空间应用": __import__("文章.models", fromlist=["空间应用"]).空间应用,
}


@要登录
def 批量排序(请求):
    """接收拖拽后的新顺序，重写整排的 排序。

    只认 JSON，返回 JSON —— 拖拽是前端行为，不需要整页跳转。
    参数：
        {"种类": "歌单", "编号们": [3, 1, 2]}
    """
    from django.http import JsonResponse

    if 请求.method != "POST":
        return JsonResponse({"ok": False, "错": "只接受 POST"}, status=405)

    # 只有站长能改顺序。一级用户能进部分后台页，但排版不该他们动 ——
    # 这不是权限漏洞的问题，是「谁的站谁排版」。
    if not (请求.user.is_staff or 请求.user.is_superuser):
        return JsonResponse({"ok": False, "错": "只有站长能调整顺序"}, status=403)

    try:
        数据 = json.loads(请求.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "错": "参数格式不对"}, status=400)

    种 = (数据.get("种类") or "").strip()
    模型 = 拖拽可排的.get(种)
    if 模型 is None:
        return JsonResponse({"ok": False, "错": "不认识这种分组：%s" % 种}, status=400)

    编号们 = 数据.get("编号们") or []
    if not isinstance(编号们, list) or not 编号们:
        return JsonResponse({"ok": False, "错": "没有收到顺序"}, status=400)

    # 把编号转成整数并去掉重复的（重复说明前端出错，按第一次出现算）
    序表 = []
    见过 = set()
    for 原 in 编号们:
        try:
            号 = int(原)
        except (TypeError, ValueError):
            continue
        if 号 in 见过:
            continue
        见过.add(号)
        序表.append(号)

    # 只更新确实存在的记录。用 10 的步长：以后想在两个之间插一个，
    # 填 15 就行，不用把后面的全部重排。
    改数 = 0
    for 位, 号 in enumerate(序表, start=1):
        新序 = 位 * 10
        if 模型.objects.filter(pk=号).exclude(排序=新序).update(排序=新序):
            改数 += 1

    return JsonResponse({"ok": True, "改了": 改数, "共": len(序表)})


# ================================================================ 留言板审核
@要登录
def 留言审核(请求):
    """留言板的审核台（只有站长能进）。

    为什么审核要单独一页、而不是在留言墙上直接点：
        墙上那张是「公开视图」，站长审的时候要看到全文、看到作者、
        看到时间，还要能写退回理由。挤在墙上那张小纸条里做不了这些。

    三档动作：
        通过 —— 挂到墙上
        退回 —— 不显示，但**不删除**。理由可填（作者下次能知道为啥）
        删除 —— 真的删掉（只有明显是垃圾广告才用）

    另外还有「隐藏」：不改状态、只是从墙上拿下来。
        为什么和「退回」分开：退回是「这张不合格」，
        隐藏是「这张暂时不想让它露着」——语义不一样，用的人心里清楚。
    """
    from .models import 纸条

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作") or ""
        对象 = 纸条.objects.filter(pk=请求.POST.get("编号")).first()

        if 对象 is None:
            messages.error(请求, "找不到这张纸条。")
            return redirect("后台留言审核")

        if 动作 == "通过":
            对象.状态 = "通过"
            对象.审核时间 = timezone.now()
            对象.审核人 = 请求.user
            对象.退回理由 = ""
            对象.save(update_fields=["状态", "审核时间", "审核人", "退回理由"])
            messages.success(请求, "「%s」的纸条通过了，已经挂到墙上。" % 对象.显示署名())
        elif 动作 == "退回":
            对象.状态 = "退回"
            对象.审核时间 = timezone.now()
            对象.审核人 = 请求.user
            对象.退回理由 = (请求.POST.get("理由") or "").strip()[:100]
            对象.save(update_fields=["状态", "审核时间", "审核人", "退回理由"])
            messages.success(
                请求,
                "「%s」的纸条退回了（没有删，他还能看到自己那张）。" % 对象.显示署名(),
            )
        elif 动作 == "隐藏":
            对象.已隐藏 = not 对象.已隐藏
            对象.save(update_fields=["已隐藏"])
            messages.success(
                请求,
                "「%s」的纸条已%s。" % (对象.显示署名(), "藏起来" if 对象.已隐藏 else "放回墙上"),
            )
        elif 动作 == "删除":
            名 = 对象.显示署名()
            对象.delete()
            messages.success(请求, "「%s」的纸条删掉了。" % 名)
        elif 动作 == "全部通过":
            # 一次把待审的全过了：积压几十条时一条条点太累
            数 = 纸条.objects.filter(状态="待审", 已隐藏=False).update(
                状态="通过", 审核时间=timezone.now(), 审核人=请求.user, 退回理由="")
            messages.success(请求, "把 %d 张待审的纸条全过了。" % 数)
        return redirect("后台留言审核")

    # 列表：待审的排最前面（那是要干的活），然后是刚通过的
    待审们 = list(纸条.objects.filter(状态="待审", 已隐藏=False).select_related("作者"))
    已过们 = list(纸条.objects.filter(状态="通过").select_related("作者")[:40])
    退回们 = list(纸条.objects.filter(状态="退回").select_related("作者")[:20])

    return render(请求, "后台留言审核.html", {
        "待审们": 待审们,
        "已过们": 已过们,
        "退回们": 退回们,
        "待审数": len(待审们),
        "后台栏目": "留言审核",
    })


# ================================================================ 友链申请审核
@要登录
def 友链审核(请求):
    """安利页「交换友链」那张卡底下递上来的申请表，站长在这里审。

    三档动作沿用 留言审核 那一套（通过 / 退回 / 删除 + 全部通过），
    不另发明一套理由：站长刚学会留言怎么审，换个页面又是一套会烦。

    但通过这件事比留言多一步 —— 光把状态改成「通过」不够，
    还得真的在安利页上出现一张名片。这两件事绑在一起做（都在
        文章.views.从申请直接建友链 里），免得出现「后台显示通过了、
    前台却没有」那种对不上的情况。
    """
    from .models import 友链
    from .views import 从申请直接建友链

    回哪 = reverse("后台友链审核")

    if 请求.method == "POST":
        动作 = 请求.POST.get("动作") or ""

        if 动作 == "全部通过":
            # 积压一堆时一条条点太累。注意是逐个走 从申请直接建友链，
            # 不能用 queryset.update —— 那样只会改状态，友链一条都不会建。
            数 = 0
            for 条 in 友链申请.objects.filter(状态="待审"):
                从申请直接建友链(条, 请求.user)
                数 += 1
            messages.success(请求, "把 %d 张待审的名片全过了，都挂到安利页上了。" % 数)
            return redirect(回哪)

        对象 = 友链申请.objects.filter(pk=请求.POST.get("编号")).first()
        if 对象 is None:
            messages.error(请求, "找不到这条申请。")
            return redirect(回哪)

        if 动作 == "通过":
            从申请直接建友链(对象, 请求.user)
            messages.success(请求, "「%s」通过了，安利页上已经加上。" % 对象.站点名)
        elif 动作 == "退回":
            对象.状态 = "退回"
            对象.审核时间 = timezone.now()
            对象.审核人 = 请求.user
            对象.退回理由 = (请求.POST.get("理由") or "").strip()[:100]
            对象.save(update_fields=["状态", "审核时间", "审核人", "退回理由"])
            messages.success(请求, "「%s」退回了（没删，还能改回来）。" % 对象.站点名)
        elif 动作 == "撤销":
            # 从「已通过」收回来：那条真友链先下架，不删。
            # 为什么下架不删：删掉以后对方那张卡片就没了，也没法一键恢复；
            # 下架等于藏起来，改天想放回去，重新点「通过」就行。
            if 对象.已建友链_id:
                友链.objects.filter(pk=对象.已建友链_id).update(已上架=False)
            对象.状态 = "退回"
            对象.审核时间 = timezone.now()
            对象.审核人 = 请求.user
            对象.退回理由 = (请求.POST.get("理由") or "").strip()[:100] or "撤销通过"
            对象.save(update_fields=["状态", "审核时间", "审核人", "退回理由"])
            messages.success(请求, "「%s」撤下来了，安利页上那张名片已下架。" % 对象.站点名)
        elif 动作 == "删除":
            名 = 对象.站点名
            # 已经建过友链的，删申请前先把那条也清掉，不然安利页上会留下
            # 一条没人管的卡片（申请没了，就再也找不到它从哪来）
            if 对象.已建友链_id:
                友链.objects.filter(pk=对象.已建友链_id).delete()
            对象.delete()
            messages.success(请求, "「%s」的申请删掉了。" % 名)
        return redirect(回哪)

    待审们 = list(友链申请.objects.filter(状态="待审"))
    已过们 = list(友链申请.objects.filter(状态="通过")[:40])
    退回们 = list(友链申请.objects.filter(状态="退回")[:20])

    return render(请求, "后台友链审核.html", {
        "待审们": 待审们,
        "已过们": 已过们,
        "退回们": 退回们,
        "待审数": len(待审们),
        "后台栏目": "友链审核",
    })


# ================================================================ 照片墙（只有站长能发）

# 一页跨页放几张照片。前台、编辑器、这里三处都用这一个数。
照片每页数 = 8

# ---------------------------------------------------------------- 排版版式（现成的摆法）
#
# 用户说「也没有默认模板整理」「这里排版没有解决，部分露出来，看上去也杂乱」。
#
# 之前只有一个「自动摆放」，而它用的槽位是从模板里扒出来的 ——
# 扒出来的那套本身就是老版式，本来就挤，照它摆一遍还是挤。
# 所以这里另外定几套**算过坐标**的版式：
#     · 每个槽位之间留够最少 2% 的缝，不会你压我我压你
#     · 全部落在 3.5%~93% 之间，离书页边缘远远的，不会「露出去」
#     · 左右两页分开排，中间那道书脊（48%）绝对不踩
#     · 底部统一留 15% 的空白给便签和手写字，别塞满
#
# 坐标是百分比（相对 1500x900 的跨页），和 手账元素 表里的存法一致。
#
# ★ 第一项「老排版」是用户指定的默认：
#   他说「回滚成之前那套，而且之前那套也弄成模板」。
#   就是最早从 空间照片墙.html 里扒出来、导入到 手账元素 的那 8 个照片位，
#   原样抄成静态坐标（以前是运行时去扒模板，现在固化成一套版式）。
#   放第一项 = 新建的册默认按它摆，和以前前台固定排版长得一样，不会「突然变了」。
排版本式们 = [
    {
        "名": "老排版",
        "说明": "最早从模板扒出来的那套：左页四张挤一点、右页留白多 —— 和生活册现在的样子一致",
        "槽": [
            {"x": 6,  "y": 11, "宽": 20, "高": 31, "旋转": -1.1, "框": "卡其衬"},
            {"x": 27, "y": 9,  "宽": 16, "高": 24, "旋转": 1.5,  "框": "拍立得"},
            {"x": 7,  "y": 48, "宽": 19, "高": 39, "旋转": -1.3, "框": "卡其衬"},
            {"x": 26, "y": 44, "宽": 16, "高": 36, "旋转": 0.9,  "框": "撕边"},
            {"x": 51, "y": 15, "宽": 21, "高": 33, "旋转": -1.1, "框": "拍立得"},
            {"x": 75, "y": 28, "宽": 15, "高": 40, "旋转": -1.6, "框": "卡其衬"},
            {"x": 50, "y": 56, "宽": 21, "高": 37, "旋转": 1.2,  "框": "拍立得"},
            {"x": 72, "y": 71, "宽": 17, "高": 23, "旋转": -2.0, "框": "拍立得"},
        ],
    },
    {
        "名": "错落",
        "说明": "左右各四张、大小错开，照片一直铺到 86% 高，底下只留一点点白",
        "槽": [
            {"x": 3.5,  "y": 5,  "宽": 19, "高": 36, "旋转": -1.2, "框": "卡其衬"},
            {"x": 24,   "y": 8,  "宽": 17, "高": 32, "旋转": 1.4,  "框": "拍立得"},
            {"x": 21.5, "y": 44, "宽": 18, "高": 42, "旋转": -0.8, "框": "撕边"},
            {"x": 3.5,  "y": 44, "宽": 16, "高": 42, "旋转": 1.1,  "框": "拍立得"},
            {"x": 51,   "y": 5,  "宽": 19, "高": 36, "旋转": 1.3,  "框": "拍立得"},
            {"x": 72,   "y": 9,  "宽": 19, "高": 34, "旋转": -1.5, "框": "卡其衬"},
            {"x": 50,   "y": 44, "宽": 19, "高": 44, "旋转": -1.0, "框": "卡其衬"},
            {"x": 71,   "y": 47, "宽": 19, "高": 41, "旋转": 1.2,  "框": "拍立得"},
        ],
    },
    {
        "名": "整齐四格",
        "说明": "两页八格一样大，上下铺满到 93% —— 最干净、最省心的一版",
        "槽": [
            {"x": 3.5,  "y": 5,  "宽": 20, "高": 42, "旋转": -0.6, "框": "拍立得"},
            {"x": 25.5, "y": 5,  "宽": 20, "高": 42, "旋转": 0.7,  "框": "拍立得"},
            {"x": 3.5,  "y": 51, "宽": 20, "高": 42, "旋转": 0.5,  "框": "拍立得"},
            {"x": 25.5, "y": 51, "宽": 20, "高": 42, "旋转": -0.8, "框": "拍立得"},
            {"x": 50.5, "y": 5,  "宽": 20, "高": 42, "旋转": 0.6,  "框": "拍立得"},
            {"x": 72.5, "y": 5,  "宽": 20, "高": 42, "旋转": -0.7, "框": "拍立得"},
            {"x": 50.5, "y": 51, "宽": 20, "高": 42, "旋转": -0.5, "框": "拍立得"},
            {"x": 72.5, "y": 51, "宽": 20, "高": 42, "旋转": 0.8,  "框": "拍立得"},
        ],
    },
    {
        "名": "大图主打",
        "说明": "每页一张大图当主角，配两小一横 —— 照片少、想有重点的时候用",
        "槽": [
            {"x": 3.5, "y": 5,  "宽": 26, "高": 50, "旋转": -1.0, "框": "卡其衬"},
            {"x": 31,  "y": 6,  "宽": 14, "高": 26, "旋转": 1.5,  "框": "拍立得"},
            {"x": 31,  "y": 35, "宽": 14, "高": 26, "旋转": -1.0, "框": "拍立得"},
            {"x": 3.5, "y": 58, "宽": 26, "高": 35, "旋转": 0.8,  "框": "拍立得"},
            {"x": 50,  "y": 5,  "宽": 27, "高": 50, "旋转": 1.0,  "框": "卡其衬"},
            {"x": 79,  "y": 6,  "宽": 14, "高": 26, "旋转": -1.5, "框": "拍立得"},
            {"x": 79,  "y": 35, "宽": 14, "高": 26, "旋转": 1.2,  "框": "拍立得"},
            {"x": 50,  "y": 58, "宽": 27, "高": 35, "旋转": -0.8, "框": "拍立得"},
        ],
    },
    {
        "名": "大图三条",
        "说明": "每页一张大图，右边三条竖着排 —— 竖向铺满到 93%，底下不留空",
        "槽": [
            {"x": 3.5, "y": 5,  "宽": 25, "高": 55, "旋转": -1.0, "框": "卡其衬"},
            {"x": 30,  "y": 5,  "宽": 15, "高": 28, "旋转": 1.4,  "框": "拍立得"},
            {"x": 30,  "y": 35, "宽": 15, "高": 28, "旋转": -1.2, "框": "拍立得"},
            {"x": 30,  "y": 65, "宽": 15, "高": 28, "旋转": 0.9,  "框": "拍立得"},
            {"x": 50,  "y": 5,  "宽": 25, "高": 55, "旋转": 1.0,  "框": "卡其衬"},
            {"x": 77,  "y": 5,  "宽": 15, "高": 28, "旋转": -1.4, "框": "拍立得"},
            {"x": 77,  "y": 35, "宽": 15, "高": 28, "旋转": 1.2,  "框": "拍立得"},
            {"x": 77,  "y": 65, "宽": 15, "高": 28, "旋转": -0.9, "框": "拍立得"},
        ],
    },
    {
        "名": "阶梯",
        "说明": "一列高、一列低，错着往下走，一直铺到页面底 —— 像贴照片越贴越低",
        "槽": [
            {"x": 3.5,  "y": 5,  "宽": 19, "高": 40, "旋转": -1.5, "框": "卡其衬"},
            {"x": 25,   "y": 12, "宽": 19, "高": 40, "旋转": 1.2,  "框": "拍立得"},
            {"x": 3.5,  "y": 48, "宽": 19, "高": 40, "旋转": 0.8,  "框": "拍立得"},
            {"x": 25,   "y": 55, "宽": 19, "高": 40, "旋转": -1.0, "框": "撕边"},
            {"x": 50.5, "y": 5,  "宽": 19, "高": 40, "旋转": 1.5,  "框": "卡其衬"},
            {"x": 72,   "y": 12, "宽": 19, "高": 40, "旋转": -1.2, "框": "拍立得"},
            {"x": 50.5, "y": 48, "宽": 19, "高": 40, "旋转": -0.8, "框": "拍立得"},
            {"x": 72,   "y": 55, "宽": 19, "高": 40, "旋转": 1.0,  "框": "撕边"},
        ],
    },
    {
        "名": "横排三叠",
        "说明": "一张大横图打头、两张并排、最后一条长的 —— 横构图照片最适合，铺到 95%",
        "槽": [
            {"x": 3.5,  "y": 5,  "宽": 44, "高": 30, "旋转": -0.8, "框": "卡其衬"},
            {"x": 3.5,  "y": 38, "宽": 20, "高": 27, "旋转": 1.3,  "框": "拍立得"},
            {"x": 27.5, "y": 38, "宽": 20, "高": 27, "旋转": -1.1, "框": "拍立得"},
            {"x": 3.5,  "y": 68, "宽": 44, "高": 27, "旋转": 0.7,  "框": "拍立得"},
            {"x": 50.5, "y": 5,  "宽": 44, "高": 30, "旋转": 0.8,  "框": "卡其衬"},
            {"x": 50.5, "y": 38, "宽": 20, "高": 27, "旋转": -1.3, "框": "拍立得"},
            {"x": 74.5, "y": 38, "宽": 20, "高": 27, "旋转": 1.1,  "框": "拍立得"},
            {"x": 50.5, "y": 68, "宽": 44, "高": 27, "旋转": -0.7, "框": "拍立得"},
        ],
    },
]


def 全部版式们():
    """内置的几套摆法 + 站长自己存的模板，合成一个列表给前端和后台用。

    排序：**自己存的放前面**（常用的在前，不用往下翻），内置的垫底。
    下拉里默认选中的仍然是「老排版」（模板里写死 selected），
    所以就算顺序变了，新建的册也不会被随便一套模板带跑。

    自定义模板多带两个键：
        自定  —— 模板的 pk，用来在界面上认出「这是我自己存的」
        装饰  —— 便签/胶带/贴纸的完整信息，套用时原样复刻
                （内置版式没有这个键，所以只会铺照片+自动贴胶带）
    """
    from .models import 排版模板
    from django.core.files.storage import default_storage

    出 = []
    for 模 in 排版模板.objects.all():
        try:
            内容 = json.loads(模.内容 or "{}")
        except ValueError:
            内容 = {}
        槽 = 内容.get("槽") or []
        if not 槽:
            # 存的页上一张照片都没有 —— 这种模板套上去等于把页清空，跳过
            continue

        # 装饰里的小卡存的是文件 name；前端要的是能直接塞进 <img src> 的地址，
        # 在这儿补一个 图址，省得前端自己拼 MEDIA_URL（本地和线上还不一样）。
        装饰 = []
        for 饰 in (内容.get("装饰") or []):
            一 = dict(饰)
            图 = (一.get("图") or "").strip()
            try:
                一["图址"] = default_storage.url(图) if 图 else ""
            except Exception:
                一["图址"] = ""
            装饰.append(一)

        出.append({
            "名": "★ " + 模.名,
            "说明": 模.说明 or ("存自 " + (模.来源 or "某一页")),
            "槽": 槽,
            "装饰": 装饰,
            "自定": 模.pk,
            "来源": 模.来源 or "",
        })

    for 式 in 排版本式们:
        出.append(dict(式))
    return 出


def 铺一册照片(册, 式, 连老页=False):
    """把一册照片按版式铺成手账元素。返回 (铺了几页, 跳过几页, 总页数)。

    为什么抽成函数：
      后台「一键铺开」按钮要用，批量传完的「自动摆」也要用。
      两处各写一遍，迟早会出现「按钮铺出来的和自动铺出来的不一样」。

    两种版式走同一条路：
      · 内置版式：只有「槽」 → 铺照片，并自动给每张贴一条胶带
      · 自定义模板：还有「装饰」 → 照片照槽铺，便签/胶带/贴纸按模板原样复刻，
        这时候不再自动加胶带（模板里已经有了，再加就是两条）
    """
    from .models import 照片, 手账元素

    槽们 = 式.get("槽") or []
    装饰们 = 式.get("装饰")
    有装饰 = 装饰们 is not None
    装饰们 = 装饰们 or []

    if not 槽们:
        return 0, 0, 0

    片们 = list(照片.objects.filter(分类=册).order_by("排序", "-上传时间"))
    if not 片们:
        return 0, 0, 0

    总页 = (len(片们) + 照片每页数 - 1) // 照片每页数
    铺了 = 0
    跳过 = 0
    for 页号 in range(1, 总页 + 1):
        本页 = 片们[(页号 - 1) * 照片每页数: 页号 * 照片每页数]
        已有 = 手账元素.objects.filter(册=册, 页=页号).count()
        if 已有 and not 连老页:
            跳过 += 1
            continue
        手账元素.objects.filter(册=册, 页=页号).delete()

        for 序, 片 in enumerate(本页):
            # 模板位比这一页的照片少，多出来的照片就不放了 ——
            # 硬塞回第一个槽会两张叠在一起，比少放一张还难看
            if 序 >= len(槽们):
                break
            槽 = 槽们[序]
            手账元素.objects.create(
                册=册, 页=页号, 类型="图片", 图=片.图片.name,
                # 照片自己挑过框就用它的，没挑过才用版式定的框
                框=((片.框 or "").strip() or 槽.get("框") or ""),
                x=槽["x"], y=槽["y"], 宽=槽["宽"], 高=槽["高"],
                旋转=槽.get("旋转") or 0, 层级=6, 排序=序,
            )
            if not 有装饰:
                # 一条胶带贴在这张照片上沿偏左 ——
                # 没有胶带的手账像贴在玻璃上，有胶带才像贴在本子上
                手账元素.objects.create(
                    册=册, 页=页号, 类型="胶带", 框="",
                    色=(片.胶带色 or "杏橙"),
                    x=round(槽["x"] + 槽["宽"] * 0.2, 2),
                    y=round(槽["y"] - 1.6, 2),
                    宽=round(min(9.0, 槽["宽"] * 0.55), 2), 高=2.5,
                    旋转=-4.0, 层级=40, 排序=序,
                )

        for 饰 in 装饰们:
            手账元素.objects.create(
                册=册, 页=页号,
                类型=(饰.get("类型") or "便签"),
                框=(饰.get("框") or "")[:12],
                文字=(饰.get("文字") or "")[:2000],
                色=(饰.get("色") or "")[:16],
                图=(饰.get("图") or ""),        # 小卡图片；便签这里是空
                x=饰.get("x") or 0, y=饰.get("y") or 0,
                宽=饰.get("宽") or 10, 高=饰.get("高") or 10,
                旋转=饰.get("旋转") or 0,
                层级=饰.get("层级") or 20,
                字号=饰.get("字号") or 0,
                排序=饰.get("排序") or 0,
            )
        铺了 += 1
    return 铺了, 跳过, 总页


@要登录
def 照片墙管理(请求):
    """后台上传 / 管理照片墙（只有站长）。

    用户明确要求「只能站长用，后台可以上传照片」，所以：
        上传在这里，前台只负责好看地摆出来。

    2026-11-27 又重做了一遍。用户看了上一版说：
        「图二这种信息密度太低了，也不能批量上传排序，也没有默认模板整理」
    所以这一页现在长成这样：
      · 上传区能**多选 + 整个拖进来**，一次传十几张
      · 列表从「一张一行的大表格」改成缩略图网格，一屏能看三十张
      · 能勾一堆做批量：改分类、批量删、批量换框、批量开拍立得/大格
      · 同一个相册里直接拖着换顺序（松手就存）
      · 「整理」把顺序重写成干净的 0、1、2……，并告诉你每张会落在第几页第几格

    几处小心思（上一版就定了，继续沿用）：
      · 倾斜角度和胶带色在**上传时随机定下来**，之后不变 ——
        每次刷新都换会让整面墙在跳，很晃眼。
      · 图片不强制裁切（拍立得的白边由 CSS 加），
        因为用户拍的照片有横有竖，裁成统一比例会破坏构图。
      · 「占大格」是站长手动勾的，不自动判断 ——
        哪张该当视觉重点，只有站长的眼睛知道。
    """
    from .models import 照片, 手账元素, 照片相册, 照片册名们

    每页数 = 照片每页数
    认得的后缀 = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif")
    最大字节 = 12 * 1024 * 1024

    def 存一张(图, 类, 框, 说明, 拍立得, 大格, 序):
        """把一张上传的文件变成 照片 记录。返回 (记录, 出错原因)。"""
        import random

        名 = (图.name or "").lower()
        if not 名.endswith(认得的后缀):
            return None, "「%s」不是图片" % (图.name or "无名")
        if 图.size > 最大字节:
            return None, "「%s」太大（%.1f MB）" % (图.name, 图.size / 1024 / 1024)
        return 照片.objects.create(
            图片=图,
            一句话=(说明 or "").strip()[:60],
            分类=(类 or "").strip()[:20],
            框=(框 or "").strip()[:12],
            倾斜角度=round(random.uniform(-2.6, 2.6), 2),
            胶带色=random.choice(["薄荷", "樱粉", "杏橙", "牛皮", "柠檬"]),
            拍立得=拍立得,
            大格=大格,
            排序=序,
        ), ""

    def 下一序(类):
        """新传的接在这个相册已有的排后面，不要全挤到最前面。"""
        末 = (照片.objects.filter(分类=类).order_by("-排序")
              .values_list("排序", flat=True).first())
        return (末 + 1) if 末 is not None else 0

    def 三态(值):
        """批量改的「不动 / 是 / 否」：空字符串 = 这一项不改。"""
        return {"1": True, "0": False}.get((值 or "").strip())

    if 请求.method == "POST":
        动作 = (请求.POST.get("动作") or "").strip()
        对象 = 照片.objects.filter(pk=请求.POST.get("编号")).first()

        if 动作 in ("批量传", "上传"):
            # 批量传走 getlist（多选 / 拖一片进来）；单张的老表单也走同一条路，
            # 免得两套上传逻辑以后各修一个 bug。
            if 动作 == "批量传":
                图们 = 请求.FILES.getlist("图片们")
            else:
                图们 = [x for x in [请求.FILES.get("图片")] if x]
            if not 图们:
                messages.error(请求, "要选至少一张照片。")
                return redirect("后台照片墙")

            类 = (请求.POST.get("分类") or "").strip()[:20]
            框 = (请求.POST.get("框") or "").strip()[:12]
            用文件名 = bool(请求.POST.get("用文件名"))
            拍立得 = bool(请求.POST.get("拍立得"))
            大格 = bool(请求.POST.get("大格"))

            # 填了一个新名字就等于新建相册 —— 顺手登记进相册表，
            # 这样它以后哪怕照片删光了，也还能在「分类签」下拉里选到、能单独删掉。
            if 类:
                照片相册.objects.get_or_create(名=类)

            起 = 下一序(类)
            成了 = 0
            错们 = []
            for 偏移, 图 in enumerate(图们):
                说明 = ""
                if 用文件名:
                    # 用文件名当说明：批量传风景照时省得一张张打字。
                    # 去掉扩展名，下划线换空格 —— 手机导出的 IMG_2041 至少看着像句话。
                    import os as _os

                    说明 = _os.path.splitext(图.name or "")[0].replace("_", " ")[:60]
                记录, 错 = 存一张(图, 类, 框, 说明, 拍立得, 大格, 起 + 偏移)
                if 记录:
                    成了 += 1
                else:
                    错们.append(错)

            if 成了:
                messages.success(请求, "贴上去 %d 张。" % 成了)
            if 错们:
                messages.error(请求, "有 %d 张没进去：%s" % (len(错们), "；".join(错们[:5])))

            # 传完顺手按选好的版式摆开。
            # 用户原话：「我这里上传31张，不能给我选择模板吗」。
            # 这样就不用「传完 → 回列表 → 找到这一册 → 再点一键铺开」绕一圈。
            版 = (请求.POST.get("版式") or "").strip()
            if 成了 and 类 and 版 != "":
                try:
                    式 = 全部版式们()[int(版)]
                except (ValueError, IndexError):
                    式 = None
                if 式:
                    铺了, 跳过, 总页 = 铺一册照片(类, 式)
                    messages.success(
                        请求,
                        "顺手按「%s」摆好了 %d 页（这一册共 %d 页）%s。不满意回下面换一套再铺。"
                        % (式["名"], 铺了, 总页,
                           ("，%d 页原来就有排版、没动" % 跳过) if 跳过 else ""))
        elif 动作 == "批量改":
            号们 = [x for x in 请求.POST.getlist("编号们") if str(x).isdigit()]
            群 = list(照片.objects.filter(pk__in=号们))
            if not 群:
                messages.error(请求, "没有勾选照片。")
                return redirect("后台照片墙")

            类 = (请求.POST.get("分类") or "").strip()
            框 = (请求.POST.get("框") or "").strip()
            拍 = 三态(请求.POST.get("拍立得"))
            大 = 三态(请求.POST.get("大格"))

            动过 = 0
            for 片 in 群:
                改 = []
                if 类:
                    片.分类 = 类[:20]
                    改.append("分类")
                if 框 == "清":
                    片.框 = ""
                    改.append("框")
                elif 框:
                    片.框 = 框[:12]
                    改.append("框")
                if 拍 is not None:
                    片.拍立得 = 拍
                    改.append("拍立得")
                if 大 is not None:
                    片.大格 = 大
                    改.append("大格")
                if 改:
                    片.save(update_fields=改)
                    动过 += 1
            if 动过:
                # 批量改到一个新分类名，同样顺手登记成相册
                if 类:
                    照片相册.objects.get_or_create(名=类[:20])
                messages.success(请求, "批量改了 %d 张。" % 动过)
            else:
                messages.info(请求, "没选要改什么，什么也没动。")
        elif 动作 == "批量删":
            号们 = [x for x in 请求.POST.getlist("编号们") if str(x).isdigit()]
            群 = list(照片.objects.filter(pk__in=号们))
            for 片 in 群:
                # 连文件一起删，不然 上传/照片墙/ 会越堆越多
                try:
                    片.图片.delete(save=False)
                except Exception:
                    pass
                片.delete()
            messages.success(请求, "删掉了 %d 张。" % len(群))
        elif 动作 == "重排":
            # 拖拽换顺序：前端把这一组的 pk 按新顺序串成 "3,1,7" 提上来，
            # 后端照这个顺序把 排序 写成 0、1、2……
            号们 = [int(x) for x in (请求.POST.get("序们") or "").split(",")
                    if x.strip().isdigit()]
            for 序, 号 in enumerate(号们):
                照片.objects.filter(pk=号).update(排序=序)
            return JsonResponse({"好": True, "存了": len(号们)})
        elif 动作 == "整理":
            # 把顺序重写成干净的 0、1、2……：用户说「也没有默认模板整理」。
            # 之前所有照片的 排序 都是 0，全靠 -上传时间 兜底，
            # 想插入一张到中间根本没缝隙可用。
            倒序 = (请求.POST.get("方向") or "") == "倒"
            全体 = list(照片.objects.order_by(("-" if 倒序 else "") + "上传时间", "id"))
            for 序, 片 in enumerate(全体):
                片.排序 = 序
            照片.objects.bulk_update(全体, ["排序"])
            messages.success(请求, "整理好了：%d 张按上传时间%s重新编号。"
                             % (len(全体), "倒序" if 倒序 else "正序"))
        elif 动作 == "套版式":
            # 用户：「我批量上传照片就没有给我几套默认模板自动摆放吗，不然很丑的」。
            #
            # 之前只能在手账编辑器里一页一页套版式，新传一批照片得进去点 N 次。
            # 现在在这一页就能「选一套版式，把这一册整册铺开」。
            #
            # 具体铺法和「批量传完自动摆」共用 铺一册照片()，不各写一遍。
            # 已有排版的页默认跳过 —— 老页面上有便签、手写字，重铺会抹掉。
            册 = (请求.POST.get("册") or "").strip()
            版 = (请求.POST.get("版式") or "0").strip()
            连老页 = bool(请求.POST.get("重铺"))
            try:
                # ★ 必须从 全部版式们() 里取，不能直接用 排版本式们 ——
                #   下拉里的序号是「自己存的模板 + 内置的」拼起来的，
                #   用内置列表按下标取会拿到完全另一套（踩过：套自己的模板，
                #   结果按「老排版」铺了，便签小卡全没跟过来）。
                式 = 全部版式们()[int(版)]
            except (ValueError, IndexError):
                messages.error(请求, "没有这套版式。")
                return redirect("后台照片墙")

            铺了, 跳过, 总页 = 铺一册照片(册, 式, 连老页)
            if not 总页:
                messages.error(请求, "「%s」里还没有照片。" % (册 or "未分类"))
                return redirect("后台照片墙")

            messages.success(请求, "按「%s」铺好了 %d 页%s。去前台看看，不满意再换一套。"
                             % (式["名"], 铺了,
                                ("，跳过 %d 页已经有排版的" % 跳过) if 跳过 else ""))
        elif 动作 == "删相册":
            # 用户：「也不能删掉之前的分类」。
            # 有一张照片就不让删 —— 删相册连带删照片太危险，
            # 宁可让站长先自己把照片挪走或删掉。
            册 = (请求.POST.get("册") or "").strip()
            if not 册:
                messages.error(请求, "没说删哪一本。")
                return redirect("后台照片墙")
            片数 = 照片.objects.filter(分类=册).count()
            if 片数:
                messages.error(请求, "「%s」里还有 %d 张照片，先把它们的分类改掉或删掉，才能删这本。"
                               % (册, 片数))
                return redirect("后台照片墙")
            照片相册.objects.filter(名=册).delete()
            删元素 = 手账元素.objects.filter(册=册).count()
            手账元素.objects.filter(册=册).delete()
            messages.success(请求, "「%s」删掉了%s。"
                             % (册, ("，连带 %d 个排版元素" % 删元素) if 删元素 else ""))
        elif 动作 == "删除" and 对象:
            try:
                对象.图片.delete(save=False)
            except Exception:
                pass
            对象.delete()
            messages.success(请求, "照片删掉了。")
        elif 动作 == "改" and 对象:
            对象.一句话 = (请求.POST.get("一句话") or "").strip()[:60]
            对象.分类 = (请求.POST.get("分类") or "").strip()[:20]
            对象.框 = (请求.POST.get("框") or "").strip()[:12]
            对象.拍立得 = bool(请求.POST.get("拍立得"))
            对象.大格 = bool(请求.POST.get("大格"))
            try:
                对象.排序 = int(请求.POST.get("排序") or 0)
            except ValueError:
                对象.排序 = 0
            对象.save(update_fields=["一句话", "分类", "框", "拍立得", "大格", "排序"])
            messages.success(请求, "改好了。")
        return redirect("后台照片墙")

    片们 = list(照片.objects.all())

    # ★ 分类清单必须走 照片册名们()，不能只从 照片.分类 去重。
    #   踩过：在编辑器里新建的空相册，这儿看不见、也没法删 ——
    #   用户原话「我创建一个新分类这里没有显示，也不能删掉之前的分类」。
    类们 = 照片册名们()

    # 按相册分组（空相册也列出来，好让站长看见它、删掉它），
    # 组内排好，顺手算出「这张会落在第几页第几格」——
    # 一页 8 张，按 排序 升序在相册内切分。
    # 有了这个，站长排顺序时一眼就能看出最后翻出来是什么样。
    组们 = []
    for 类 in 类们:
        群 = [片 for 片 in 片们 if 片.分类 == 类]
        群.sort(key=lambda r: (r.排序, -r.上传时间.timestamp()))
        for 序, 片 in enumerate(群):
            片.格页 = 序 // 每页数 + 1
            片.格号 = 序 % 每页数 + 1
        组们.append({
            "名": 类, "原": 类, "片们": 群,
            "数": len(群), "页数": (len(群) + 每页数 - 1) // 每页数,
        })

    # 分类是空的那些（以及老数据里可能有、但没登记的分类）垫在最后
    散的 = [片 for 片 in 片们 if 片.分类 not in 类们]
    if 散的:
        散的.sort(key=lambda r: (r.排序, -r.上传时间.timestamp()))
        for 序, 片 in enumerate(散的):
            片.格页 = 序 // 每页数 + 1
            片.格号 = 序 % 每页数 + 1
        组们.append({
            "名": "未分类", "原": "", "片们": 散的,
            "数": len(散的), "页数": (len(散的) + 每页数 - 1) // 每页数,
        })

    return render(请求, "后台照片墙.html", {
        "片们": 片们,
        "组们": 组们,
        "类们": 类们,
        "总数": len(片们),
        "每页数": 每页数,
        "框选项": 手账元素框选项(),
        # 「一键铺开」那排下拉用的现成摆法（内置几套 + 我自己存的模板）
        "版式们": 全部版式们(),
        # 同一份的 JSON：页面上的小预览图是 JS 按坐标画的，不用再请求一次
        "版式JSON": json.dumps(全部版式们(), ensure_ascii=False),
        "胶带色们": ["薄荷", "樱粉", "杏橙", "牛皮", "柠檬"],
        "后台栏目": "照片墙",
    })


def 手账元素框选项():
    """框样式清单（和手账编辑器同一份，别抄两遍 —— 以后加框只改模型里那处）。"""
    from .models import 手账元素

    return 手账元素.框选项


# ================================================================ 手账自由排版（可视化编辑器）

def _手账元素序化(元):
    """一条 手账元素 变成前端好用的字典。百分比留 3 位小数就够摆准了。

    ★ 除了给人看的 图址，还会带一份 图（文件 name）。
      「换一张照片 / 两张对换」是前端改完再点保存——保存时后端只认 图，
      没有 name 就没法落库（踩过：只改 图址，保存完刷新又变回原来那张）。
    """
    return {
        "编号": 元.pk,
        "类型": 元.类型,
        "图址": 元.图址(),
        "图": (元.图.name if 元.图 else ""),
        "文字": 元.文字,
        "框": 元.框,
        "色": 元.色,
        "x": round(元.x, 3),
        "y": round(元.y, 3),
        "宽": round(元.宽, 3),
        "高": round(元.高, 3),
        "旋转": round(元.旋转, 2),
        "层级": 元.层级,
        "字号": round(元.字号 or 0, 1),
    }


def _手账册们():
    """编辑器里能切换的相册名。

    和前台用的是同一个来源（照片相册表 + 照片里出现过的分类），
    这样「后台能切到的」和「前台能看到的」永远是同一套，
    不会出现「后台建的相册前台上没有」。
    """
    from .models import 照片册名们

    return 照片册名们()


@要登录
def 手账排版(请求):
    """可视化编排照片墙的跨页（只有站长）。

    为什么单独开一页，不塞进「照片墙管理」：
        那一页是清单式的（传照片、改一句话、删）；
        这一页是画布式的（拖来拖去摆位置）。
        两种操作方式差很远，混在一起会互相碍事。

    为什么位置存百分比而不是像素：
        跨页画布固定 1500x900，但整张会被等比缩放到各种窗口。
        存百分比就跟缩放无关，换屏幕也不会跑偏。
    """
    from .models import 手账元素, 照片, 照片相册, 排版模板

    from django.core.files.storage import default_storage

    if 请求.method == "POST":
        动作 = (请求.POST.get("动作") or "").strip()

        # ---------------- 传一张图，立刻落库，返回它的编号和图址
        if 动作 == "传图":
            图 = 请求.FILES.get("图")
            if not 图:
                return JsonResponse({"错": "没收到图片"}, status=400)
            名 = (图.name or "").lower()
            if not 名.endswith((".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif")):
                return JsonResponse({"错": "只收 jpg / png / gif / webp / avif"
                                     " 这几种图片"}, status=400)
            if 图.size > 12 * 1024 * 1024:
                return JsonResponse({"错": "图片超过 12MB 了，换小一点的"}, status=400)

            try:
                页 = max(1, int(请求.POST.get("页") or 1))
            except (TypeError, ValueError):
                页 = 1

            元 = 手账元素.objects.create(
                册=(请求.POST.get("册") or "").strip()[:20],
                页=页,
                类型="图片",
                图=图,
                框=(请求.POST.get("框") or "拍立得")[:16],
                x=_取数(请求.POST.get("x"), 10),
                y=_取数(请求.POST.get("y"), 10),
                宽=_取数(请求.POST.get("宽"), 20),
                高=_取数(请求.POST.get("高"), 25),
                层级=int(_取数(请求.POST.get("层级"), 20)),
            )
            return JsonResponse({"好": True, "元素": _手账元素序化(元)})

        # ---------------- 把这一页存成模板
        #
        # 用户要求：「可以把自己摆的某一页可以存储为模板」。
        #
        # 存的东西分两堆：
        #   图片（宽 ≥ 13 的那些）→ 只存位置/框/旋转/尺寸，不存图 ——
        #       模板要能套到别的册别的页上，存了具体哪张照片就用不了。
        #   其余（便签/胶带/色块/贴纸/小字卡）→ 连文字、颜色、字号一起存，
        #       套用时原样复刻，这样「自己摆的一页」是真的整页复现。
        #
        # 那些 5% 宽的小卡图片不存：它们引用的是 手账素材/ 下的公共图，
        # 但模板里没有「图」这个字段，硬存一个路径套到别的页反而会露馅。
        if 动作 == "存模板":
            名 = (请求.POST.get("名") or "").strip()[:30]
            if not 名:
                return JsonResponse({"错": "给这个模板起个名字吧"}, status=400)

            册 = (请求.POST.get("册") or "").strip()[:20]
            try:
                页 = max(1, int(请求.POST.get("页") or 1))
            except (TypeError, ValueError):
                页 = 1

            本页 = list(手账元素.objects.filter(册=册, 页=页))
            if not 本页:
                return JsonResponse({"错": "这一页还什么都没有，先摆点东西"}, status=400)

            槽 = []
            装饰 = []
            for 元 in 本页:
                if 元.类型 == "图片" and (元.宽 or 0) >= 13:
                    # 照片位：只留位置和框，记住具体哪张照片就没法套到别的册了
                    槽.append({
                        "x": round(元.x, 2), "y": round(元.y, 2),
                        "宽": round(元.宽, 2), "高": round(元.高, 2),
                        "旋转": round(元.旋转, 1), "框": 元.框 or "",
                    })
                else:
                    # 其余全算装饰：便签/胶带/色块/贴纸，还有那种 5~7% 宽的小卡图片。
                    # 小卡要连图一起存 —— 它引用的是 手账素材/ 下的公共图，
                    # 换个册照样能用；不存的话套用之后那几张卡就凭空消失了。
                    装饰.append({
                        "类型": 元.类型,
                        "框": 元.框 or "",
                        "文字": 元.文字 or "",
                        "色": 元.色 or "",
                        "图": (元.图.name if 元.图 else ""),
                        "x": round(元.x, 2), "y": round(元.y, 2),
                        "宽": round(元.宽, 2), "高": round(元.高, 2),
                        "旋转": round(元.旋转, 1),
                        "层级": 元.层级,
                        "字号": round(元.字号 or 0, 1),
                        "排序": 元.排序,
                    })

            if not 槽:
                return JsonResponse({"错": "这一页没有照片，模板里没有照片位就没法套到别的页"}, status=400)

            来源 = "%s 第 %d 页" % (册 or "未分类", 页)
            模 = 排版模板.objects.create(
                名=名,
                说明=(请求.POST.get("说明") or "").strip()[:80] or ("存自 " + 来源),
                来源=来源,
                内容=json.dumps({"槽": 槽, "装饰": 装饰}, ensure_ascii=False),
                图片位=len(槽),
            )
            return JsonResponse({
                "好": True, "编号": 模.pk, "名": 模.名,
                "位": len(槽), "装饰": len(装饰),
            })

        # ---------------- 删掉一套自己存的模板
        if 动作 == "删模板":
            try:
                号 = int(请求.POST.get("编号") or 0)
            except (TypeError, ValueError):
                号 = 0
            模 = 排版模板.objects.filter(pk=号).first()
            if not 模:
                return JsonResponse({"错": "这套模板不在了"}, status=400)
            名 = 模.名
            模.delete()
            return JsonResponse({"好": True, "名": 名})

        # ---------------- 新建相册（分类）
        #
        # 用户原话：「还有分类呢，我不能创建分类」。
        # 在这之前相册是从 照片.分类 去重来的，没照片就没有这本，
        # 想先建一本空相册慢慢往里摆是做不到的。
        if 动作 == "建相册":
            名 = (请求.POST.get("名") or "").strip()[:20]
            if not 名:
                return JsonResponse({"错": "相册名不能空着"}, status=400)
            if 照片相册.objects.filter(名=名).exists():
                return JsonResponse({"错": "已经有一本叫「" + 名 + "」的了"}, status=400)
            最大 = (照片相册.objects.order_by("-排序")
                  .values_list("排序", flat=True).first() or 0)
            照片相册.objects.create(名=名, 排序=最大 + 1)
            return JsonResponse({"好": True, "名": 名})

        # ---------------- 把老排版一键变成可编辑元素
        #
        # 为什么需要这个动作：
        #   编辑器刚上线时那一页是空的（库里没有元素），
        #   而前台显示的是模板里写死的那套排版 —— 两边对不上，
        #   用户会以为「编辑器没生效」。
        #   这个按钮把模板那套坐标导入成元素，编辑器里立刻和前台一模一样，
        #   之后就能拖着改。
        if 动作 == "导入默认":
            册 = (请求.POST.get("册") or "").strip()[:20]
            try:
                页 = max(1, int(请求.POST.get("页") or 1))
            except (TypeError, ValueError):
                页 = 1
            建了 = _导入默认排版(册, 页)
            return JsonResponse({
                "好": True, "建了": 建了,
                "元素们": [_手账元素序化(m)
                          for m in 手账元素.objects.filter(册=册, 页=页)],
            })

        # ---------------- 保存整页：改已有的、建新的、删掉没提交的
        if 动作 == "保存":
            try:
                列表 = json.loads(请求.POST.get("元素们") or "[]")
            except ValueError:
                return JsonResponse({"错": "元素们 不是合法 JSON"}, status=400)
            if not isinstance(列表, list):
                return JsonResponse({"错": "元素们 应该是数组"}, status=400)

            册 = (请求.POST.get("册") or "").strip()[:20]
            try:
                页 = max(1, int(请求.POST.get("页") or 1))
            except (TypeError, ValueError):
                页 = 1

            留下 = []
            for 条 in 列表:
                if not isinstance(条, dict):
                    continue
                try:
                    编号 = int(条.get("编号") or 0)
                except (TypeError, ValueError):
                    编号 = 0

                值 = {
                    "类型": (条.get("类型") or "图片")[:10],
                    "文字": (条.get("文字") or "")[:4000],
                    "框": (条.get("框") or "")[:16],
                    "色": (条.get("色") or "")[:16],
                    "x": _取数(条.get("x"), 0),
                    "y": _取数(条.get("y"), 0),
                    "宽": max(1.0, _取数(条.get("宽"), 10)),
                    "高": max(1.0, _取数(条.get("高"), 10)),
                    "旋转": _取数(条.get("旋转"), 0),
                    "层级": int(_取数(条.get("层级"), 10)),
                    "字号": max(0.0, _取数(条.get("字号"), 0)),
                }

                # 换照片 / 两张对换：前端改的是 图（文件 name），
                # 只有这条 explicit 传了才动它 —— 不传就是「这次没想换图」，
                # 别把已有元素的图清空了。
                if 条.get("图") is not None:
                    值["图"] = (条.get("图") or "")[:200]

                元 = 手账元素.objects.filter(pk=编号).first() if 编号 else None
                if 元:
                    for 键, 值v in 值.items():
                        setattr(元, 键, 值v)
                    元.save()
                else:
                    元 = 手账元素.objects.create(册=册, 页=页, **值)
                留下.append(元.pk)

            # 这一页上、这次没提交的，就是要删掉的
            目标 = 手账元素.objects.filter(册=册, 页=页)
            if 留下:
                目标 = 目标.exclude(pk__in=留下)
            删数 = 目标.count()
            目标.delete()

            return JsonResponse({
                "好": True, "留下": len(留下), "删除": 删数,
                "元素们": [_手账元素序化(m)
                          for m in 手账元素.objects.filter(册=册, 页=页)],
            })

        return JsonResponse({"错": "不认识的动作：" + 动作}, status=400)

    # ---------------- GET：渲染编辑器
    册们 = _手账册们()
    请册 = (请求.GET.get("册") or (册们[0] if 册们 else "")).strip()
    if 册们 and 请册 not in 册们:
        请册 = 册们[0]
    try:
        请页 = max(1, int(请求.GET.get("页") or 1))
    except (TypeError, ValueError):
        请页 = 1

    元素们 = [_手账元素序化(m)
              for m in 手账元素.objects.filter(册=请册, 页=请页)]

    # 默认槽位：给「上传后自动摆放」用。
    # 用户说「如果我不想摆放的话，上传图片直接就是默认有几个摆法随机到默认摆放就行了」——
    # 所以把模板里那 8 个照片位的位置/角度/框抽出来给前端，
    # 传一张图就按第一个空槽位落下去，不用手动拖。
    槽位 = []
    扒完 = _扒模板()
    for 位, 类名们, 尺寸 in 扒完:
        if 位 is None or "位" not in 类名们.split():
            continue
        同位的 = [c for w, c, _2 in 扒完 if w == 位]
        槽位.append({
            "x": 尺寸["left"],
            "y": 尺寸["top"],
            "宽": 尺寸["width"] or 20,
            "高": 尺寸["height"] or 25,
            "旋转": 尺寸["旋转"] or 0,
            "框": _猜框(类名们, 同位的),
        })
    # 按 x 再按 y 排一下，让「第一个空位」是从左上往右下的顺序
    槽位.sort(key=lambda s: (round(s["y"] / 8), s["x"]))

    # 各相册各几页 —— 切换按钮上要显示
    #
    # ★ 用户指出「第几页这个怎么回事，要是我有 100 页呢」：
    #   原来页码是写死的 1~9。现在按真实页数算：
    #     图片页数 = ceil(照片数 / 8)
    #     摆过东西的最大页（可能照片为空的额外页）
    #     当前请求的页（允许手动跳到很后面，比如第 100 页）
    #   三者取最大，所以有多少页就能翻多少页。
    页数 = {}
    for 名 in 册们:
        片数 = 照片.objects.filter(分类=名).count()
        页数[名] = max(1, (片数 + 7) // 8)

    本册片数 = 照片.objects.filter(分类=请册).count()
    图片页数 = max(1, (本册片数 + 7) // 8)
    摆过最大页 = (手账元素.objects.filter(册=请册).order_by("-页")
               .values_list("页", flat=True).first() or 0)
    总页 = max(图片页数, 摆过最大页, 请页)

    return render(请求, "后台手账.html", {
        "后台栏目": "手账",
        "册们": 册们,
        "当前册": 请册,
        "当前页": 请页,
        "页数": 页数,
        "总页": 总页,
        "元素JSON": json.dumps(元素们, ensure_ascii=False),
        "框选项": 手账元素.框选项,
        "槽位JSON": json.dumps(槽位, ensure_ascii=False),
        # 现成的摆法：内置几套 + 站长自己存的模板（自己存的排在前面）
        "版式们": 全部版式们(),
        "版式JSON": json.dumps(全部版式们(), ensure_ascii=False),
        # 「换一张照片」挑板：这一册里有哪些照片可选。
        # 点挑板里的一张就换上；要是那张已经在页面上，就两张对换位置 ——
        # 用户要的「切换图片，和照片对换」用同一个面板做完。
        "册照片JSON": json.dumps([
            {"图": 片.图片.name, "图址": 片.图址(), "话": 片.一句话 or ""}
            for 片 in 照片.objects.filter(分类=请册).order_by("排序", "-上传时间")
        ], ensure_ascii=False),
        # 编排布上要铺和前台同一张纸纹，摆的时候才有参照
        "纸纹址": default_storage.url("手账素材/纸纹.jpg"),
    })


def _取数(值, 默认):
    """把表单里的字符串安全地变成浮点数。空、乱写都退回默认值 ——
    编辑器是拖拽界面，偶尔会漏传某个字段，不能让整次保存炸掉。"""
    try:
        return float(值)
    except (TypeError, ValueError):
        return float(默认)


# ================================================================ 从模板「扒」默认排版
#
# 为什么改成扒模板，而不是手抄坐标：
#   第一版我在 Python 里手抄了模板那套 left/top/width/height。
#   结果一导入就露馅 —— 漏了小方贴、底纸、印章、回形针……
#   用户原话：「不是已经有现成的吗，直接扒下来当模板不就行了」。
#   对，模板里每个元素的坐标都明明白白写在 style 里，读出来最忠实，
#   而且以后改了模板，这边不用跟着改（手抄就一定会漏、会过期）。

def _解样式(样式文):
    """从内联 style 里读出 left/top/width/height/rotate/z-index（百分比）。"""
    出 = {}
    式们 = {
        "left": r"left\s*:\s*(-?[\d.]+)%",
        "top": r"top\s*:\s*(-?[\d.]+)%",
        "width": r"width\s*:\s*(-?[\d.]+)%",
        "height": r"height\s*:\s*(-?[\d.]+)%",
        "旋转": r"rotate\(\s*(-?[\d.]+)deg\s*\)",
    }
    for 键, 式 in 式们.items():
        m = re.search(式, 样式文)
        出[键] = float(m.group(1)) if m else None
    m = re.search(r"z-index\s*:\s*(-?\d+)", 样式文)
    出["层级"] = int(m.group(1)) if m else 10
    if 出["left"] is None or 出["top"] is None:
        return None
    return 出


# 纸条上的字没法从模板里可靠地抓（它夹在一堆 <div><br> 中间），
# 所以按「左上角坐标」对一张小表。就这几张，改模板时跟着看一眼即可。
_扒文字表 = {
    (26.6, 35.6): "春日的光落在旧木桌上\n咖啡还温着，书翻到一半\n风从窗口进来，翻了两页\n什么也没说，就坐了一下午",
    (26.8, 66.6): "雨停在半路，热气还在\n她说这样的下午最适合发呆\n于是我们都没有说话",
    (26.2, 79.2): "2022.3-26",
    (33.0, 80.6): "摊开的书页停在那一行\n像有人刚刚离开",
    (2.2, 52.0): "春雨初歇",
    (73.8, 4.6): "· 春日\n· 咖啡与窗\n· 旧书店\n· 雨夜",
    (79.4, 3.4): "叶标本 · 春\n采于旧书店后巷\n2025.3 No.07",
    (84.8, 5.4): "",
    (75.6, 13.4): "",
    (81.6, 12.6): "",
}

# 小卡里那三张图，模板里写的是素材文件名
_扒图表 = {
    (84.8, 5.4): "手账素材/天空绿叶小卡.jpg",
    (75.6, 13.4): "手账素材/旧木盒.jpg",
    (81.6, 12.6): "手账素材/台灯窗景.jpg",
}


def _扒模板():
    """扫一遍模板，把写死的那套排版整段扒下来。

    返回 [(位号, 类名们, 尺寸字典)]：
      位号 —— 这个元素属于第几张照片（None = 不属于任何照片）
      类名们 —— 元素原来的 class，决定它是什么东西
      尺寸字典 —— left/top/width/height/旋转/层级

    ★ 两个必须注意的点（都踩过）：
      ① 属性会跨行。模板里很多是
             <div class="拍立得 位" data-签="..."
                  style="left:6%; ...">
         class 和 style 分在两行。按「逐行」扫只能捞到单行写法的元素，
         照片、胶带、纸条会全部漏掉（第一次就是这样，只导入了 10 个）。
         所以这里用 DOTALL 一次匹配整个开标签。
      ② 位号靠 {% with 位=位们.N %} … {% endwith %} 来标。
         把这三个东西放进同一个正则里按出现顺序处理，
         才知道哪个装饰属于第几张照片。
    """
    路 = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "模板", "空间照片墙.html",
    )
    文 = io.open(路, encoding="utf-8").read()

    # 三种东西一起找：进入某个照片位、离开照片位、一个元素开标签
    图案 = re.compile(
        r"\{%\s*with\s+位=位们\.(\d+)\s*%\}"
        r"|\{%\s*endwith\s*%\}"
        r"|<(?:div|svg)\b[^>]*>",
        re.S,
    )

    # 这些东西是「书本身」的零件（索引贴、书签、折角、页脚、目录页、纸纹…），
    # 不在「排版元素」的范围内，导入时一律跳过。
    跳过类 = ("索引贴", "索引签", "书签", "折角", "页脚", "目录页", "标签",
              "书控件", "点阵", "内框", "中缝", "纸纹", "页环", "翻页层",
              "仿纸", "纸片垫")

    出 = []
    当前位 = None
    for m in 图案.finditer(文):
        段 = m.group(0)
        if 段.startswith("{%"):
            if m.group(1) is not None:
                当前位 = int(m.group(1))
            else:
                当前位 = None
            continue

        类 = re.search(r'class="([^"]*)"', 段, re.S)
        式 = re.search(r'style="([^"]*)"', 段, re.S)
        if not 类 or not 式:
            continue

        类名们 = re.sub(r"\s+", " ", 类.group(1)).strip()
        if any(名 in 类名们 for 名 in 跳过类):
            continue
        # 涂鸦是手画的线条（svg 描边），没法变成元素
        if "涂鸦" in 类名们:
            continue

        尺寸 = _解样式(式.group(1))
        if not 尺寸:
            continue
        出.append((当前位, 类名们, 尺寸))

    return 出


# 有几样东西的位置写在 CSS 里（模板只有 class、没有内联 style），
# 扒模板时读不到，所以在这里补一张小表。数值取自 照片跨页.css：
#   .竖条      left 2.2%  top 52%   3.4% x 9.4%
#   .页脚手写  left 8.5%  top 88.5%
#   .底纸      left 73%   top 3%    19%  x 22%
# 改动那几条 CSS 时记得回来看一眼这张表。
_CSS定位的装饰 = [
    # x, y, 宽, 高, 旋转, 类型, 框, 字, 字号, 色, 层级
    (2.2, 52.0, 3.4, 11.0, -1.6, "便签", "竖排", "春雨初歇", 11.5, "", 48),
    (8.5, 88.5, 16.0, 4.6, -1.1, "便签", "素字", "2026 那年的春天", 15.0, "", 20),
    (73.0, 3.0, 19.0, 22.0, -0.6, "色块", "", "", 0, "白", 5),
]


def _补CSS定位装饰(册, 页):
    """把写在 CSS 里的那几样（竖条、页脚手写、底纸）补进去。返回补了几条。"""
    from .models import 手账元素

    补 = 0
    for x, y, 宽, 高, 旋, 类, 框, 字, 字号, 色, 层 in _CSS定位的装饰:
        手账元素.objects.create(
            册=册, 页=页, 类型=类, 框=框, 文字=字, 字号=字号, 色=色,
            x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=层,
        )
        补 += 1
    return 补


def _猜框(类名们, 同位的类名们):
    """照片该套哪个框。

    模板里照片大多是「拍立得 + 底下垫一块卡其衬」两个元素，
    而框样式库里「卡其衬」就是把衬纸和照片做在一个框里，
    所以这里看同一照片位有没有卡其衬，有就用卡其衬框，并且
    那块卡其衬就不再单独导出了（否则会叠两层衬纸）。
    """
    if "撕边" in 类名们:
        return "撕边"
    if any("卡其衬" in c for c in 同位的类名们):
        return "卡其衬"
    return "拍立得"


def _导入默认排版(册, 页):
    """把模板那套排版整段搬成可编辑元素，返回建了多少条。"""
    from .models import 照片, 手账元素

    if 册:
        全部 = list(照片.objects.filter(分类=册))
    else:
        全部 = list(照片.objects.all())

    起 = (页 - 1) * 8
    当页 = 全部[起:起 + 8]

    手账元素.objects.filter(册=册, 页=页).delete()

    扒 = _扒模板()

    # 每个照片位上有哪些类 —— 用来判断该套哪个框
    位类 = {}
    for 位, 类名们, _ in 扒:
        if 位 is not None:
            位类.setdefault(位, []).append(类名们)

    建了 = 0
    有片 = {}
    用掉的衬 = set()   # 已经并进照片框里的卡其衬，不再单独导出

    # ---------------- 照片：几何直接取模板里那个带「位」类的元素
    #
    # ★ 判断「是照片」只能看有没有 位 这个类，不能看有没有「拍立得」。
    #   踩过：第 4 张照片的 class 是「撕边 位」，没有「拍立得」三个字，
    #   结果它被当成装饰，掉进了「纯色小方块」那一支，照片直接消失。
    for 位, 类名们, 尺寸 in 扒:
        if "位" not in 类名们.split():
            continue
        if 位 is None or 位 >= len(当页):
            continue
        片 = 当页[位]
        # 照片自己指定了框就用它的（后台传照片时能挑框），
        # 没指定才按模板里这个位的装饰猜。
        框 = (片.框 or "").strip() or _猜框(类名们, 位类.get(位, []))
        手账元素.objects.create(
            册=册, 页=页, 类型="图片", 图=片.图片.name, 框=框,
            x=尺寸["left"], y=尺寸["top"],
            宽=尺寸["width"] or 20, 高=尺寸["height"] or 25,
            旋转=尺寸["旋转"] or 0, 层级=max(3, 尺寸["层级"]),
        )
        有片[位] = True
        建了 += 1

    # ---------------- 其余装饰：一件一件照搬
    for 位, 类名们, 尺寸 in 扒:
        # 照片本身已经处理过
        if "位" in 类名们.split():
            continue
        # 属于某个照片位、但那一位没照片 → 这件也不要
        if 位 is not None and 位 not in 有片:
            continue
        # 卡其衬已经并进照片框了，别再单独铺一层
        if "卡其衬" in 类名们 and 位 in 有片:
            用掉的衬.add((位, 尺寸["left"]))
            continue

        x = 尺寸["left"]
        y = 尺寸["top"]
        宽 = 尺寸["width"] or 10
        高 = 尺寸["height"] or 10
        旋 = 尺寸["旋转"] or 0
        层 = 尺寸["层级"]

        字 = _扒文字表.get((round(x, 1), round(y, 1)))
        图 = _扒图表.get((round(x, 1), round(y, 1)))

        if "胶带" in 类名们:
            色 = "杏橙"
            for 名 in ("薄荷", "樱粉", "杏橙", "牛皮", "柠檬"):
                if "胶带-" + 名 in 类名们:
                    色 = 名
            手账元素.objects.create(
                册=册, 页=页, 类型="胶带", 框="", 色=色,
                x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(40, 层),
            )
        elif "小卡" in 类名们 or "底纸" in 类名们:
            if 图:
                手账元素.objects.create(
                    册=册, 页=页, 类型="图片", 图=图, 框="卡片",
                    x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(30, 层),
                )
            elif 字 is not None:
                手账元素.objects.create(
                    册=册, 页=页, 类型="便签", 框="卡片", 文字=字, 字号=6.4,
                    x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(30, 层),
                )
            else:
                手账元素.objects.create(
                    册=册, 页=页, 类型="色块", 框="", 色="白",
                    x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(5, 层),
                )
        elif "竖条" in 类名们:
            手账元素.objects.create(
                册=册, 页=页, 类型="便签", 框="竖排", 文字=字 or "春雨初歇", 字号=11.5,
                x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(20, 层),
            )
        elif "页脚手写" in 类名们:
            手账元素.objects.create(
                册=册, 页=页, 类型="便签", 框="素字", 文字=字 or "2026 那年的春天", 字号=15,
                x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(20, 层),
            )
        elif 字:
            框 = "撕边" if "撕边" in 类名们 else "便签"
            字号 = 10.5 if len(字) > 20 else 11.0
            # 高度放大 25%：模板里那几张纸条是 overflow 可见，字多出来照样看得见；
            # 自定义元素统一 overflow:hidden，照抄原高度会把最后一行切掉（踩过）。
            手账元素.objects.create(
                册=册, 页=页, 类型="便签", 框=框, 文字=字, 字号=字号,
                x=x, y=y, 宽=宽, 高=round(高 * 1.25, 2), 旋转=旋, 层级=max(30, 层),
            )
        else:
            # 剩下的是纯色小方块（左边缘那两块卡其贴纸之类）
            手账元素.objects.create(
                册=册, 页=页, 类型="色块", 框="", 色="牛皮",
                x=x, y=y, 宽=宽, 高=高, 旋转=旋, 层级=max(20, 层),
            )
        建了 += 1

    # ---------------- 写在 CSS 里的那几样（竖条、页脚手写、底纸）
    建了 += _补CSS定位装饰(册, 页)

    return 建了
