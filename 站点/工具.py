# -*- coding: utf-8 -*-
"""后台用到的公共小工具：Markdown 渲染、摘要、浏览量、图片处理。"""
import os
import re

import markdown as markdown库
from markdown.preprocessors import Preprocessor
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


# 媒体内嵌的占位符。Markdown 本身没有视频/音频语法，写作工具栏插入的是
#   @[bilibili](BV1xx)  @[视频](上传/附件/a.mp4)  @[音频](...)  @[网易云](2136278792)
# 这里先把它们替换成占位符，免得被 Markdown 当普通链接处理，
# 渲染完再把占位符换成真正的 HTML。
_媒体式 = re.compile(
    r"@\[(bilibili|视频|音频|网易云)\]\(\s*([^)\s]+)\s*\)", re.IGNORECASE
)


class 媒体预处理(Preprocessor):
    """把 @[种类](值) 换成播放器 HTML。

    注册优先级 24，比 fenced_code(25) 低、比 html_block(20) 高。这个位置是试出来的：
        · 比 fenced_code 高（如 26）：代码块还没被换成占位符，里面的示例会被误渲染
        · 比 html_block 低：换出来的 <div> 会被 html_block 当成已处理过的块，
          原样保留而不是被转义

    换出来的东西用 htmlStash 存，那是 Markdown 官方的「原样输出」口子。
    """

    def run(self, 行们):
        from xml.sax.saxutils import escape

        def 换一行(行):
            # 行内代码里的不碰：把 `...` 里的内容先挖出来
            段们 = re.split(r"(`+[^`]*`+)", 行)
            出 = []
            for 段 in 段们:
                if 段.startswith("`"):
                    出.append(段)
                    continue

                def 换(命中):
                    网页 = _媒体网页(命中.group(1), 命中.group(2))
                    if not 网页:
                        # 写法不对：原样显示成行内代码，别变成可点的坏链接
                        return "`" + escape(命中.group(0)) + "`"
                    return self.md.htmlStash.store(网页)

                出.append(_媒体式.sub(换, 段))
            return "".join(出)

        return [换一行(行) for 行 in 行们]


def _媒体网页(种类, 值):
    """把一条媒体指令变成 HTML。值可能是 BV 号、数字 ID、或 上传/ 下的路径。"""
    from django.utils.html import escape

    种类 = 种类.lower()

    if 种类 == "bilibili":
        # 只认 BV 号，别的一律当没写 —— 免得有人塞个 javascript: 进来
        if not re.fullmatch(r"BV[0-9A-Za-z]{10}", 值):
            return ""
        # 用官方的 iframe 外链播放器，比嵌 player.js 稳
        return (
            '<div class="媒体框 视频框">'
            '<iframe src="//player.bilibili.com/player.html?bvid=%s&autoplay=0" '
            'scrolling="no" frameborder="0" allowfullscreen="true" '
            'loading="lazy"></iframe></div>' % escape(值)
        )

    if 种类 == "网易云":
        if not 值.isdigit():
            return ""
        # 网易云只支持 http 的外链，https 会被拦，所以这里显式写 http
        return (
            '<div class="媒体框 音频框">'
            '<iframe frameborder="no" marginwidth="0" marginheight="0" '
            'src="//music.163.com/outchain/player?type=2&id=%s&auto=0&height=66" '
            'loading="lazy"></iframe></div>' % escape(值)
        )

    # 本地视频 / 音频
    if not 值.startswith("上传/"):
        return ""
    # 只允许这些后缀，别让 .svg 之类的东西进来当脚本执行
    扩展名 = os.path.splitext(值)[1].lower()
    if 种类 == "视频":
        if 扩展名 not in {".mp4", ".webm", ".ogv", ".mov", ".m4v"}:
            return ""
        return (
            '<div class="媒体框 视频框">'
            '<video controls preload="metadata" src="%s"></video></div>' % escape(值)
        )
    if 扩展名 not in {".mp3", ".ogg", ".wav", ".m4a", ".flac", ".aac"}:
        return ""
    return (
        '<div class="媒体框 音频框">'
        '<audio controls preload="metadata" src="%s"></audio></div>' % escape(值)
    )


