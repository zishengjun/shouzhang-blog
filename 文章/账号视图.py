# -*- coding: utf-8 -*-
"""访客账号：注册、登录、我的账户、点赞。

权限只有两种，用 Django 自带的 is_staff 区分，不另建角色表：
  · 站长（is_staff=True）：登录后底部直接进 /写/ 写作后台
  · 访客（普通账号）：能留言、能点赞，进「我的账户」看自己的东西，进不了 /写/

为什么不给访客开一个「评论管理」：评论审核、改站点设置这些一旦放开，
任何一个注册用户都能清空你的博客。前台只需要「能互动」。
"""
import re
from datetime import date

from django.contrib import messages
from django.contrib.auth import authenticate, login as 登录, logout as 退出
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import 点赞, 留言, 文章
from . import 限流

# 限流参数（桶名, 上限, 窗口秒）。想放宽/收紧就改这里。
登录上限, 登录窗口 = 8, 600        # 同 IP 10 分钟最多失败 8 次
注册上限, 注册窗口 = 5, 3600       # 同 IP 1 小时最多 5 个账号
留言上限, 留言窗口 = 10, 600       # 同 IP 10 分钟最多 10 条留言

# 用户名只允许这些：字母、数字、下划线、汉字，2~20 位。
# 别放开成任意字符 —— 用户名会出现在留言、URL 里，逗号和斜杠都会惹麻烦。
_用户名式 = re.compile(r"^[\w\u4e00-\u9fa5]{2,20}$")


def 安全下一步(值, 默认=""):
    """只允许站内路径，避免 ?下一步=https://坏站点 把人带走（开放重定向）。

    默认返回空串而不是某个页面：调用方靠「空串」判断「用户没有指定去处」，
    从而按身份分流（站长进后台、访客进我的账户）。如果这里塞一个默认页，
    站长登录也会被送到访客页 —— 踩过。
    """
    值 = (值 or "").strip()
    if 值.startswith("/") and not 值.startswith("//") and not 值.startswith("/\\"):
        return 值
    return 默认


def 去哪(用户, 下一步=""):
    """登录成功后按身份分流：站长进写作后台，一级用户进安利管理，
    访客回他刚才在的地方。

    跳转一律用 URL 名字（reverse），别写死 "/我的/" —— 中文路径在重定向头里
    会被百分号编码，测试和日志里对不上，也不利于换部署前缀。
    """
    if 下一步:
        return 下一步
    if 用户.is_staff:
        return reverse("后台首页")
    from .models import 取用户等级

    if 取用户等级(用户) == 1:
        return reverse("后台安利")
    return reverse("我的账户")


def _补通用(请求, 数据):
    """登录 / 注册 / 我的账户也要通用数据（侧栏导航、「请求」变量），
    否则侧栏是空的、模板里 {{ 请求.user }} 取不到东西。

    views 会 import 本模块吗？不会 —— 是本模块在函数里 import views，
    这样不会形成循环导入。
    """
    from .views import 带通用数据, 今日手帐抬头

    数据 = 带通用数据(请求, 数据, 栏目=数据.get("栏目", ""))
    数据.update(今日手帐抬头())
    return 数据


