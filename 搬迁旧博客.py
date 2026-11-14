# -*- coding: utf-8 -*-
"""把旧 Typecho 博客的内容搬到这套 Django 博客里。

为什么不走宝塔面板 API：
    宝塔的 API 只用来管服务器（看负载、重启、装软件），它不提供读 Typecho
    文章内容的接口。所以这里直接从公网站点抓页面 —— 旧站是 Typecho 1.2.1
    + Joe 主题，文章正文在 <article class="joe_detail__article"> 里。

为什么正文要 HTML 转 Markdown：
    新站的「正文」字段存的是 Markdown（`站点.工具.渲染()` 用 markdown 库转成网页），
    旧站存的直接是 HTML。硬塞 HTML 进去，Markdown 会把整段当纯文本转义出来，
    页面上就变成一堆尖括号。所以必须转。

转换里踩到的三件脏事（都在代码里标了）：
    1. 旧站正文里有 Joe 主题的自定义标签 <joe-music> <joe-mtitle> 之类，
       这些只在 Joe 主题下有样式，新站没有。统一转成 Markdown 的引用块或图片。
    2. 文章 4 直接把两整段 <!DOCTYPE html>...</html> 粘进了正文。
       这种必须挑出来单独当「原始 HTML 块」保留，否则会被当正文压平成一坨。
    3. 表格特别多（1811 个 td），必须转成 Markdown 表格，不然字全挤在一起。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 搬迁旧博客.py            真跑：抓取 + 下载图片 + 写进数据库
    python 搬迁旧博客.py 只看       只抓取和转换，把结果打印出来，不写库
    python 搬迁旧博客.py 重来       先删掉上次导入的文章再导（按「来源」标记认）

幂等：每篇导入的文章都会在「摘要」之外的来源标记里认，
      重复跑不会产生重复文章（见 `找已导入的`）。
"""
import html as html模块
import os
import re
import sys
import time
import urllib.error
import urllib.request
import django

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
django.setup()

from django.utils import timezone  # noqa: E402

from 文章.models import 分类, 文章, 标签  # noqa: E402
from 搬迁转换 import 转换  # noqa: E402

旧站 = "http://117.72.40.61"
用户代理 = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# 旧站的文章编号。不是连号 —— 中间有些删掉了，所以是硬编码的实测结果。
文章编号们 = [1, 4, 5, 6, 11, 17, 18, 19, 20, 21, 23, 24, 25, 29, 30, 32]

# 导入的文章统一打这个标签，方便以后认出来 / 整体回滚
来源标签 = "旧站搬迁"

图片目录 = os.path.join(根目录, "上传", "旧站图")


# ================================================================ 抓取
def 取页面(路径, 重试=3):
    for 第几次 in range(重试):
        try:
            请求 = urllib.request.Request(旧站 + 路径, headers={"User-Agent": 用户代理})
            with urllib.request.urlopen(请求, timeout=30) as 回应:
                return 回应.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError) as 错:
            if 第几次 == 重试 - 1:
                raise
            time.sleep(1.5)
    return ""


def 取正文(编号):
    """从文章页里抠出正文 HTML。"""
    页 = 取页面("/index.php/archives/%d/" % 编号)
    页 = 去掉内联图片(页)
    命中 = re.search(r'<article class="joe_detail__article">(.*?)</article>', 页, re.S)
    return 命中.group(1) if 命中 else ""


def 去掉内联图片(网页):
    """Joe 主题把头像等塞成 base64 内联图，几万个字符，先删掉省得拖慢解析。"""
    return re.sub(r"data:image/[a-z+]+;base64,[A-Za-z0-9+/=]+", "", 网页)


