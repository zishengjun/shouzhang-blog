# -*- coding: utf-8 -*-
"""生成 静态/样式/鼠标.css —— 全站的鼠标样子。

为什么要用脚本生成，而不是直接手写 CSS：
    光标是内联在 CSS 里的 SVG（data: 地址），里面的 < > # 都得转义成 %3C %3E %23，
    手改一个坐标就要在一长串转义字符里找，很容易漏一个 % 整个光标失效。
    这里按「看得懂的 SVG」写，跑一下自动转义、写进 CSS。

改形状：改下面 三个光标 里的 SVG，然后 python 生成鼠标.py，再把模板里 鼠标.css 的 ?v= 加一。

三个光标的「笔尖」都对在 (3, 3) 附近（文字光标除外，I 形本来就以中心为准）：
    换光标时图形不会错开一截 —— 之前箭头和铅笔尖差了几个像素，看起来像鼠标在来回跳。
"""
import os
import urllib.parse

目录 = os.path.dirname(os.path.abspath(__file__))
输出 = os.path.join(目录, "静态", "样式", "鼠标.css")

墨 = "#2f2a25"      # 外圈一道深色细边：在米色纸上看得清
奶 = "#fffaf0"      # 里圈一道奶白边：在深蓝夜空侧栏上看得清
夜 = "#1f2750"      # 主体：侧栏的夏夜蓝
金 = "#f1c96b"      # 月亮、星星、笔尖：侧栏里那一弯月亮的颜色


def 双描边(路径, 粗=3.6, 细=2.0):
    """同一条路径画两遍：先粗的深色，再细一点的奶白 —— 深浅两种底上都看得清。"""
    return (
        "<path d='%s' fill='none' stroke='%s' stroke-width='%s' stroke-linejoin='round' stroke-linecap='round'/>"
        "<path d='%s' fill='none' stroke='%s' stroke-width='%s' stroke-linejoin='round' stroke-linecap='round'/>"
        % (路径, 墨, 粗, 路径, 奶, 细)
    )


def 四角星(中x, 中y, 半径, 色):
    """一颗小小的四角星（闪光），和侧栏夜空里的星星一个样子。"""
    细 = 半径 * 0.32
    点们 = [
        (中x, 中y - 半径), (中x + 细, 中y - 细), (中x + 半径, 中y), (中x + 细, 中y + 细),
        (中x, 中y + 半径), (中x - 细, 中y + 细), (中x - 半径, 中y), (中x - 细, 中y - 细),
    ]
    路径 = "M" + " L".join("%.2f %.2f" % 点 for 点 in 点们) + " Z"
    return "<path d='%s' fill='%s' stroke='%s' stroke-width='.6' stroke-linejoin='round'/>" % (路径, 色, 墨)


# ---------------------------------------------------------------- 平时：星月小箭头
# 夏夜蓝的箭头，肚子里一弯金色月牙 + 一颗小星星。热点在箭头尖 (3, 2)。
箭头路径 = "M3 2v21.5l5.8-5.3 3.8 8.8 3.9-1.7-3.8-8.6H21z"
箭头 = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>"
    + 双描边(箭头路径)
    + "<path d='%s' fill='%s'/>" % (箭头路径, 夜)
    # 月牙：一个金色圆，再用一个夜色圆咬掉一口
    + "<circle cx='7.6' cy='10.6' r='2.5' fill='%s'/>" % 金
    + "<circle cx='8.7' cy='9.7' r='2.15' fill='%s'/>" % 夜
    + 四角星(8.4, 15.6, 1.7, 金)
    + "</svg>"
)

# ---------------------------------------------------------------- 能点：一枚钢笔尖
# 先按「笔尖朝上」画（尖在 16,2），再整体转 -45° 让尖朝左上，最后平移 (-3,-3)，
# 笔尖正好落在 (3.1, 3.1) —— 和箭头尖几乎同一个点，换光标不跳。
笔尖形 = "M16 2 L22 13 Q23 15 22 17 L20.5 24 H11.5 L10 17 Q9 15 10 13 Z"
握把形 = "M11.5 24 H20.5 V28.5 Q20.5 30 19 30 H13 Q11.5 30 11.5 28.5 Z"
钢笔 = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>"
    "<g transform='translate(-3 -3) rotate(-45 16 16)'>"
    + 双描边(笔尖形 + " " + 握把形, 3.4, 1.9)
    + "<path d='%s' fill='%s' stroke='%s' stroke-width='1.1' stroke-linejoin='round'/>" % (笔尖形, 金, 墨)
    + "<path d='%s' fill='%s' stroke='%s' stroke-width='1.1' stroke-linejoin='round'/>" % (握把形, 夜, 墨)
    # 笔尖中间那道缝 + 透气孔
    + "<path d='M16 3.6 V12' stroke='%s' stroke-width='1.1' stroke-linecap='round'/>" % 墨
    + "<circle cx='16' cy='13.4' r='1.5' fill='%s'/>" % 墨
    # 笔尖上一道高光
    + "<path d='M19.6 12.2 L18.2 9.4' stroke='%s' stroke-width='.9' stroke-linecap='round' opacity='.8'/>" % 奶
    + "</g></svg>"
)

