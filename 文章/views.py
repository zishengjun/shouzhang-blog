# -*- coding: utf-8 -*-
"""前台页面视图。所有页面都套同一个 基页.html（左侧栏 + 主区）。"""
import re

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from .models import 分类, 友链, 推荐视频, 歌曲, 留言, 文章, 标签


# ================================================================ 网站空间的应用清单
# 加一个应用只改这张表：模板拿 应用们 渲染桌面图标和商店卡片。
#   键   —— 唯一标识，也是 localStorage 里「已安装」记的名字，不要随便改
#   名   —— 窗口标题和图标下面的字
#   符号 —— 图标里画的那个字，没有图片素材时先用它
#   色   —— 图标底色
#   宽高 —— 窗口默认尺寸
#   地址 —— 应用本体，写「静态/」下面的相对路径，视图里用 static() 拼出带前缀的地址；
#           空串表示还没做（别写死 /静态/…，/zisheng 入口下会跳出前缀 404）
#   说明 —— 商店卡片上的介绍
#   自带 —— True 表示不用安装，桌面默认就有
空间应用表 = [
    {
        "键": "商店",
        "名": "空间商店",
        "符号": "店",
        "色": "#cf4f39",
        "宽": 720,
        "高": 520,
        "地址": "",
        "说明": "装点小东西进来。",
        "自带": True,
    },
    {
        "键": "贪吃蛇",
        "名": "贪吃蛇",
        "符号": "蛇",
        "色": "#4a7fb5",
        "宽": 520,
        "高": 560,
        "地址": "空间/贪吃蛇.html",
        "说明": "键盘方向键玩，吃到就变长。",
        "自带": True,
    },
    {
        "键": "留言板",
        "名": "留言板",
        "符号": "言",
        "色": "#f1c96b",
        "宽": 640,
        "高": 560,
        "地址": "",
        "说明": "想说的话写在这里。还没做完。",
        "自带": False,
    },
    {
        "键": "照片墙",
        "名": "照片墙",
        "符号": "照",
        "色": "#bfe3d6",
        "宽": 760,
        "高": 560,
        "地址": "",
        "说明": "贴一些照片。还没做完。",
        "自带": False,
    },
]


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


def 整理分类树(分类们):
    """把平铺的分类（已 annotate 直属篇数 .数）挂成一棵树。

    每个节点补三样：.层（0 = 顶级）、.子们（有文章的下级）、.总数（含下级）。
    主页之前只按「直属篇数」平铺索引贴：「学习」自己没有直属文章就整个消失了，
    它下面的「考研单词」反而被拎到顶层 —— 二级菜单就是这么丢的。
    """
    按上级 = {}
    for 类 in 分类们:
        按上级.setdefault(类.上级_id, []).append(类)

    def 挂(类, 层):
        类.层 = 层
        下级 = 按上级.get(类.pk, []) if 层 < 6 else []   # 层数上限防数据成环
        类.子们 = [子 for 子 in 下级 if 挂(子, 层 + 1)]
        类.总数 = (类.数 or 0) + sum(子.总数 for 子 in 类.子们)
        return 类.总数 > 0

    return [类 for 类 in 按上级.get(None, []) if 挂(类, 0)]


def 摊平分类树(树):
    """深度优先摊平：父在前、子紧跟，目录卡按 .层 缩进。

    同时给每个节点标上 .有下级：目录卡靠它决定这一行前面要不要放折叠三角。
    （.子们 是整理分类树() 时挂上去的）
    """
    结果 = []
    for 类 in 树:
        结果.append(类)
        结果.extend(摊平分类树(类.子们))
    return 结果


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

    分类们 = list(
        分类.objects.annotate(数=Count("文章集", filter=Q(文章集__已发布=True))).order_by("排序", "id")
    )
    分类树 = 整理分类树(分类们)

    return {
        "全站文章数": 已发布.count(),
        "全站评论数": 留言.objects.filter(已通过=True).count(),
        "建站日期": 建站,
        "建站天数": (今天 - 建站).days,
        "全站字数": 全站字数,
        "最后更新": 最晚,
        "分类们": 分类们,
        # 索引贴只放顶级，二级以下在「子索引」和下拉里；目录卡按树缩进摊平
        "分类树": 分类树,
        "目录行们": 摊平分类树(分类树),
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
                "版式": "",
            }
        )
    return 结果


# 拍立得墙一行 3 格。一直「三张竖的」排下去，往下翻就很单调，所以穿插两种横版：
#   宽：一张横版占两格 + 一张竖的（左右交替，像手帐里错落贴的）
#   通栏：一张横版占满一行
# 按固定节奏排（不随机），并且每一行正好 3 格，组尾不留空洞。
拍立得行式 = ["宽", "三", "三", "宽", "三", "三"]


