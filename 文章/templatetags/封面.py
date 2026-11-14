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