# ================================================================ 注册
def 注册(请求):
    if 请求.user.is_authenticated:
        return redirect(去哪(请求.user))

    下一步 = 安全下一步(请求.GET.get("下一步") or 请求.POST.get("下一步"), reverse("我的账户"))
    错误们 = {}
    填的 = {"username": "", "email": ""}

    if 请求.method == "POST":
        # 注册限流：同 IP 一小时最多 5 个账号。
        # 这里先「计数」再「判断」——不管这次注册成不成功都算一次尝试。
        # 只统计成功的话，脚本可以拿重复用户名反复试，限流等于没有（踩过）。
        能, 等 = 限流.数一下("注册", 请求, 注册上限, 注册窗口)
        if not 能:
            return render(请求, "账号表单.html", _补通用(请求, {
                "错误们": {},
                "填的": 填的,
                "下一步": 下一步,
                "标题": "注册",
                "被限流": "注册太频繁了，请等 %d 分钟再试。" % max(1, 等 // 60),
            }))

        填的["username"] = (请求.POST.get("username") or "").strip()
        填的["email"] = (请求.POST.get("email") or "").strip()
        密码 = 请求.POST.get("password") or ""
        再输 = 请求.POST.get("password2") or ""

        if not _用户名式.match(填的["username"]):
            错误们["username"] = "用户名 2~20 位，只能用字母、数字、下划线或汉字。"
        elif User.objects.filter(username__iexact=填的["username"]).exists():
            错误们["username"] = "这个用户名已经有人用了，换一个吧。"
        if len(密码) < 8:
            错误们["password"] = "密码至少 8 位。"
        elif 密码 != 再输:
            错误们["password"] = "两次输入的密码不一样。"
        if 填的["email"] and "@" not in 填的["email"]:
            错误们["email"] = "邮箱格式看着不对（也可以留空）。"

        if not 错误们:
            try:
                新用户 = User.objects.create_user(
                    username=填的["username"], email=填的["email"], password=密码
                )
            except IntegrityError:
                # 两个人同时抢同一个名字，数据库唯一约束兜底
                错误们["username"] = "这个用户名已经有人用了，换一个吧。"
            else:
                # 注册完直接登进去，省得再打一遍密码
                登录(请求, authenticate(请求, username=填的["username"], password=密码))
                messages.success(请求, "欢迎！账号建好啦，以后用这个登录就能留言和点赞。")
                return redirect(下一步)

    数据 = {"错误们": 错误们, "填的": 填的, "下一步": 下一步, "标题": "注册"}
    return render(请求, "账号表单.html", _补通用(请求, 数据))


# ================================================================ 登录（站长和访客同一个入口）
def 登录页(请求):
    if 请求.user.is_authenticated:
        return redirect(去哪(请求.user))

    下一步 = 安全下一步(请求.GET.get("下一步") or 请求.POST.get("下一步"))
    错误 = ""
    用户名 = ""

    if 请求.method == "POST":
        # 先看封没封：没到上限才允许尝试。
        # 不挡的话，撞库脚本一晚上就能把「zisheng」的密码穷举出来。
        能, 等 = 限流.还能试吗("登录", 请求, 登录上限, 登录窗口)
        if not 能:
            数据 = {"用户名": (请求.POST.get("username") or "").strip(), "下一步": 下一步,
                    "标题": "登录", "被限流": "密码错太多次了，请等 %d 分钟再试。"
                    % max(1, 等 // 60)}
            return render(请求, "账号表单.html", _补通用(请求, 数据))

        用户名 = (请求.POST.get("username") or "").strip()
        用户 = authenticate(请求, username=用户名, password=请求.POST.get("password") or "")
        if 用户 is None:
            限流.数一下("登录", 请求, 登录上限, 登录窗口)   # 只记失败
            错误 = "用户名或密码不对，再试一次。"
        elif not 用户.is_active:
            错误 = "这个账号被停用了。"
        else:
            限流.清零("登录", 请求)                          # 成功就清空计数
            登录(请求, 用户)
            return redirect(去哪(用户, 下一步))

    数据 = {"错误": 错误, "用户名": 用户名, "下一步": 下一步, "标题": "登录"}
    return render(请求, "账号表单.html", _补通用(请求, 数据))


def 退出登录(请求):
    退出(请求)
    messages.success(请求, "已经退出了，随时回来。")
    return redirect("/")


# ================================================================ 签到
@require_POST
def 签到按钮(请求):
    """今天签一次。同一天再点就是「已签过」，不报错也不重复计。

    为什么用 POST 而不是点链接：签到会写库，GET 会被浏览器预取、
    被爬虫顺手点掉，还容易被 CSRF 拿去做。
    """
    if not 请求.user.is_authenticated:
        return redirect(reverse("登录") + "?下一步=" + reverse("我的账户"))

    from django.db import IntegrityError

    from .models import 签到

    今天 = date.today()
    try:
        签到.objects.create(用户=请求.user, 日期=今天)
        messages.success(请求, "签到成功！累计 %d 天。" % 签到.objects.filter(用户=请求.user).count())
    except IntegrityError:
        messages.info(请求, "今天已经签过了，明天再来。")
    return redirect(reverse("我的账户") + "#签到")


def 签到窗口(用户, 天数=None):
    """给模板用：最近 30 天的签到情况，画成格子。"""
    from datetime import timedelta

    from .models import 签到

    今天 = date.today()
    起 = 今天 - timedelta(days=29)
    签过的 = set()
    if 用户 and 用户.is_authenticated:
        签过的 = set(
            签到.objects.filter(用户=用户, 日期__gte=起, 日期__lte=今天)
            .values_list("日期", flat=True)
        )
    return [
        {
            "日期": 起 + timedelta(days=序),
            "签了": (起 + timedelta(days=序)) in 签过的,
            "是今天": (起 + timedelta(days=序)) == 今天,
        }
        for 序 in range(30)
    ]


# ================================================================ 我的账户
def 我的账户(请求):
    """访客登录后看到的地方：自己的留言、点过的赞、改密码。

    站长也会看到这里（比如从留言区点进来），页面上多一个「去写作后台」的入口。
    """
    if not 请求.user.is_authenticated:
        return redirect(reverse("登录") + "?下一步=" + reverse("我的账户"))

    改了密码 = False
    if 请求.method == "POST":
        旧 = 请求.POST.get("旧密码") or ""
        新 = 请求.POST.get("新密码") or ""
        再 = 请求.POST.get("再输一次") or ""
        if not 请求.user.check_password(旧):
            messages.error(请求, "旧密码不对")
        elif len(新) < 8:
            messages.error(请求, "新密码至少 8 位")
        elif 新 != 再:
            messages.error(请求, "两次输入不一样")
        else:
            请求.user.set_password(新)
            请求.user.save()
            # 改完密码当前会话会失效，得重新登一次，不然刷新就被踢出去
            登录(请求, 请求.user)
            messages.success(请求, "密码改好了")
            改了密码 = True
        if not 改了密码:
            return redirect(reverse("我的账户"))

    我的留言 = (
        留言.objects.filter(作者=请求.user).select_related("文章").order_by("-创建时间")
    )
    我的点赞 = (
        点赞.objects.filter(用户=请求.user).select_related("文章", "文章__分类").order_by("-时间")
    )
    from .models import 签到, 签到天数, 取用户等级

    今天 = date.today()
    等级 = 取用户等级(请求.user)
    数据 = {
        "我的留言": 我的留言,
        "我的点赞": 我的点赞,
        "留言数": 我的留言.count(),
        "点赞数": 我的点赞.count(),
        "待审数": 我的留言.filter(已通过=False).count(),
        "标题": "我的账户",
        "签到天数": 签到天数(请求.user),
        "今天签了": 签到.objects.filter(用户=请求.user, 日期=今天).exists(),
        "签到格": 签到窗口(请求.user),
        "用户等级": 等级,
    }
    return render(请求, "我的账户.html", _补通用(请求, dict(数据, 栏目="我的账户")))


# ================================================================ 点赞
@require_POST
def 点赞按钮(请求, 别名):
    """点一下赞，再点一下取消。只收 AJAX（返回 JSON），不做整页刷新。

    并发连点靠数据库的「一人一篇只赞一次」约束兜底
    （get_or_create 在 Competition 时会抛 IntegrityError，这里接住当已赞处理）。
    """
    if not 请求.user.is_authenticated:
        return JsonResponse(
            {"ok": False, "未登录": True, "去": reverse("登录")},
            status=401,
        )

    # 只能给「自己看得到」的文章点赞（2026-11-25）。
    # 原来只卡 已发布=True，于是拼个地址就能给别人的「仅自己」文章刷赞 ——
    # 而点赞数会显示在那篇文章上，等于绕过可见范围。
    对象 = get_object_or_404(文章, 别名=别名)
    if not 对象.能看吗(请求.user):
        return JsonResponse({"ok": False, "说": "这篇文章你看不到"}, status=403)
    已有 = 点赞.objects.filter(文章=对象, 用户=请求.user).first()
    if 已有:
        已有.delete()
        已赞 = False
    else:
        try:
            点赞.objects.create(文章=对象, 用户=请求.user)
        except IntegrityError:
            pass  # 同时点了两下，另一条已经建好，当作已赞
        已赞 = True

    return JsonResponse({"ok": True, "已赞": 已赞, "赞数": 对象.点赞集.count()})


# ================================================================ 网站空间：装进袋子
# 两个接口，给 静态/脚本/空间.js 用：
#   GET  /空间/已装/     —— 这个账号装了哪些（没登录就返回空表，前端继续用 localStorage）
#   POST /空间/装了/     —— 装上 / 卸下（没登录返回 401，前端只存本地）
#
# 为什么需要 GET：登录以后要把「本机 localStorage 里那些」和「账号里的」合并。
#   前端拿账号的表跟本地的比，本地多出来的逐个 POST 上来。
#   反过来（账号有、本地没有）直接补进本地列表就行，不用发请求。
#
# 为什么按「应用键」存、不建外键：应用定义在 空间应用 表里，
#   但安装记录只存键字符串 —— 下架、删应用都不牵连安装记录，
#   重新上架时老用户装过的自动回来。


def 合法应用键(键):
    """只接受清单里真有且上架的键，挡掉乱塞的字符串（最多 40 字，和模型的字段一样长）。

    下架的应用不认「装」（彻底式下架：不能再装）；「卸」在视图里不经过这里。
    """
    from .models import 空间应用

    if not isinstance(键, str) or not 键 or len(键) > 40:
        return None
    if 空间应用.objects.filter(键=键, 上架=True).exists():
        return 键
    return None


def 空间已装(请求):
    """这个账号装了哪些应用。没登录返回空表（前端会退回 localStorage）。"""
    from .models import 空间安装

    if not 请求.user.is_authenticated:
        return JsonResponse({"ok": True, "登录": False, "已装": []})

    已装 = list(
        空间安装.objects.filter(用户=请求.user).values_list("应用键", flat=True)
    )
    return JsonResponse({"ok": True, "登录": True, "已装": 已装})


@require_POST
def 空间装了(请求):
    """装上 / 卸下。

    参数：键（应用键）、动作 = 装 / 卸
    并发连点靠数据库的「一人装一个应用一次」约束兜底（IntegrityError 当已装处理）。
    """
    from .models import 空间安装

    if not 请求.user.is_authenticated:
        return JsonResponse(
            {"ok": False, "未登录": True, "去": reverse("登录")}, status=401
        )

    动作 = 请求.POST.get("动作") or "装"
    原键 = (请求.POST.get("键") or "").strip()

    if 动作 == "卸":
        # 卸不要求应用还在架上：下架后用户清本地记录时也要能删掉账号那份。
        # 只做长度/类型校验，不查清单。
        if not 原键 or len(原键) > 40:
            return JsonResponse({"ok": False, "错": "没有这个应用"}, status=400)
        空间安装.objects.filter(用户=请求.user, 应用键=原键).delete()
        return JsonResponse({"ok": True, "装上": False, "键": 原键})

    键 = 合法应用键(原键)
    if not 键:
        return JsonResponse({"ok": False, "错": "没有这个应用（可能已下架）"}, status=400)

    try:
        空间安装.objects.get_or_create(用户=请求.user, 应用键=键)
    except IntegrityError:
        pass  # 同时来了两下，另一条已经建好，当作已装

    return JsonResponse({"ok": True, "装上": True, "键": 键})
