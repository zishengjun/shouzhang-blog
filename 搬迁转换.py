# -*- coding: utf-8 -*-
"""HTML → Markdown 的转换层（用 bs4 + markdownify，不用手写正则）。

为什么重写：
    第一版我自己用正则把 HTML 拆成 Markdown，结果出了四个真问题：
      1. <p> 里的 <br> 全被压成空格 —— 原文分段变成一坨
      2. 列表项里的嵌套 <ul> 被拍平，缩进层级丢了
      3. 引用块里嵌套的 <ol>/<p> 变成空块（页面上一条空的蓝条）
      4. <joe-bilibili> 被转成纯文本链接，不是播放器
    这些都是「HTML 结构问题」，正则天生不擅长。用 DOM 解析 + markdownify
    这类工具是正解：它按树结构遍历，嵌套层级天然正确。

分工：
    bs4 负责「HTML 特有的、Markdown 表达不了的」部分（自定义标签、嵌入文档）
    markdownify 负责「HTML → Markdown 的常规映射」
"""
import re

import markdownify
from bs4 import BeautifulSoup

# 乔主题的自定义标签不在 HTML 规范里，bs4 会把它们当未知元素保留下来，
# 所以可以放心在解析后按标签名处理。

def 翻译自定义标签(汤):
    """把 <joe-music> 之类换成新站能懂的东西。

    关键：<joe-bilibili> 必须翻译成 @[bilibili](BVxx) 指令，
    而不是一句「B 站视频：链接」的纯文本 —— 后者在前台只是行字，不会出播放器。
    """
    for 标 in 汤.find_all("joe-bilibili"):
        bvid = (标.get("bvid") or "").strip()
        if not bvid:
            标.decompose()
            continue
        新 = 汤.new_string("@[bilibili](%s)" % bvid)
        标.replace_with(新)

    for 标 in 汤.find_all("joe-music"):
        歌曲 = (标.get("id") or "").strip()
        占位 = 汤.new_string(
            "@[网易云](%s)" % 歌曲 if 歌曲.isdigit() else "🎵（原站内嵌音乐）"
        )
        标.replace_with(占位)

    for 标 in 汤.find_all("joe-mtitle"):
        文字 = (标.get("title") or "").strip()
        新 = 汤.new_tag("h3")
        新.string = 文字
        标.replace_with(新)

    for 标 in 汤.find_all("joe-dotted"):
        标.replace_with(汤.new_tag("hr"))

    # 其余没认出来的 joe-* 一律拆掉，只留里面的文字
    for 标 in 汤.find_all(re.compile(r"^joe-")):
        标.unwrap()
    return 汤


def 抽走嵌入文档(汤):
    """把粘进正文的整段 <!DOCTYPE html>…</html> 提出来。

    文章 4「ajax图书管理系统」把两整段独立网页粘进了正文。它们会被 HTML 解析器
    拆成 head/body 散件，混进正文里变成乱码。这里只能在解析前用文本方式切开 ——
    一旦进了 DOM 就分不清哪部分是「文章正文」哪部分是「贴进来的网页」。
    """
    片段们 = []

    def 换掉(命中):
        片段们.append(命中.group(0))
        return "\n\n※嵌入文档%d※\n\n" % len(片段们)

    return 片段们, 换掉