def 取RSS日期(编号):
    """从 RSS 里查这篇的完整发布时间。

    Typecho 文章页上只显示 MM/DD（不含年份），光看页面推不出年份。
    但 RSS 的 <dc:date> 是完整的 ISO 时间，所以优先从这里取。
    缺点：RSS 只给最新 10 篇，更老的取不到 —— 那种就走下面的推断。
    """
    global _RSS日期表
    if _RSS日期表 is None:
        _RSS日期表 = {}
        try:
            原 = 取页面("/index.php/feed/rss/")
            for 命中 in re.finditer(
                r'<item rdf:about="[^"]*?/archives/(\d+)/">(.*?)</item>', 原, re.S
            ):
                日 = re.search(r"<dc:date>(.*?)</dc:date>", 命中.group(2), re.S)
                if 日:
                    _RSS日期表[命中.group(1)] = 日.group(1).strip()
        except Exception:
            pass
    return _RSS日期表.get(str(编号))


def 推年份(月日, 上界=None):
    """给只有 MM/DD 的文章补年份。

    只用 MM/DD 推年份是不确定的：04/11 可能是 2024 也可能是 2025。
    所以找一个「必须不晚于」的时间当上界，从上界往前推：
        · 优先用这篇文章最早的一条评论时间 —— 评论不可能早于正文
        · 没有评论就用 RSS 里最晚的那篇
        · 都没有才用今天（保守，至少不会跑到未来）
    """
    月, 日 = 月日
    参照 = 上界 or _站内最晚 or timezone.now()

    候选年 = 参照.year
    for _ in range(8):  # 最多往前推 8 年，别推出个 1990 年
        try:
            试 = timezone.datetime(候选年, 月, 日)
        except ValueError:
            # 2 月 29 日这种，退回当月 1 日
            试 = timezone.datetime(候选年, 月, 1)
        if 试 <= 参照:
            return 试
        候选年 -= 1
    return timezone.datetime(参照.year, 月, 1)


def 最早评论日(页):
    """取这一页里最早的评论日期，用于给正文补年份。

    Joe 主题的评论文档是 <time class="date" datetime="YYYY-MM-DD">。
    注意要排除文章自己的 joe_detail__count-created（那个只有 MM/DD）。
    """
    日们 = []
    for 值 in re.findall(r'<time class="date"[^>]*datetime="(\d{4}-\d{2}-\d{2})"', 页):
        try:
            日们.append(timezone.datetime.fromisoformat(值))
        except ValueError:
            pass
    return min(日们) if 日们 else None


_RSS日期表 = None
_站内最晚 = None


def 算站内最晚():
    """取站内已知最晚的发布时间，作为推年份的参照。"""
    global _站内最晚
    if _站内最晚 is None:
        取RSS日期(0)  # 先确保 RSS 表已加载
        已知 = []
        for 值 in (_RSS日期表 or {}).values():
            try:
                时 = timezone.datetime.fromisoformat(值)
                if 时.tzinfo is not None:
                    时 = 时.replace(tzinfo=None)
                已知.append(时)
            except ValueError:
                pass
        _站内最晚 = max(已知) if 已知 else None
    return _站内最晚


