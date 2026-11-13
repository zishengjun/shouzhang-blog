# -*- coding: utf-8 -*-
"""后台用到的公共小工具：Markdown 渲染、摘要、浏览量、图片处理。"""
import re

import markdown as markdown库
from pygments.formatters import HtmlFormatter

# Markdown 插件：代码块高亮、表格、脚注、目录锚点
扩展 = [
    "fenced_code",
    "codehilite",
    "tables",
    "toc",
    "nl2br",
    "sane_lists",
]

扩展配置 = {
    "codehilite": {
        "css_class": "代码块",
        "guess_lang": False,
        "linenums": False,
    },
    "toc": {"permalink": False},
}


def 渲染(正文):
    """把 Markdown 转成 HTML。空内容返回空串。"""
    if not 正文:
        return ""
    网页 = markdown库.Markdown(extensions=扩展, extension_configs=扩展配置)
    return 网页.convert(正文)


_代码配色 = None


def 代码高亮样式():
    """给模板用的 Pygments 配色。生成一次就缓存住，不必每个请求都算。"""
    global _代码配色
    if _代码配色 is None:
        _代码配色 = HtmlFormatter(style="monokai").get_style_defs(".代码块")
    return _代码配色


标签清理 = re.compile(r"<[^>]+>")
多余空白 = re.compile(r"\s+")


def 做摘要(正文, 长度=120):
    """从 Markdown 正文里抠出一段纯文字摘要。

    为什么不用 markdown 渲染后再剥标签：那样会把代码块的内容也带进来，
    列表页上会显示一堆代码符号，很脏。所以先按原文剥。
    """
    if not 正文:
        return ""
    文字 = 正文
    # 去掉代码块
    文字 = re.sub(r"```.*?```", " ", 文字, flags=re.S)
    # 去掉行内代码反引号
    文字 = 文字.replace("`", "")
    # 去掉图片和链接，只留文字
    文字 = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", 文字)
    文字 = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", 文字)
    # 去掉标题井号和列表符号
    文字 = re.sub(r"^[#>\-\*\s]+", "", 文字, flags=re.M)
    # 去掉粗体/斜体/删除线的标记符号（**粗体** / *斜体* / ~~删除~~）
    文字 = re.sub(r"\*\*\*(.+?)\*\*\*", r"\1", 文字, flags=re.S)
    文字 = re.sub(r"\*\*(.+?)\*\*", r"\1", 文字, flags=re.S)
    文字 = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"\1", 文字, flags=re.S)
    文字 = re.sub(r"~~(.+?)~~", r"\1", 文字, flags=re.S)
    文字 = re.sub(r"__(.+?)__", r"\1", 文字, flags=re.S)
    # 去掉水平分割线
    文字 = re.sub(r"^\s*[-*_]{3,}\s*$", " ", 文字, flags=re.M)
    # 去掉 HTML 标签
    文字 = 标签清理.sub(" ", 文字)
    文字 = 多余空白.sub(" ", 文字).strip()
    if len(文字) > 长度:
        文字 = 文字[:长度].rstrip() + "…"
    return 文字


def 读时(正文):
    """大概几分钟读完（中文按每分钟 400 字算）。"""
    if not 正文:
        return 1
    字数 = len(re.sub(r"\s", "", 正文))
    return max(1, round(字数 / 400))
