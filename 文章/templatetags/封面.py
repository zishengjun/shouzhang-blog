# -*- coding: utf-8 -*-
"""模板标签：给没配图的文章生成「程序化封面」。

为什么需要：
    17 篇里 11 篇没有封面图。列表页上这些卡片就是一块白 ——
    再多排版技巧也救不回「简陋」的观感。
    与其等素材，不如按标题算出一张专属的抽象图形：
    同一个标题永远得到同一张图，不同标题之间颜色和几何都不同。

做法：
    1. 把标题丢进 md5，得到稳定的「种子」
    2. 用种子在这个色板里挑两种颜色 + 一种构图
    3. 返回一段内联 SVG（不占带宽、不需要下载、任意分辨率都清晰）

为什么用 SVG 而不是 canvas/Pillow 生成 PNG：
    SVG 是文本，直接塞进 HTML 就行，既不落磁盘也不占请求；
    缩放、深色模式都天然适配。
"""
import hashlib

from django import template
from django.utils.safestring import mark_safe

register = template.Library()

# 色板：冷色打底 + 暖色点睛，和站点的「雾蓝 + 晨曦」保持同一家族
# 注意：第一版颜色太淡（#a8c8e8 那种），铺在 300px 高的头条图上几乎看不见，
# 整块就是一片浅蓝。所以这里换成饱和度更高的组合。
色板 = [
    ("#4a7fb5", "#7fa9d6", "#ff8f5e"),  # 深雾蓝 → 晨曦
    ("#3f6f9e", "#6f9ecb", "#ff9d6c"),
    ("#5577a8", "#8aa8cf", "#ffa87a"),
    ("#4b7ca8", "#7ba9c4", "#ff9566"),
    ("#46688f", "#7d9fc4", "#f9a26b"),
    ("#52809c", "#87b0c4", "#ff9e79"),
]


def _种子(文字):
    """稳定种子：同一个标题永远同一张图。"""
    原 = hashlib.md5((文字 or "无题").encode("utf-8")).hexdigest()
    return int(原[:8], 16)


def _构图(种子, 主, 次, 亮):
    """三种构图轮着用，靠种子决定用哪一种。

    设计要点：颜色要够浓、几何要有明确的形状。
    第一版做太淡，铺在 300px 高的头条图上几乎看不见（实测一片浅蓝），
    所以这里把透明度提上来，并加一层深色渐变保证和白色文字有对比。
    """
    选 = 种子 % 3

    if 选 == 0:
        # 大日 + 地平线：层叠的圆弧像日出
        return """
  <circle cx="76%" cy="30%" r="150" fill="{亮}" opacity=".72"/>
  <circle cx="76%" cy="30%" r="150" fill="none" stroke="#ffffff" stroke-width="2" opacity=".34"/>
  <circle cx="76%" cy="30%" r="96" fill="#ffffff" opacity=".26"/>
  <path d="M0 148 Q 130 96 268 148 T 480 148 L480 210 L0 210 Z" fill="#ffffff" opacity=".18"/>
  <path d="M0 168 Q 150 124 300 168 T 480 168 L480 210 L0 210 Z" fill="#ffffff" opacity=".12"/>
""".format(亮=亮, 次=次)

    if 选 == 1:
        # 斜切色块：像书页/纸张的翻角
        return """
  <path d="M268 0 L480 0 L480 210 L196 210 Z" fill="{亮}" opacity=".62"/>
  <path d="M340 0 L480 0 L480 132 Z" fill="#ffffff" opacity=".3"/>
  <circle cx="30%" cy="78%" r="102" fill="#ffffff" opacity=".16"/>
  <circle cx="30%" cy="78%" r="102" fill="none" stroke="#ffffff" stroke-width="2" opacity=".28"/>
""".format(亮=亮)

    # 同心波纹：像扩散的水纹
    return """
  <circle cx="20%" cy="88%" r="176" fill="none" stroke="#ffffff" stroke-width="30" opacity=".16"/>
  <circle cx="20%" cy="88%" r="118" fill="none" stroke="{亮}" stroke-width="22" opacity=".5"/>
  <circle cx="20%" cy="88%" r="62" fill="{亮}" opacity=".42"/>
  <circle cx="84%" cy="20%" r="86" fill="#ffffff" opacity=".2"/>
""".format(亮=亮)