_图片地址 = re.compile(r'(<img[^>]+src=")([^"]+)(")', re.IGNORECASE)
_媒体地址 = re.compile(r'(<(?:video|audio)[^>]+src=")([^"]+)(")', re.IGNORECASE)


def _补前缀(结果):
    """把正文里「上传/xxx」这种相对地址补成能访问的绝对路径。

    为什么需要：正文里存的是 上传/文内图/x.png（存相对路径，换部署前缀不会失效），
    但浏览器解析相对地址时是相对于「当前页面 URL」的。
    文章页地址是 /文章/hello-world/，相对地址就变成 /文章/上传/... —— 404。
    所以在渲染时统一补上 MEDIA_URL（它会随部署前缀变化）。

    只补以 上传/ 开头的，外站图片和 /开头的绝对地址都不碰。
    """
    from django.conf import settings

    前缀 = settings.MEDIA_URL  # 例如 /上传/ 或 /zisheng/上传/
    if not 前缀.endswith("/"):
        前缀 += "/"

    def 换(命中):
        地址 = 命中.group(2)
        if 地址.startswith("上传/"):
            # 前缀已经含 上传/ 了，只取文件名部分
            余下 = 地址[len("上传/") :]
            return 命中.group(1) + 前缀 + 余下 + 命中.group(3)
        return 命中.group(0)

    return _媒体地址.sub(换, _图片地址.sub(换, 结果))


def _扶正围栏(正文):
    """把「被缩进的代码围栏」扶正到行首。

    为什么需要这个：旧站（Typecho）的文章里，代码块往往写在列表项的续行里，
    围栏前面带 2-3 个空格、里面每一行也跟着缩进：

        - [Bootstrap](https://www.bootcss.com/)

          ```
          <button class="btn">显示弹窗</button>
          ```

    按 Markdown 规范这是合法的「列表里的代码块」，但 python-markdown 的
    fenced_code 处理不好这种情况 —— 围栏被当成普通文字，里面的 <div>、
    <script> 直接被当 HTML 吐出去，在页面上就「整块消失」了（踩过：
    「ajax图书管理系统」少了 4 个代码块和 80 多行 HTML）。

    做法：只在「围栏前后」动手，不动正文别的缩进。
      · 围栏行：去掉左边全部空白，直接顶到行首
      · 代码块内部：去掉和围栏原来一样多的缩进，保留相对缩进（代码自己的层级）
      · 4 空格以上缩进的代码块（indented code）不碰，那种本来就能正常渲染
    """

    行们 = 正文.split("\n")
    结果 = []
    围栏缩进 = None  # 当前代码块的围栏缩进宽度；None 表示不在代码块里

    for 行 in 行们:
        去空 = 行.lstrip()
        if 去空.startswith("```") or 去空.startswith("~~~"):
            if 围栏缩进 is None:
                # 开始一个代码块：记下缩进，围栏顶到行首
                围栏缩进 = len(行) - len(去空)
                结果.append(去空)
            else:
                # 结束：围栏同样顶到行首
                结果.append(去空)
                围栏缩进 = None
            continue

        if 围栏缩进:
            # 代码块内部：统一去掉围栏那点缩进，代码自己的相对层级留着
            去多少 = min(围栏缩进, len(行) - len(去空))
            结果.append(行[去多少:] if 去多少 else 行)
            continue

        结果.append(行)

    return "\n".join(结果)


class 扶围栏(Preprocessor):
    """优先级 26：比 fenced_code(25) 高，赶在它识别围栏之前把缩进扶正。"""

    def run(self, 行们):
        return _扶正围栏("\n".join(行们)).split("\n")