def 取元信息(编号):
    """标题、时间、分类。"""
    页 = 去掉内联图片(取页面("/index.php/archives/%d/" % 编号))

    标题 = ""
    命中 = re.search(r'<h1 class="joe_detail__title">(.*?)</h1>', 页, re.S)
    if 命中:
        标题 = html模块.unescape(命中.group(1).strip())

    if not 标题:
        # 有的文章 h1 是空的（比如文章 20「天气小部件」），标题只在 <title> 里。
        # 注意：这类页面有两个 <title>（第一个是站点名，后面还有组件的），
        # 所以取最后一个、且不是站点名的那个。
        全部标题 = [
            html模块.unescape(x.strip())
            for x in re.findall(r"<title>(.*?)</title>", 页, re.S)
        ]
        for 原 in reversed(全部标题):
            候选 = re.split(r"\s+-\s+", 原)[0].strip()
            if 候选 and 候选 != "子书梦夏的小空间":
                标题 = 候选
                break

    时间 = None
    # 1) 优先从 RSS 拿完整时间（最准）
    ISO = 取RSS日期(编号)
    if ISO:
        try:
            时间 = timezone.datetime.fromisoformat(ISO)
            if 时间.tzinfo is not None:
                时间 = 时间.replace(tzinfo=None)
        except ValueError:
            时间 = None

    # 2) 从页面上的 <time class="joe_detail__count-created" datetime="MM/DD">
    if 时间 is None:
        算站内最晚()
        命中 = re.search(
            r'<time class="joe_detail__count-created"[^>]*datetime="(\d{2})/(\d{2})"', 页
        )
        if 命中:
            # 用这篇文章最早的评论当上界：评论不可能比正文还早
            时间 = 推年份(
                (int(命中.group(1)), int(命中.group(2))), 最早评论日(页)
            )

    # 3) 兜底：页面里第一个带完整日期的 <time>（可能是评论时间，排最后用）
    if 时间 is None:
        命中 = re.search(r'<time[^>]*datetime="(\d{4}-\d{2}-\d{2})"', 页)
        if 命中:
            try:
                时间 = timezone.datetime.fromisoformat(命中.group(1))
            except ValueError:
                时间 = None

    分类们 = []
    for 名 in re.findall(r'class="item item-\d+"[^>]*title="([^"]*)"', 页):
        名 = html模块.unescape(名).strip()
        if 名 and 名 not in 分类们:
            分类们.append(名)

    return {"标题": 标题, "时间": 时间, "分类": 分类们}