# ---------------------------------------------------------------- 打字：墨水 I 形
# 两头是弯弯的笔锋，像钢笔写的「工」字。热点在正中 (16, 16)。
I形路径 = "M11.5 5.5c2.5 0 4.5.8 4.5 3 0-2.2 2-3 4.5-3 M16 8.5v15 M11.5 26.5c2.5 0 4.5-.8 4.5-3 0 2.2 2 3 4.5 3"
墨水I = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>"
    + "<path d='%s' fill='none' stroke='%s' stroke-width='4.6' stroke-linecap='round' stroke-linejoin='round'/>" % (I形路径, 奶)
    + "<path d='%s' fill='none' stroke='%s' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'/>" % (I形路径, 夜)
    + 四角星(22.6, 12.2, 1.6, 金)
    + "</svg>"
)


def 转义(svg):
    """SVG 塞进 CSS 的 url("data:...")：只转那几个会出事的字符，其余保持可读。"""
    return "data:image/svg+xml," + urllib.parse.quote(svg, safe=" '=:/.,-()")


def 光标(svg, 热x, 热y, 兜底):
    return 'url("%s") %d %d, %s' % (转义(svg), 热x, 热y, 兜底)


能点的 = (
    "a[href], button:not(:disabled), [role=\"button\"], [role=\"tab\"], summary, label[for], select,\n"
    "  input[type=\"checkbox\"], input[type=\"radio\"], input[type=\"submit\"], input[type=\"button\"],\n"
    "  input[type=\"range\"], input[type=\"file\"], .帐目录折, .院海报, .CodeMirror-hint"
)

打字的 = (
    "input:not([type]), input[type=\"text\"], input[type=\"search\"], input[type=\"email\"],\n"
    "  input[type=\"password\"], input[type=\"number\"], input[type=\"url\"], input[type=\"tel\"],\n"
    "  textarea, [contenteditable=\"true\"], [contenteditable=\"\"], .CodeMirror-lines"
)