def _演示想(演示HTML, 序=0):
    """把一整份 HTML 演示页做成可以直接点、又能跟本站隔离的 iframe。

    为什么用 iframe + srcdoc，而不是直接把 HTML 插进正文：
      · 演示页自带 <!DOCTYPE>/<html>/<head>，直接插会把本站页面结构撞坏
      · 演示页会引入 Bootstrap 之类的 CDN 样式，那些 .btn/.modal 会污染全站
      · 演示页里的 <script> 会跟本站的脚本共用同一个上下文，互相干扰

    安全性（这块别随手改）：
      · sandbox 只给 allow-scripts（演示里的 JS 要跑，Bootstrap 弹窗靠它）
      · **绝不能给 allow-same-origin** —— 给了它，iframe 就能读本站 cookie、
        改本站 localStorage，等于把整站交出去
      · 不给 allow-top-navigation，演示改不了浏览器地址栏
      · srcdoc 内容整体做 HTML 转义，属性值里不会漏出引号

    高度：**按源码预估，不做运行时测量**。
    试过让演示页 postMessage 报高度，能通但工程上不划算 —— 要注入探针、
    要处理时序（iframe 可能还没加载完、可能懒加载），一旦哪步没对上，
    框子就停在占位高度上，读者看到一条孤立的小滚动条，比留白更难看。
    这里改成数一下演示页里"可见元素"的个数来估高度，简单、稳定、不闪。
    """
    from django.utils.html import escape

    预估 = _预估演示高度(演示HTML)

    return (
        '<div class="演示框外" data-演示="1">'
        '<p class="演示框题">▸ 可以直接点着玩</p>'
        '<iframe class="演示框" '
        'sandbox="allow-scripts allow-popups allow-forms" '
        'referrerpolicy="no-referrer" '
        'title="文章里的演示" '
        'scrolling="no" '
        'style="height:%dpx" '
        'srcdoc="%s"></iframe>'
        '</div>' % (预估, escape(演示HTML))
    )


def _预估演示高度(演示HTML):
    """按演示页源码估个够用的高度。

    为什么不在运行时精确测量（试过，放弃了）：
      父页面读 iframe 内部高度会被 sandbox 拦住（我们故意不给 allow-same-origin）；
      改用 postMessage 让演示页上报，链路上要处理 iframe 加载时序、懒加载、
      探针注入位置……任何一环没对上，框子就停在占位高度，读者看到的是一条
      孤立的小滚动条，比多留几像素白边难看得多。静态估算简单、稳定、不闪。

    估法：数 body 里的「占一行」元素，每个 44px，页面本身的块级容器不额外加。
    宁可略高 —— 高了只是留点白，矮了就会出滚动条。
    """
    import re

    小写 = 演示HTML.lower()

    # 只数 body 里的东西；head 里的 link/meta 不占高度
    if "<body" in 小写:
        小写 = 小写[小写.find("<body") :]

    # script/style 里的标签不是可见元素，先剥掉
    小写 = re.sub(r"<script\b.*?</script>", " ", 小写, flags=re.S)
    小写 = re.sub(r"<style\b.*?</style>", " ", 小写, flags=re.S)

    def 数(式):
        return len(re.findall(式, 小写))

    # 真正占一行的东西
    行元素 = sum(
        [
            数(r"<(button)\b"),
            数(r"<(input)\b"),
            数(r"<(select)\b"),
            数(r"<(textarea)\b"),
            数(r"<(img)\b"),
            数(r"<(table)\b"),
            数(r"<(form)\b"),
            数(r"<h[1-6]\b"),
            数(r"<(p|ul|ol)\b"),
            数(r"<(hr)\b"),
        ]
    )

    # 演示页通常只放一个按钮 / 一张卡片，按行数估比按标签数估准得多
    if 行元素 <= 1:
        高 = 120          # 就一个按钮那种
    elif 行元素 <= 3:
        高 = 160
    elif 行元素 <= 6:
        高 = 240
    else:
        高 = 200 + 行元素 * 34

    高 = max(110, min(860, 高))   # 太小会截断，太大了版面拖得老长
    return int(高)