def _排行(张数):
    """返回每张拍立得的版式：'' / '横版' / '横版 反' / '通栏'。"""
    版式们 = []
    剩 = 张数
    宽在左 = True
    序 = 0

    def 放(式):
        nonlocal 剩, 宽在左
        if 式 == "三":
            版式们.extend([""] * 3)
            剩 -= 3
        elif 式 == "通栏":
            版式们.append("通栏")
            剩 -= 1
        else:
            版式们.extend(["横版", ""] if 宽在左 else ["", "横版 反"])
            宽在左 = not 宽在左
            剩 -= 2

    while 剩 > 0:
        if 剩 == 1:
            放("通栏")
        elif 剩 == 2:
            放("宽")
        elif 剩 == 3:
            放("三")
        elif 剩 == 4:
            放("三")
            放("通栏")
        else:
            放(拍立得行式[序 % len(拍立得行式)])
            序 += 1
    return 版式们


def 排拍立得墙(拍立得们, 年份计数=None, 分年=True):
    """把一页拍立得按年份切成几段，每段前面贴一张年份签，段内按 _排行 错落排。

    分段只看「相邻两张年份变没变」：置顶的老文章插在前面也不会乱。
    返回 [{"年": 2025, "全年": 5, "张们": [...]}]；不分年时只有一段，年是 None。
    """
    全年 = dict(年份计数 or [])
    段们 = []
    for 张 in 拍立得们:
        年 = 张["篇"].发布时间.year if 分年 else None
        if not 段们 or 段们[-1]["年"] != 年:
            段们.append({"年": 年, "全年": 全年.get(年, 0), "张们": []})
        段们[-1]["张们"].append(张)
    for 段 in 段们:
        for 张, 版式 in zip(段["张们"], _排行(len(段["张们"]))):
            张["版式"] = 版式
    return 段们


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


def 页码们(页对象, 拼串, 两边=1):
    """翻页条上的页码按钮：1 … 4 5 [6] 7 … 12。

    「缺页面跳转」是用户提的：原来只有「往前翻 / 往后翻」，想去第 5 页得点四下。
    拼串 是「页码 -> 地址」的函数，列表页要保留 ?类= ?签= 这些筛选条件，
    分类页和动态页直接 ?页=N，所以交给调用方决定怎么拼。

    返回 [{号, 当前, 串}]；号为 None 的那项是省略号。
    """
    总页 = 页对象.paginator.num_pages
    当前 = 页对象.number
    # 当前页左右各留「两边」页，再加上首尾两页，中间断开的地方补省略号
    要的 = [号 for 号 in range(1, 总页 + 1) if 号 in (1, 总页) or abs(号 - 当前) <= 两边]

    结果 = []
    上一个 = None
    for 号 in 要的:
        if 上一个 is not None and 号 - 上一个 > 1:
            结果.append({"号": None, "当前": False, "串": ""})
        结果.append({"号": 号, "当前": 号 == 当前, "串": 拼串(号)})
        上一个 = 号
    return 结果


def 跳转字段们(参数们):
    """「跳到第几页」那个小表单要带的隐藏输入：把当前筛选条件原样带过去。

    为什么不直接把参数拼进 action 网址：action 里已经有查询串时，
    表单提交会把原来的查询串整个丢掉（浏览器只保留 action 里问号前的部分）。
    所以统一用隐藏 input，提交后就是 ?类=x&签=y&页=N。
    """
    return [{"名": 键, "值": 值} for 键, 值 in 参数们.items() if 值]