# ================================================================ 图片
def 下载图片(地址, 重试=3):
    """把图片存到 上传/旧站图/，返回新的相对地址（对应 上传/ 下的路径）。

    同名文件不重复下载 —— 旧站同一张图会被多篇文章引用。
    wiki.bedrock.dev 那几张外链图经常超时/断连，所以带重试。
    """
    名字 = os.path.basename(地址.split("?")[0])
    if not 名字:
        return None
    # 别让奇怪的文件名混进来
    名字 = re.sub(r"[^\w.\-]", "_", 名字)
    目标 = os.path.join(图片目录, 名字)
    if os.path.exists(目标) and os.path.getsize(目标) > 0:
        return "旧站图/" + 名字

    os.makedirs(图片目录, exist_ok=True)

    for 第几次 in range(重试):
        try:
            请求 = urllib.request.Request(
                地址,
                headers={
                    "User-Agent": 用户代理,
                    # wiki.bedrock.dev 会检查 Referer，不带就当盗链挡掉（实测）
                    "Referer": (
                        "https://wiki.bedrock.dev/" if "bedrock.dev" in 地址 else 旧站
                    ),
                },
            )
            with urllib.request.urlopen(请求, timeout=90) as 回应:
                数据 = 回应.read()
            if not 数据:
                raise ValueError("下载到空内容")
            with open(目标, "wb") as 文件:
                文件.write(数据)
            print("    图 %-46s %d KB" % (名字, len(数据) // 1024))
            return "旧站图/" + 名字
        except urllib.error.HTTPError as 错:
            if 错.code == 404:
                # 404 说明原站那张图本来就挂错了，重试也没用
                print("    图下载失败 %s -> 原站这张图已失效（HTTP 404）" % 地址)
                return None
            if 第几次 == 重试 - 1:
                print("    图下载失败 %s -> HTTP %d" % (地址, 错.code))
                return None
            time.sleep(1.5)
        except Exception as 错:
            if 第几次 == 重试 - 1:
                print("    图下载失败 %s -> %s" % (地址, str(错)[:60]))
                return None
            time.sleep(2.0)

    return None


# ================================================================ HTML → Markdown
def 收(文本):
    """HTML 实体解码。"""
    return html模块.unescape(文本)


def 压空白(文本):
    """把换行和连续空白压成一个空格（行内元素用）。"""
    return re.sub(r"\s+", " ", 文本).strip()


def 表格转MD(表):
    """<table> → Markdown 表格。

    旧站的表格没有表头语义（第一行常是 <td>），Markdown 表格必须有表头行，
    所以统一把第一行当表头。
    """
    行们 = []
    for 行 in re.findall(r"<tr[^>]*>(.*?)</tr>", 表, re.S):
        格们 = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", 行, re.S)
        格们 = [压空白(re.sub(r"<[^>]+>", " ", 收(格))).replace("|", "\\|") for 格 in 格们]
        if 格们:
            行们.append(格们)
    if not 行们:
        return ""

    宽 = max(len(行) for 行 in 行们)
    行们 = [行 + [""] * (宽 - len(行)) for 行 in 行们]

    结果 = []
    结果.append("| " + " | ".join(行们[0]) + " |")
    结果.append("|" + "|".join([" --- "] * 宽) + "|")
    for 行 in 行们[1:]:
        结果.append("| " + " | ".join(行) + " |")
    return "\n".join(结果)


def 代码块转MD(块):
    """<pre><code class="lang-xxx">…</code></pre> → 围栏代码块。"""
    语言 = ""
    命中 = re.search(r'class="lang-([\w+-]+)"', 块)
    if 命中:
        语言 = 命中.group(1)

    内 = re.search(r"<code[^>]*>(.*?)</code>", 块, re.S)
    文本 = 收(内.group(1) if 内 else re.sub(r"<[^>]+>", "", 块))

    # 代码里可能本来就有 ```，围栏要比它长
    围栏 = "```"
    while 围栏 in 文本:
        围栏 += "`"
    return "%s%s\n%s\n%s" % (围栏, 语言, 文本.strip("\n"), 围栏)


def 处理自定义标签(片段):
    """Joe 主题的 <joe-***> 标签 → 新站能懂的东西。

    这些标签只在 Joe 主题里有样式和脚本，新站没有对应实现，
    留着就是一行空白。所以逐个翻译成等效的 Markdown。
    """
    # 音乐播放器：留一句提示 + 网易云链接
    片段 = re.sub(
        r'<joe-music\s+id="(\d+)"[^>]*>\s*</joe-music>',
        lambda m: "\n> 音乐：网易云 #%s（原站内嵌播放器，新站不支持）\n" % m.group(1),
        片段,
    )
    # 小标题
    片段 = re.sub(
        r'<joe-mtitle\s+title="([^"]*)"[^>]*>\s*</joe-mtitle>',
        lambda m: "\n### %s\n" % m.group(1),
        片段,
    )
    # 渐变色分割线
    片段 = re.sub(r"<joe-dotted[^>]*>\s*</joe-dotted>", "\n---\n", 片段)
    # B 站视频
    片段 = re.sub(
        r'<joe-bilibili\s+bvid="([^"]+)"[^>]*>\s*</joe-bilibili>',
        lambda m: "\n> B 站视频：https://www.bilibili.com/video/%s\n" % m.group(1),
        片段,
    )
    return 片段


def 抽出嵌入文档(正文):
    """把粘进正文的整段 <!DOCTYPE html>…</html> 挖出来，换成占位符。

    文章 4 里有两整段。不挖出来的话，里面的 <script> 会被当普通文本压平，
    读起来一坨乱码。挖出来之后整段原样保留（Markdown 里允许裸 HTML 块）。
    """
    片段们 = []

    def 换掉(命中):
        片段们.append(命中.group(0))
        return "\n\n※嵌入文档%d※\n\n" % len(片段们)

    正文 = re.sub(r"<!DOCTYPE html>.*?</html>", 换掉, 正文, flags=re.S | re.I)
    return 正文, 片段们


# 行内：加粗/斜体/删除线/代码/链接/图片
行内规则 = [
    (re.compile(r"<strong[^>]*>(.*?)</strong>", re.S), r"**\1**"),
    (re.compile(r"<b[^>]*>(.*?)</b>", re.S), r"**\1**"),
    (re.compile(r"<em[^>]*>(.*?)</em>", re.S), r"*\1*"),
    (re.compile(r"<i[^>]*>(.*?)</i>", re.S), r"*\1*"),
    (re.compile(r"<del[^>]*>(.*?)</del>", re.S), r"~~\1~~"),
    (re.compile(r"<code[^>]*>(.*?)</code>", re.S), r"`\1`"),
]


def 行内转MD(文本):
    for 规则, 替换 in 行内规则:
        文本 = 规则.sub(替换, 文本)
    return 文本


def 图片转MD(标签, 图映射):
    """<img> → Markdown 图片。图映射是 {原地址: 新相对路径}。"""
    src = re.search(r'src="([^"]+)"', 标签)
    if not src:
        return ""
    原 = html模块.unescape(src.group(1))
    新 = 图映射.get(原)
    if not 新:
        # 下载失败的图：保留一句可点的原链接，别让读者一脸空白
        return "\n> [图片下载失败，原图：%s]\n" % 原

    替换文字 = ""
    命 = re.search(r'alt="([^"]*)"', 标签) or re.search(r'title="([^"]*)"', 标签)
    if 命:
        替换文字 = html模块.unescape(命.group(1))
    return "\n![%s](上传/%s)\n" % (替换文字, 新)


def 正文转MD(正文, 图映射):
    """主转换函数。按「先挖掉不该碰的，再逐块转，最后收尾」的顺序做。

    顺序很关键：代码块和表格里也有 < > | 这些 Markdown 元字符，
    必须在别的规则之前先整块处理掉，否则会被行内规则啃坏。
    """
    正文, 嵌入们 = 抽出嵌入文档(正文)
    正文 = 处理自定义标签(正文)

    # ---- 1. 先把代码块和表格整块换成占位符（它们最容易被后续规则改坏）
    存放 = []

    def 存一下(内容):
        存放.append(内容)
        return "\n\nZZBLOCK%dZZ\n\n" % (len(存放) - 1)

    正文 = re.sub(r"<pre[^>]*>.*?</pre>", lambda m: 存一下(代码块转MD(m.group(0))), 正文, flags=re.S)
    正文 = re.sub(r"<table[^>]*>.*?</table>", lambda m: 存一下(表格转MD(m.group(0))), 正文, flags=re.S)

    # ---- 2. 图片
    正文 = re.sub(r"<img[^>]*>", lambda m: 存一下(图片转MD(m.group(0), 图映射)), 正文)

    # ---- 3. 标题
    def 标题(m):
        级 = int(m.group(1))
        return "\n\n" + "#" * 级 + " " + 压空白(m.group(2)) + "\n\n"

    正文 = re.sub(r"<h([1-6])[^>]*>(.*?)</h\1>", 标题, 正文, flags=re.S)

    # ---- 4. 引用
    def 引用(m):
        内容 = m.group(1)
        行们 = [压空白(行) for 行 in re.split(r"<br\s*/?>", 内容)]
        行们 = [行 for 行 in 行们 if 行]
        return "\n\n" + "\n".join("> " + 行.replace("<br>", "") for 行 in 行们) + "\n\n"

    正文 = re.sub(r"<blockquote[^>]*>(.*?)</blockquote>", 引用, 正文, flags=re.S)

    # ---- 5. 列表
    # 注意：列表项里可能嵌着代码块/表格/整段 HTML 文档。
    # 那种情况不能压成一行 —— 会把代码的换行全吃掉，粘成一坨。
    # 处理办法：这一项里的块级内容单独提出来，放在列表项后面当独立段落。
    def 列表(m):
        标签名 = m.group(1)
        内容 = m.group(2)
        项们 = re.findall(r"<li[^>]*>(.*?)</li>", 内容, re.S)
        结果 = []
        序号 = 0

        def 提取块(文本):
            """把占位符和嵌入文档标记抠出来，返回 (剩下的文字, 块列表)。"""
            块 = []
            for 式 in (r"ZZBLOCK\d+ZZ", r"※嵌入文档\d+※"):
                找到 = re.findall(式, 文本)
                块.extend(找到)
                文本 = re.sub(式, " ", 文本)
            return 文本, 块

        for 项 in 项们:
            余下, 块们 = 提取块(项)
            干净 = 压空白(re.sub(r"<[^>]+>", " ", 余下))
            if 干净:
                序号 += 1
                前缀 = "- " if 标签名 == "ul" else "%d. " % 序号
                结果.append(前缀 + 干净)
            for 块 in 块们:
                结果.append("")
                结果.append(块)
                结果.append("")
        return "\n\n" + "\n".join(结果) + "\n\n"

    正文 = re.sub(r"<(ul|ol)[^>]*>(.*?)</\1>", 列表, 正文, flags=re.S)

    # ---- 6. 分割线
    正文 = re.sub(r"<hr\s*/?>", "\n\n---\n\n", 正文)

    # ---- 7. 换行和段落
    正文 = re.sub(r"<br\s*/?>", "\n", 正文)
    正文 = re.sub(r"<p[^>]*>", "\n\n", 正文)
    正文 = re.sub(r"</p>", "\n\n", 正文)

    # ---- 7.5 MkDocs 风格的 :::警告 块
    # 旧站的 wiki 教程（抄自 bedrock.dev）用了这种写法，原站靠 CSS 渲染成提示框。
    # 新站没有这个扩展，不处理就是三行裸冒号。转成引用块，读起来一样清楚。
    def 提示块(m):
        种类 = (m.group(1) or "").strip()
        内容 = m.group(2).strip()
        标签 = {"警告": "⚠️ 警告", "注意": "⚠️ 注意", "提示": "💡 提示", "信息": "ℹ️ 信息"}.get(
            种类, "📌 " + (种类 or "说明")
        )
        行们 = ["> **" + 标签 + "**"]
        for 行 in 内容.splitlines():
            行们.append("> " + 行 if 行.strip() else ">")
        return "\n\n" + "\n".join(行们) + "\n\n"

    正文 = re.sub(r"^:::(\S*)[ \t]*$\n?(.*?)^:::[ \t]*$", 提示块, 正文, flags=re.S | re.M)

    # 清掉落单的 :::（有的文章开头那个 ::: 被旧站的摘要截断了，只剩个闭合标记）
    正文 = re.sub(r"^:::[ \t]*$\n?", "", 正文, flags=re.M)

    # ---- 8. 链接（要在剥标签之前做，否则 href 就丢了）
    正文 = re.sub(
        r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        lambda m: "[%s](%s)" % (压空白(re.sub(r"<[^>]+>", "", m.group(2))), html模块.unescape(m.group(1))),
        正文,
        flags=re.S,
    )

    # ---- 9. 剩下的行内格式
    正文 = 行内转MD(正文)

    # ---- 10. 清掉残余标签和脚本
    正文 = re.sub(r"<script[^>]*>.*?</script>", "", 正文, flags=re.S)
    正文 = re.sub(r"<[^>]+>", "", 正文)
    正文 = 收(正文)

    # ---- 11. 把占位符换回来
    # 占位符为什么用 ZZBLOCK0ZZ 这种形式：
    # 最开始用的是 %%%%方块%d%%%%，结果 % 在 Python 的字符串格式化里是元字符，
    # 而且和其它正则规则撞车，占位符没被还原（踩过）。换成纯字母最保险。
    def 还原(m):
        序 = int(m.group(1))
        if 序 < len(存放):
            return 存放[序]
        return ""

    正文 = re.sub(r"ZZBLOCK(\d+)ZZ", 还原, 正文)

    # 嵌入整段 HTML 文档的，也换回来
    def 还原嵌入(m):
        序 = int(m.group(1)) - 1
        if 0 <= 序 < len(嵌入们):
            return 嵌入们[序]
        return ""

    正文 = re.sub(r"※嵌入文档(\d+)※", 还原嵌入, 正文)

    # ---- 12. 收尾：压掉多余空行
    正文 = re.sub(r"[ \t]+\n", "\n", 正文)
    正文 = re.sub(r"\n{3,}", "\n\n", 正文)
    return 正文.strip()


# ================================================================ 入库
def 找或建分类(名字):
    if not 名字:
        return None
    对象 = 分类.objects.filter(名字=名字).first()
    if 对象:
        return 对象
    # 别名要和名字一致（旧站分类链接就是 URL 编码的汉字）
    别名 = 名字
    序号 = 2
    while 分类.objects.filter(别名=别名).exists():
        别名 = "%s-%d" % (名字, 序号)
        序号 += 1
    return 分类.objects.create(名字=名字, 别名=别名, 描述="", 排序=50)


def 找或建标签(名字):
    对象 = 标签.objects.filter(名字=名字).first()
    if 对象:
        return 对象
    别名 = 名字.lower().replace(" ", "-")
    序号 = 2
    基名 = 别名
    while 标签.objects.filter(别名=别名).exists():
        别名 = "%s-%d" % (基名, 序号)
        序号 += 1
    return 标签.objects.create(名字=名字, 别名=别名)


def 找已导入的(标题):
    """判断这篇是不是已经导过了。

    认的是「标题 + 带来源标签」，不看正文 —— 正文可能被我修过。
    """
    return 文章.objects.filter(标题=标题, 标签__名字=来源标签).first()


def 搬迁(只看=False, 重来=False):
    来源 = 找或建标签(来源标签)
    if 重来 and not 只看:
        旧的 = 文章.objects.filter(标签__名字=来源标签)
        数量 = 旧的.count()
        旧的.delete()
        print("删掉了上次导入的 %d 篇" % 数量)

    成功 = 0
    跳过 = 0
    失败 = []

    for 编号 in 文章编号们:
        print("\n[%d]" % 编号)
        try:
            元 = 取元信息(编号)
            原正文 = 取正文(编号)
            if not 元["标题"]:
                print("  取不到标题，跳过")
                失败.append(编号)
                continue
            if not 原正文.strip():
                print("  取不到正文，跳过")
                失败.append(编号)
                continue

            已有 = 找已导入的(元["标题"])
            if 已有 and not 重来:
                print("  已导入过《%s》（pk=%d），跳过" % (元["标题"], 已有.pk))
                跳过 += 1
                continue

            print("  《%s》 字数 %d 分类 %s" % (元["标题"], len(原正文), 元["分类"]))

            # ---- 图片：先全部下载，拿到地址映射再转正文
            源图们 = re.findall(r'<img[^>]+src="([^"]+)"', 原正文)
            源图们 = [html模块.unescape(x) for x in 源图们]
            图映射 = {}
            for 地址 in dict.fromkeys(源图们):
                if 只看:
                    图映射[地址] = "旧站图/" + os.path.basename(地址.split("?")[0])
                    continue
                新 = 下载图片(地址)
                if 新:
                    图映射[地址] = 新

            Markdown = 转换(原正文, 图映射)

            if 只看:
                print("  ---- 转换结果（前 700 字）----")
                print(Markdown[:700])
                print("  ----------------------------")
                成功 += 1
                continue

            # ---- 入库
            篇 = 已有 if 已有 else 文章()
            篇.标题 = 元["标题"]
            篇.正文 = Markdown
            篇.摘要 = ""  # 交给模型自动从正文里抠
            篇.已发布 = True
            篇.置顶 = False
            篇.作者 = 文章.objects.filter(作者__isnull=False).first().作者 if 文章.objects.filter(作者__isnull=False).exists() else None
            if 元["时间"]:
                篇.发布时间 = 元["时间"]
            篇.save()

            篇.标签.set([来源])
            篇.分类 = 找或建分类(元["分类"][0]) if 元["分类"] else None
            篇.save()

            print("  已写入 pk=%d  《%s》" % (篇.pk, 篇.标题))
            成功 += 1
        except Exception as 错:
            print("  出错：%s: %s" % (type(错).__name__, 错))
            失败.append(编号)

    print("\n" + "=" * 60)
    print("成功 %d，跳过 %d，失败 %d" % (成功, 跳过, len(失败)))
    if 失败:
        print("失败的编号：%s" % 失败)
    print("=" * 60)
    return 0 if not 失败 else 1


if __name__ == "__main__":
    看 = "只看" in sys.argv
    重 = "重来" in sys.argv
    sys.exit(搬迁(只看=看, 重来=重))