def _包住裸HTML(正文):
    """把独立的完整 HTML 演示页换成「沙箱 iframe」，让它在文章里真的能跑。

    旧站的文章是这么写的：先给一段代码（``` 围栏），再贴一整份可以直接运行的
    演示页面（从 <!DOCTYPE html> 到 </html>）。前者是给人看的源码，
    后者是给人点着玩的 —— 两种都要保留，但处理方式完全不同：

      · 围栏里的代码：交给 fenced_code 高亮显示（见 _扶正围栏）
      · 裸 HTML 演示：包成 iframe 真正跑起来（见 _演示想）

    为什么不能让裸 HTML 原样留在正文里：
      · <!DOCTYPE>/<html>/<body> 会撞坏本站页面结构
      · Bootstrap 之类 CDN 的 .btn/.modal 会污染全站样式
      · html_block 还会把紧跟其后的 Markdown 一起吞掉
        （踩过：「ajax图书管理系统」第二个代码块整个消失）

    判定范围刻意收窄：只认「行首（允许缩进）是 <!DOCTYPE 或 <html」、
    一直延续到 </html> 的**整份文档**。正文里单独一个 <div> 不动 ——
    那多半是作者特意嵌进来的东西。
    """
    行们 = 正文.split("\n")
    结果 = []
    序 = 0
    第几个 = 0  # 演示框序号，父页面的接收端靠它配对
    while 序 < len(行们):
        行 = 行们[序]
        去空 = 行.strip().lower()

        # 只认 HTML 文档的开头；单独一个 <div> 之类不动
        是文档头 = 去空.startswith("<!doctype html") or 去空.startswith("<html")
        if 是文档头:
            缩进 = len(行) - len(行.lstrip())
            块 = [行]
            序 += 1
            while 序 < len(行们):
                块.append(行们[序])
                是尾巴 = "</html>" in 行们[序].lower()
                序 += 1
                if 是尾巴:
                    break

            # 整份文档一起交给 iframe；去掉原来那点缩进，免得演示里多出空白
            if 缩进:
                块 = [
                    (段行[min(缩进, len(段行) - len(段行.lstrip())) :] if 段行.strip() else 段行)
                    for 段行 in 块
                ]
            结果.append(_演示想("\n".join(块), 第几个))
            第几个 += 1
            continue

        结果.append(行)
        序 += 1

    return "\n".join(结果)


class 包裸HTML(Preprocessor):
    """优先级 27：比「扶围栏」(26) 还高，先把裸 HTML 演示页换成 iframe。

    换出来的东西交给 htmlStash 原样输出（跟 媒体预处理 一个套路），
    否则 Markdown 会把这段 <iframe> 当普通 HTML 块再加工一遍。
    """

    def run(self, 行们):
        处理过 = _包住裸HTML("\n".join(行们))
        return 处理过.split("\n")


def 渲染(正文):
    """把 Markdown 转成 HTML。空内容返回空串。"""
    if not 正文:
        return ""

    网页 = markdown库.Markdown(extensions=扩展, extension_configs=扩展配置)
    # 27：先把裸 HTML 文档块包成代码块（否则 html_block 会吞掉后面的 Markdown）
    网页.preprocessors.register(包裸HTML(网页), "包裸HTML", 27)
    # 26：再把被缩进的代码围栏扶正，fenced_code(25) 才能真正认出它
    网页.preprocessors.register(扶围栏(网页), "扶围栏", 26)
    # 24：比 fenced_code(25) 低（代码块里的示例不会被误渲染），
    # 比 html_block(20) 高（换成 HTML 后不会再被转义）。这个值是试出来的，别随便改。
    网页.preprocessors.register(媒体预处理(网页), "媒体", 24)
    return _补前缀(网页.convert(正文))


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