def 跳页提示(请求, 页对象, 分页):
    """用户输入超出范围的页码时给一句话。

    Django 的 get_page() 对越界页码会静悄悄落到最后一页、对非数字落到第一页。
    用户看到的是「跳了但好像没跳到 100」，所以明说一句。
    """
    要的 = (请求.GET.get("页") or "").strip()
    if not 要的:
        return ""
    if not 要的.isdigit() or int(要的) < 1 or int(要的) > 分页.num_pages:
        return "一共只有 %d 页，给你放到第 %d 页了。" % (分页.num_pages, 页对象.number)
    return ""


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
        # 点父分类时把子孙分类的文章一起带上 ——「学习」本身没有直属文章，只筛直属就是一页空白
        qs = qs.filter(分类__in=[类.pk for 类 in 当前分类.子孙们()])
    if 当前标签:
        qs = qs.filter(标签=当前标签)
    if 年份:
        qs = qs.filter(发布时间__year=int(年份))

    分页 = Paginator(qs, 主页每页篇数)
    页对象 = 分页.get_page(请求.GET.get("页"))
    在筛选 = bool(关键词 or 当前分类 or 当前标签 or 年份)

    # 「跳到第 100 页」但总共只有 2 页时，Django 会静悄悄落到最后一页。
    # 用户看到的是第 2 页，容易以为跳转没生效 —— 记一句提示，模板上显示出来。
    提示跳页 = 跳页提示(请求, 页对象, 分页)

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

    侧栏 = 右侧栏数据()
    年份计数 = _按年计数()
    分类链, 子索引们 = _分类定位(侧栏["分类树"], 当前分类)
    拍立得们 = 贴拍立得(列表, 起始序号)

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
            "拍立得们": 拍立得们,
            # 按年切段 + 错落排版；只按年份筛选时就一段，不用再贴年份签
            "墙段们": 排拍立得墙(拍立得们, 年份计数, 分年=not 年份),
            # 当前分类从顶级到自己的一串节点：顶级索引贴靠它点亮，面包屑也用它
            "分类链": 分类链,
            "当前顶级编号": 分类链[0].pk if 分类链 else None,
            # 二级 / 三级索引：链上每个有下级的节点各出一行
            "子索引们": 子索引们,
            "当前有下级": bool(分类链 and 分类链[-1].子们),
            "上页串": 拼查询串(当前参数, 页=页对象.previous_page_number()) if 页对象.has_previous() else "",
            "下页串": 拼查询串(当前参数, 页=页对象.next_page_number()) if 页对象.has_next() else "",
            # 页码按钮：保留当前筛选条件，只换「页」（第 1 页不带参数，地址干净些）
            "页码们": 页码们(页对象, lambda 号: 拼查询串(当前参数, 页=号 if 号 > 1 else "")),
            # 「跳到第几页」小表单：提交时把筛选原样带上
            "跳转字段们": 跳转字段们(当前参数),
            "跳页提示": 提示跳页,
        },
        栏目="主页",
    )
    数据.update(侧栏)
    数据.update(今日手帐抬头())
    数据["倒计时"] = 人生倒计时()
    字数 = 数据["全站字数"]
    数据["字数显示"] = ("%.1f 万" % (字数 / 10000)) if 字数 >= 10000 else ("%d" % 字数)
    数据["年份计数"] = 年份计数
    数据["年份最多"] = max([数 for _, 数 in 年份计数] or [1])
    return render(请求, "列表.html", 数据)


def _分类定位(分类树, 当前分类):
    """在分类树里找到当前分类，返回 (从顶级到它的节点链, 子索引行们)。

    子索引行：链上每个有下级的节点出一行，「选中」是链上它的下一个节点（没有就是 None）。
    当前分类没有文章、不在树里时，两样都是空的，页面退回只有顶级索引贴。
    """
    if not 当前分类:
        return [], []
    按编号 = {类.pk: 类 for 类 in 摊平分类树(分类树)}
    节点 = 按编号.get(当前分类.pk)
    链 = []
    while 节点 is not None and len(链) < 10:
        链.insert(0, 节点)
        节点 = 按编号.get(节点.上级_id)
    行们 = []
    for 序, 节点 in enumerate(链):
        if 节点.子们:
            下一个 = 链[序 + 1] if 序 + 1 < len(链) else None
            行们.append({"上级": 节点, "子们": 节点.子们, "选中编号": 下一个.pk if 下一个 else None})
    return 链, 行们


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
            # 页码按钮。动态页没有其它筛选，换页只用 ?页=N
            "页码们": 页码们(页对象, lambda 号: "?页=%d" % 号 if 号 > 1 else "?"),
            "跳转字段们": [],
            "跳页提示": 跳页提示(请求, 页对象, 分页),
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
            # 拍立得墙：和主页同一套贴法（倾角、胶带色按位置循环，横版错落）
            "拍立得们": 排拍立得墙(贴拍立得(list(页对象.object_list)), 分年=False)[0]["张们"]
            if 页对象.object_list else [],
            # 页码按钮。分类页的筛选就是路径本身，换页只用 ?页=N
            "页码们": 页码们(页对象, lambda 号: "?页=%d" % 号 if 号 > 1 else "?"),
            "跳转字段们": [],
            "跳页提示": 跳页提示(请求, 页对象, 分页),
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
    import 配置 as 本机配置

    # 「关于」不再单独占侧栏一格，挂在首页右下角「与众期待，共同成长！」下面，所以侧栏点亮首页
    数据 = 带通用数据(请求, {}, 栏目="首页")
    数据.update(今日手帐抬头())
    数据["全站文章数"] = 文章.objects.filter(已发布=True).count()
    # 正文和副题在后台「网站设置」里编辑（配置.关于副题 / 关于正文），正文存 Markdown。
    # 这里渲染成 HTML；没填过就落回模板里原来那封信的默认内容。
    数据["关于正文HTML"] = _关于正文HTML()
    数据["关于副题"] = (getattr(本机配置, "关于副题", "") or "").strip()
    return render(请求, "关于.html", 数据)