内容 = """/* ============================================================
   鼠标 —— 全站共用（前台 基页.html、写作后台 后台基页.html / 后台登录.html、网站空间里的贪吃蛇）
   ------------------------------------------------------------
   ⚠ 这个文件是 生成鼠标.py 生成的，别手改光标那几长串，改脚本再重新生成。
   （下面「萤火虫 / 小红章」两段动效样式也在脚本里，一起生成。）

   一套「夏夜手帐」的笔：
     平时     星月小箭头：夏夜蓝的箭头，肚子里一弯金月牙 + 一颗小星星
     能点的   一枚金色钢笔尖：手帐是拿笔写的，点一下就是落一笔
     打字     墨水 I 形：两头带笔锋，像钢笔写的「工」
   三个都有「深色细边 + 奶白边」两道描边：米色纸上、深蓝侧栏上都看得清。

   为什么全加 !important、还要连子元素一起管（xx *）：
     站里十来处样式自己写了 cursor: default / pointer / text（禁用的按钮、编辑器……），
     权重比这里高，鼠标一经过就变回系统光标，看起来就是「在网页的鼠标和自己的鼠标之间来回跳」。
     这里统一收口：网页里不再出现系统光标。
     剩下浏览器不让改的：滚动条、文章里演示页（沙箱 iframe）里面、贪吃蛇以外的第三方页面。

   热点（点击生效的那个点）：箭头 (3,2)、笔尖 (3,3) 对齐在同一处，换光标图形不会错开；
   I 形以正中为准。
   ============================================================ */

/* ---- 三个光标图，放大给 鼠标.js 画的「自己那颗鼠标」用（右键 / 按住时要藏起系统光标） */
:root {
  --光标箭头: url("%(箭头址)s");
  --光标钢笔: url("%(钢笔址)s");
  --光标墨水: url("%(墨水址)s");
}

/* ---- 平时 */
html,
html * {
  cursor: %(箭头)s !important;
}

/* ---- 能点的（连里面的字、图标一起，不然鼠标移到按钮里的小图标上又变回箭头） */
html :is(%(能点的)s),
html :is(%(能点的)s) * {
  cursor: %(钢笔)s !important;
}

/* ---- 打字（放在最后：label 里包着输入框时，输入框按打字算） */
html :is(%(打字的)s),
html :is(%(打字的)s) * {
  cursor: %(墨水I)s !important;
}

/* ============================================================ 萤火虫（鼠标.js 画）
   在夜空侧栏里移动鼠标，身后飘起几只萤火虫，往上飞一点就灭。只在侧栏里有：纸上要安静看字。 */
.鼠标萤 {
  position: fixed;
  z-index: 9999;
  width: 5px;
  height: 5px;
  margin: -2.5px 0 0 -2.5px;
  border-radius: 50%%;
  background: #ffe9a3;
  box-shadow: 0 0 6px 2px rgba(255, 220, 120, .65);
  pointer-events: none;
  animation: 鼠标萤飞 var(--飞时, .9s) ease-out forwards;
}

@keyframes 鼠标萤飞 {
  0%%   { opacity: 0; transform: translate(0, 0) scale(.6); }
  18%%  { opacity: 1; transform: translate(calc(var(--飘x, 0px) * .2), -4px) scale(1); }
  100%% { opacity: 0; transform: translate(var(--飘x, 0px), var(--飘y, -22px)) scale(.4); }
}

/* ============================================================ 小红章（鼠标.js 画）
   点一下，在点的地方盖一枚小小的「梦」字圆章，一秒内淡掉 —— 手帐上到处是印章。 */
.鼠标章 {
  position: fixed;
  z-index: 9999;
  width: 22px;
  height: 22px;
  margin: -11px 0 0 -11px;
  display: grid;
  place-items: center;
  box-sizing: border-box;
  border: 1.6px solid rgba(207, 79, 57, .85);
  border-radius: 50%%;
  color: rgba(207, 79, 57, .9);
  font-family: "KaiTi", "STKaiti", "楷体", serif;
  font-size: 12px;
  font-weight: 700;
  line-height: 1;
  pointer-events: none;
  transform: rotate(var(--斜, -12deg));
  animation: 鼠标盖章 .95s cubic-bezier(.2, .8, .25, 1) forwards;
}

@keyframes 鼠标盖章 {
  0%%   { opacity: 0;   transform: rotate(var(--斜, -12deg)) scale(1.7); }
  16%%  { opacity: .95; transform: rotate(var(--斜, -12deg)) scale(.92); }
  28%%  { opacity: .95; transform: rotate(var(--斜, -12deg)) scale(1); }
  100%% { opacity: 0;   transform: rotate(var(--斜, -12deg)) scale(1); }
}

@media (prefers-reduced-motion: reduce) {
  .鼠标萤,
  .鼠标章 { display: none; }
}

/* ============================================================ 自己那颗鼠标（鼠标.js 画）
   为什么要自己画一个：
     CSS 的 url() 光标只在「普通状态」生效。按住鼠标、右键、拖选、拖滚动条、
     以及浏览器自己出菜单的时候，浏览器一律亮出**它自己的**光标 —— 表现就是
     「右键 / 按住的那一下，鼠标变回自己的」。这些状态 CSS 没法改。
   做法：
     出现上面这些情况时，给 html 盖一层「光标藏起来」（cursor: none 会连同子的 !important 一起压住），
     同时把 .鼠标身 这个 DOM 元素贴到鼠标位置 —— 它永远是我们自己的样子，
     系统光标根本没画出来，也就无从「变回去」。
   平时（moving 之外的绝大多数时间）不画，还是用 CSS 的原生光标：
     CSS 光标延迟为零，自己画的总有差一帧的可能；只在必须有差的那几种状态下才用。
   ============================================================ */
html.藏光标,
html.藏光标 * {
  cursor: none !important;
}

.鼠标身 {
  position: fixed;
  left: 0;
  top: 0;
  z-index: 2147483647;
  width: 32px;
  height: 32px;
  margin: 0;
  pointer-events: none;
  background: var(--光标箭头) no-repeat 0 0 / 32px 32px;
  /* 对准热点：箭头在 (3,2)、笔尖在 (3,3) */
  transform: translate(-3px, -2px);
  will-change: transform;
}

.鼠标身.能点 {
  background-image: var(--光标钢笔);
  transform: translate(-3px, -3px);
}

.鼠标身.打字 {
  background-image: var(--光标墨水);
  transform: translate(-16px, -16px);
}

/* 按着的时候缩一下，像真的按下去 */
.鼠标身.按住 { filter: brightness(1.08) saturate(1.1); }
""" % {
    "箭头": 光标(箭头, 3, 2, "auto"),
    "钢笔": 光标(钢笔, 3, 3, "pointer"),
    "墨水I": 光标(墨水I, 16, 16, "text"),
    "箭头址": 转义(箭头),
    "钢笔址": 转义(钢笔),
    "墨水址": 转义(墨水I),
    "能点的": 能点的,
    "打字的": 打字的,
}

with open(输出, "w", encoding="utf-8", newline="\n") as 文件:
    文件.write(内容)
print("写好了", 输出, len(内容), "字")

# 顺手出一张预览图要用的 HTML（三个光标放大 4 倍，两种底色）
预览 = os.path.join(目录, "备份", "_截图", "_鼠标预览.html")
os.makedirs(os.path.dirname(预览), exist_ok=True)
格们 = "".join(
    '<div style="background:%s;padding:16px"><img src="%s" width="128" height="128"></div>' % (底, 转义(图))
    for 图 in (箭头, 钢笔, 墨水I) for 底 in ("#fffdf7", "#1d2547")
)
with open(预览, "w", encoding="utf-8") as 文件:
    文件.write('<body style="margin:0;background:#f6f0e3;display:flex;gap:24px;padding:24px">%s</body>' % 格们)
print("预览页", 预览)