def 转换(正文HTML, 图映射):
    """主编剧：HTML → Markdown。

    图映射是 {原图片地址: 新相对路径}，下载失败的图不在里面。
    """
    # ---- 1. 先把整段嵌入网页挖出来（必须在解析前做，见 抽走嵌入文档 的注释）
    嵌入们 = []

    def 存嵌入(命中):
        嵌入们.append(命中.group(0))
        return "\n\nEMBEDDOC%dPLACEHOLDER\n\n" % (len(嵌入们) - 1)

    正文HTML = re.sub(r"<!DOCTYPE html>.*?</html>", 存嵌入, 正文HTML, flags=re.S | re.I)

    # ---- 2. 交给 DOM 解析
    汤 = BeautifulSoup(正文HTML, "lxml")

    # ---- 3. 自定义标签
    翻译自定义标签(汤)

    # ---- 4. 图片：先换成占位文字，等 markdownify 跑完再还原
    #    为什么不直接改 src：markdownify 会用 alt 或 src 生成 ![alt](src)，
    #    但我们的目标路径需要 上传/ 前缀，且下载失败的图要变成提示，改 src 表达不了。
    图们 = []
    for 标 in 汤.find_all("img"):
        原 = (标.get("src") or "").strip()
        说明 = (标.get("alt") or 标.get("title") or "").strip()
        新 = 图映射.get(原)
        if 新:
            占位 = "IMGPLACEHOLDER%d" % len(图们)
            图们.append("![%s](上传/%s)" % (说明, 新))
        else:
            占位 = "IMGPLACEHOLDER%d" % len(图们)
            图们.append("> [图片下载失败，原图：%s]" % 原)
        标.replace_with(汤.new_string("\n\n" + 占位 + "\n\n"))

    # ---- 5. 表格：markdownify 自己能转表格，但它对没有 thead 的表格会转错。
    #    先把第一行补成 thead，保证输出是合法 Markdown 表格。
    for 表 in 汤.find_all("table"):
        if 表.find("thead"):
            continue
        首行 = 表.find("tr")
        if not 首行 or not 首行.find_all(["td", "th"]):
            continue
        if 首行.find("th"):
            continue
        # 首行全是 td：把它连同所有行一起包进 thead/tbody
        新头 = 汤.new_tag("thead")
        新身 = 汤.new_tag("tbody")
        行们 = 表.find_all("tr", recursive=False) or 表.find_all("tr")
        if not 行们:
            continue
        行们[0].extract()
        for 格 in 行们[0].find_all("td"):
            格.name = "th"
        新头.append(行们[0])
        for 行 in 行们[1:]:
            行.extract()
            新身.append(行)
        表.clear()
        表.append(新头)
        表.append(新身)

    # ---- 6. markdownify 主力转换
    Markdown = markdownify.markdownify(
        str(汤),
        heading_style="ATX",  # # 号标题，不用下划线式
        bullets="-",
        strong_em_symbol="*",
        escape_underscores=False,  # 中文里下划线很常见，别乱转义
        escape_asterisks=False,
        wrap=False,  # 不强制换行，交给渲染器
        # <br> 怎么表达。这里用 'spaces'（行尾两个空格）：
        #   · 站点用的 markdown 扩展里有 nl2br，它把「单个换行」就渲染成 <br>，
        #     所以其实只要把 <br> 变成普通换行就够
        #   · 'backslash' 会把 \ 留在正文里（nl2br 不认它那种转义），页面上能看到反斜杠
        newline_style="spaces",
        table_infer_header=True,  # 表格首行当表头（旧站的表格都没有 thead）
    )
    # 行尾那两个空格在 nl2br 下是多余的，去掉省得干扰
    Markdown = re.sub(r"[ \t]+$", "", Markdown, flags=re.M)

    # ---- 7. 还原图片占位
    def 还原图(命中):
        序 = int(命中.group(1))
        return 图们[序] if 序 < len(图们) else ""

    Markdown = re.sub(r"IMGPLACEHOLDER(\d+)", 还原图, Markdown)

    # ---- 8. 还原嵌入网页
    def 还原嵌入(命中):
        序 = int(命中.group(1))
        return 嵌入们[序] if 序 < len(嵌入们) else ""

    Markdown = re.sub(r"EMBEDDOC(\d+)PLACEHOLDER", 还原嵌入, Markdown)

    # ---- 9. MkDocs 风格 :::警告 块
    def 提示块(命中):
        种类 = (命中.group(1) or "").strip()
        内容 = 命中.group(2).strip()
        标签 = {
            "警告": "⚠️ 警告",
            "注意": "⚠️ 注意",
            "提示": "💡 提示",
            "信息": "ℹ️ 信息",
        }.get(种类, "📌 " + (种类 or "说明"))
        行们 = ["> **" + 标签 + "**"]
        for 行 in 内容.splitlines():
            行们.append("> " + 行 if 行.strip() else ">")
        return "\n\n" + "\n".join(行们) + "\n\n"

    Markdown = re.sub(r"^:::(\S*)[ \t]*$\n?(.*?)^:::[ \t]*$", 提示块, Markdown, flags=re.S | re.M)
    # 清掉落单的闭合标记
    Markdown = re.sub(r"^:::[ \t]*$\n?", "", Markdown, flags=re.M)

    # ---- 10. 收尾
    Markdown = Markdown.replace("\u00a0", " ")  # 不换行空格
    Markdown = re.sub(r"[ \t]+\n", "\n", Markdown)
    Markdown = re.sub(r"\n{3,}", "\n\n", Markdown)
    return Markdown.strip()