@register.simple_tag
def 程序封面(标题, 宽=480, 高=200):
    """返回一张按标题生成的 SVG 封面（内联，无需外链）。"""
    种子 = _种子(标题)
    主, 次, 亮 = 色板[种子 % len(色板)]
    图形 = _构图(种子, 主, 次, 亮)

    # 别把标题文字画进图里 —— 卡片上已经有标题了，图里再写一遍会重复
    # 也不再压深色渐变：头条卡自己用 .头条罩 做遮罩，
    # 两边都压会把图糊掉（踩过）。
    svg = (
        '<svg class="程序封面" viewBox="0 0 {宽} {高}" '
        'preserveAspectRatio="xMidYMid slice" '
        'xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        "<defs>"
        '<linearGradient id="g{t}" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="{主}"/>'
        '<stop offset="100%" stop-color="{次}"/>'
        "</linearGradient>"
        "</defs>"
        '<rect width="{宽}" height="{高}" fill="url(#g{t})"/>'
        "{图形}"
        "</svg>"
    ).format(宽=宽, 高=高, 主=主, 次=次, t=种子 % 99991, 图形=图形)

    return mark_safe(svg)


@register.simple_tag
def 封面色(标题):
    """只要主色，给卡片描边/标签用，保证和封面配套。"""
    return 色板[_种子(标题) % len(色板)][0]


@register.filter
def 序号色(序号):
    """按序号取一个颜色，用于列表里的编号装饰。"""
    return 色板[序号 % len(色板)][0]


@register.filter
def 首字(篇):
    """没配图的文章，在田字格里写一个字：标题里第一个汉字。

    标题以《、“、英文开头的（node.js、《原神》…）跳过符号和字母找汉字；
    一个汉字都没有就借分类名的第一个字，再没有就写「记」。
    """
    for 文字 in (getattr(篇, "标题", ""), getattr(getattr(篇, "分类", None), "名字", "")):
        for 字 in 文字 or "":
            if "\u4e00" <= 字 <= "\u9fff":
                return 字
    return "记"


# 分类 → 一个符号。用于「没配图」的剪报：贴一枚分类书签，
# 比写「标题的第一个字」有信息量（那个字读者看标题也能看到）。
_类图标 = {
    "html-css": "◧",
    "javascript": "❖",
    "工程化": "⚙",
    "vue3": "◈",
    "react-next": "◎",
    "typescript": "◐",
    "python": "◍",
    "django": "✿",
    "fastapi": "⚡",
    "nodejs": "⬢",
    "redis-celery": "◉",
    "linux-ssh": "⌘",
    "nginx": "⇄",
    "docker": "⬡",
    "ci-cd": "♾",
    "接口联调": "⇋",
    "git": "⑂",
    "构建工具": "⚒",
    "生活": "❀",
    "韵律之拾": "♪",
    "初学者指南": "✎",
}


@register.filter
def 类图标(类):
    """分类 → 一个符号（给无图剪报的书签用）。认不出就给一个通用符号。"""
    别名 = getattr(类, "别名", "") or ""
    return _类图标.get(别名, "❏")


@register.filter
def 顶级名(类):
    """分类的顶级名字。已经是顶级就返回自己。

    剪报里「写了一篇长文」那行显示一级（学习 / 生活），
    卡片书签显示本级（前端工程化 / TypeScript），两处不重复。
    """
    return getattr(_顶级(类), "名字", "") if 类 is not None else ""


@register.filter
def 顶级别名(类):
    """分类的顶级别名 —— 让「学习 / 生活」那个链接跳到整个大类，而不是子类。"""
    return getattr(_顶级(类), "别名", "") if 类 is not None else ""


def _顶级(类):
    当前 = 类
    防死循环 = 0
    while 当前 is not None and getattr(当前, "上级", None) is not None and 防死循环 < 10:
        当前 = 当前.上级
        防死循环 += 1
    return 当前


@register.filter
def 时长(秒数):
    """把秒数写成「1 小时 23 分」/「45 分钟」这种，给歌单档案用。

    为什么不直接 mm:ss：一整个歌单加起来是几小时，写成 83:21 谁也读不出来。
    单首歌的时长走 歌曲.时长显示()（那个保持 4:32，列表里要对齐好认）。
    """
    try:
        总 = int(秒数 or 0)
    except (TypeError, ValueError):
        return "—"
    if 总 <= 0:
        return "—"
    时, 余 = divmod(总, 3600)
    分 = 余 // 60
    if 时:
        return "%d 小时 %d 分" % (时, 分)
    if 分:
        return "%d 分钟" % 分
    return "%d 秒" % 总