def _关于正文HTML():
    """把后台存的「关于」正文渲染成 HTML；没存过就返回空串（模板走默认那份）。"""
    import 配置 as 本机配置

    from 站点.工具 import 渲染

    return 渲染((getattr(本机配置, "关于正文", "") or "").strip())


def 安利(请求):
    """侧栏「安利」：上半本是我收藏的网站（按分组装抽屉），下半本是小伙伴的友链。"""
    上架的 = 友链.objects.filter(已上架=True)
    # 按分组装抽屉；抽屉的先后跟着「组里排最前那一个」走（dict 保留插入顺序）
    按组 = {}
    for 站 in 上架的.filter(种类="收藏"):
        按组.setdefault(站.分组 or "随手收藏", []).append(站)
    抽屉们 = [{"名": 名, "站们": 站们} for 名, 站们 in 按组.items()]

    小伙伴们 = list(上架的.filter(种类="友链"))
    for 序, 伙伴 in enumerate(小伙伴们):
        伙伴.倾角 = 拍立得倾角[序 % len(拍立得倾角)]
        伙伴.胶带色 = 胶带色们[序 % len(胶带色们)]

    数据 = 带通用数据(
        请求,
        {
            "抽屉们": 抽屉们,
            "收藏数": sum(len(屉["站们"]) for 屉 in 抽屉们),
            "小伙伴们": 小伙伴们,
            # 交换友链用的「我的名片」：直接给出可以复制的信息。
            # 地址用配置里的正式域名，不用 build_absolute_uri —— 那个会跟着访问入口变
            # （本机看到 127.0.0.1、走 IP 入口看到 /zisheng、frp 后面还拿不到 https）
            "本站地址": _本站正式地址(请求),
        },
        栏目="安利",
    )
    数据.update(今日手帐抬头())
    return render(请求, "安利.html", 数据)


def 友链页(请求):
    """老地址 /友链/：跳到安利页的友链那一块。"""
    return redirect(reverse("安利") + "#友链")


def _本站正式地址(请求):
    import 配置 as 本机配置

    域名 = (getattr(本机配置, "站点域名", "") or "").strip().strip("/")
    if 域名:
        return 域名 if 域名.startswith("http") else "https://%s/" % 域名
    return 请求.build_absolute_uri(reverse("首页"))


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


def 空间(请求):
    """网站空间 = 一只牛皮纸档案袋，袋里插着几张纸，每张纸是一个小应用。

    每个应用都做成独立 HTML（装在 iframe 里），互相不干扰；
    页面只管「点索引签 → 抽出那张纸」这一件事。

    应用定义放在本文件上面的 空间应用表 里 —— 加一个应用只改那张表，
    不用碰模板。
    """
    # 拷一份再改地址：表是模块级常量，直接改会把 static() 的结果叠着拼好几遍
    应用们 = []
    for 原样 in 空间应用表:
        应用 = dict(原样)
        if 应用.get("地址"):
            应用["地址"] = static(应用["地址"])
        应用们.append(应用)

    # 「商店」不是袋里的纸，是一张常驻说明纸，模板单独画，这里先挑出去
    袋里应用 = [应用 for 应用 in 应用们 if 应用.get("自带") and 应用["键"] != "商店"]
    货架应用 = [应用 for 应用 in 应用们 if not 应用.get("自带")]

    # 默认抽哪张：第一个「有地址」的，进来第一眼看到能玩的东西
    首卡键 = ""
    for 应用 in 袋里应用:
        if 应用.get("地址"):
            首卡键 = 应用["键"]
            break

    数据 = 带通用数据(
        请求,
        {
            "应用们": 应用们,
            "袋里应用": 袋里应用,
            "货架应用": 货架应用,
            "首卡键": 首卡键,
        },
        栏目="空间",
    )
    数据.update(今日手帐抬头())
    return render(请求, "空间.html", 数据)


def 商店(请求):
    """老地址 /商店/ 还在，跳到新栏目，避免旧链接 404。"""
    return redirect(reverse("空间"))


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
