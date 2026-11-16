# -*- coding: utf-8 -*-
"""生成全站的鼠标：静态/鼠标/*.cur（真光标文件）+ 静态/样式/鼠标.css。

============================================================
为什么用 .cur，而不是内联 SVG —— 这一版换过做法，别再改回去
------------------------------------------------------------
CSS 里的 SVG 光标（url("data:image/svg+xml,...")）在**普通悬停**时正常，
但一旦按住鼠标、右键、拖选文字、拖滚动条，浏览器会强制丢掉它、换回系统光标。
这不是写法问题，是浏览器规定，加 !important 也拦不住。

    → 参考 rainzt.cn 的做法：用**真正的 .cur 文件**（32×32，Windows 原生光标格式）。
      .cur 本身就是「系统光标」，浏览器在这些状态下没有理由换掉它，
      所以按住、右键、拖选时不会再跳回自己的鼠标。

字段对比（rainzt.cn 的抓下来核过）：
    default.cur  32×32  热点 (3,2)
    pointer.cur  32×32  热点 (10,2)
顺带学了它一条：光标只挂在
    @media (hover:hover) and (pointer:fine)
里 —— 触屏、电视棒这类没有精确指针的设备保持系统默认，不会出怪样子。

============================================================
改形状
------------------------------------------------------------
改下面 箭头 / 钢笔 两份 SVG，然后：

    python 生成鼠标.py

会重新产出：
    静态/鼠标/箭头.cur      平时：星月小箭头
    静态/鼠标/钢笔.cur      能点的地方：金色钢笔尖
    静态/样式/鼠标.css      引用上面两个 + 萤火虫/小红章/兜底那颗鼠标的样式
再把模板里 鼠标.css 的 ?v= 加一。

两个光标的尖都对在 (3,3)：换光标时图形不会错开一截，不会看着像鼠标在跳。
"""
import io
import os
import shutil
import struct
import subprocess
import tempfile
import urllib.parse

目录 = os.path.dirname(os.path.abspath(__file__))
光目录 = os.path.join(目录, "静态", "鼠标")
输出 = os.path.join(目录, "静态", "样式", "鼠标.css")
os.makedirs(光目录, exist_ok=True)

墨 = "#2f2a25"      # 外圈一道深色细边：在米色纸上看得清
奶 = "#fffaf0"      # 里圈一道奶白边：在深蓝夜空侧栏上看得清
夜 = "#1f2750"      # 主体：侧栏的夏夜蓝
金 = "#f1c96b"      # 月亮、星星、笔尖：侧栏里那一弯月亮的颜色
热x = 热y = 3        # 两个光标共用这个尖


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
# 先按「笔尖朝上」画（尖在 16,2），再整体转 -45° 让尖朝左上，最后平移，
# 笔尖正好落在 (3,3) —— 和箭头尖同一个点，换光标不跳。
笔尖形 = "M16 2 L22 13 Q23 15 22 17 L20.5 24 H11.5 L10 17 Q9 15 10 13 Z"
握把形 = "M11.5 24 H20.5 V28.5 Q20.5 30 19 30 H13 Q11.5 30 11.5 28.5 Z"
钢笔 = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>"
    "<g transform='translate(-3 -3) rotate(-45 16 16)'>"
    + 双描边(笔尖形 + " " + 握把形, 3.4, 1.9)
    + "<path d='%s' fill='%s' stroke='%s' stroke-width='1.1' stroke-linejoin='round'/>" % (笔尖形, 金, 墨)
    + "<path d='%s' fill='%s' stroke='%s' stroke-width='1.1' stroke-linejoin='round'/>" % (握把形, 夜, 墨)
    + "<path d='M16 3.6 V12' stroke='%s' stroke-width='1.1' stroke-linecap='round'/>" % 墨
    + "<circle cx='16' cy='13.4' r='1.5' fill='%s'/>" % 墨
    + "<path d='M19.6 12.2 L18.2 9.4' stroke='%s' stroke-width='.9' stroke-linecap='round' opacity='.8'/>" % 奶
    + "</g></svg>"
)


# ---------------------------------------------------------------- 打字：墨水 I 形
# 两头是弯弯的笔锋，像钢笔写的「工」字。热点在正中 (16,16)。
# 为什么热点在正中而不是尖角：I 形光标是在字里点位置用的，取中心更符合直觉。
I形路径 = "M11.5 5.5c2.5 0 4.5.8 4.5 3 0-2.2 2-3 4.5-3 M16 8.5v15 M11.5 26.5c2.5 0 4.5-.8 4.5-3 0 2.2 2 3 4.5 3"
墨水I = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>"
    + "<path d='%s' fill='none' stroke='%s' stroke-width='4.6' stroke-linecap='round' stroke-linejoin='round'/>" % (I形路径, 奶)
    + "<path d='%s' fill='none' stroke='%s' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'/>" % (I形路径, 夜)
    + 四角星(22.6, 12.2, 1.6, 金)
    + "</svg>"
)
墨水尖x, 墨水尖y = 16, 16


# ---------------------------------------------------------------- 把 SVG 画成 PNG
def 画成图(svg, 尺寸=32, 放大=8):
    """放大画再缩回来：直接 32px 画边缘会很脏。返回 PIL Image（RGBA）。"""
    from PIL import Image

    浏览器 = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if not os.path.isfile(浏览器):
        浏览器 = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    临时 = tempfile.mkdtemp(prefix="光标-")
    try:
        大 = 尺寸 * 放大
        页 = os.path.join(临时, "页.html")
        放大后 = svg.replace("width='32' height='32'", "width='%d' height='%d'" % (大, 大))
        with open(页, "w", encoding="utf-8") as 文件:
            文件.write("<body style='margin:0;overflow:hidden'>%s</body>" % 放大后)
        出 = os.path.join(临时, "图.png")
        subprocess.run(
            [浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
             "--default-background-color=00000000", "--force-device-scale-factor=1",
             "--window-size=%d,%d" % (大, 大), "--screenshot=" + 出,
             "file:///" + 页.replace(os.sep, "/")],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90,
        )
        return Image.open(出).convert("RGBA").resize((尺寸, 尺寸), Image.LANCZOS)
    finally:
        shutil.rmtree(临时, ignore_errors=True)


# ---------------------------------------------------------------- 写成 .cur
# 结构（IANA / Windows）：6 字节 ICONDIR + 16 字节 ICONDIRENTRY + 图像数据。
# 图像数据这里用**老式 BMP（32 位带 alpha，外加 1 位 AND 掩码）**，不用 PNG ——
#   虽然 Vista 起 .cur 允许内嵌 PNG，但各家浏览器/系统的支持参差不齐，
#   老实的 BMP 是 Windows / Chrome / Edge / Firefox 全都认的那种，最不容易出岔子。
# 另外：BMP 的像素是**自下而上**存的，行序要倒过来，否则光标会上下颠倒（踩过）。
def 写cur(路径, 图, 尖x, 尖y):
    from PIL import Image

    图 = 图.convert("RGBA")
    宽, 高 = 图.size
    像素 = 图.load()

    # XOR 段：BGRA，自下而上，每行 4 字节对齐
    行宽 = 宽 * 4
    xor = bytearray()
    for y in range(高 - 1, -1, -1):
        for x in range(宽):
            r, g, b, a = 像素[x, y]
            xor += bytes((b, g, r, a))
        xor += b"\x00" * ((4 - 行宽 % 4) % 4)

    # AND 掩码：全透明的地方填 1（老系统靠它抠背景），自下而上，每行 4 字节对齐
    掩宽 = ((宽 + 31) // 32) * 4
    and掩 = bytearray()
    for y in range(高 - 1, -1, -1):
        行 = bytearray(掩宽)
        for x in range(宽):
            if 像素[x, y][3] == 0:
                行[x // 8] |= 0x80 >> (x % 8)
        and掩 += 行

    # BITMAPINFOHEADER（40 字节）：高度要写两倍（XOR + AND 两段）
    头 = struct.pack(
        "<IiiHHIIiiII",
        40, 宽, 高 * 2, 1, 32, 0, len(xor) + len(and掩), 0, 0, 0, 0,
    )
    数据 = 头 + bytes(xor) + bytes(and掩)

    # ICONDIR + ICONDIRENTRY
    目录 = struct.pack("<HHH", 0, 2, 1)
    项 = struct.pack("<BBBBHHII", 宽 % 256, 高 % 256, 0, 0, 尖x, 尖y, len(数据), 22)
    with open(路径, "wb") as 文件:
        文件.write(目录 + 项 + 数据)


def 出光标(名, svg, 尖x=None, 尖y=None):
    路径 = os.path.join(光目录, 名 + ".cur")
    写cur(路径, 画成图(svg), 热x if 尖x is None else 尖x, 热y if 尖y is None else 尖y)
    print("  写好", 路径, os.path.getsize(路径), "字节")
    return 路径


# ---------------------------------------------------------------- 生成
print("生成光标文件：")
出光标("箭头", 箭头)
出光标("钢笔", 钢笔)
出光标("墨水", 墨水I, 墨水尖x, 墨水尖y)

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
   ⚠ 这个文件是 生成鼠标.py 生成的。光标图形在 静态/鼠标/*.cur，也由它生成。
     改形状去改脚本，别手改这里，也别手改 .cur。

   一套「夏夜手帐」的笔：
     平时     星月小箭头：夏夜蓝的箭头，肚子里一弯金月牙 + 一颗小星星
     能点的   一枚金色钢笔尖：手帐是拿笔写的，点一下就是落一笔
     打字     保留系统 I 形 —— 要拖插入点、选字，系统光标更准

   ★ 为什么是 .cur 文件，不是内联 SVG ★
     以前用 url("data:image/svg+xml,...") 做过：普通悬停没问题，但**按住鼠标、右键、
     拖选文字、拖滚动条的时候浏览器会强制换回系统光标**，CSS 拦不住。
     换成真正的 .cur（Windows 原生光标格式）以后，浏览器把它当「系统光标」，
     这些状态下就不会换掉了。做法参考 rainzt.cn。

   热点写在 .cur 文件头里：两个都是 (3,3)，尖对齐，换光标不会错开。

   为什么加 !important 还连子元素一起管（xx *）：
     站里十来处样式自己写了 cursor: default / pointer / text（禁用的按钮、编辑器……），
     权重比这里高，鼠标一经过就变回系统光标。这里统一收口。
     剩下改不了的：滚动条、文章里演示页（沙箱 iframe）内部、Django 自带 /后台/。
   ============================================================ */

/* ---- 只给有「精确指针」的设备换：手机上不折腾（触屏没有指针，换了反而出怪样子） */
@media (hover: hover) and (pointer: fine) {

  /* ---- 两个光标图，给 鼠标.js 的兜底用（万一某个浏览器不认 .cur） */
  :root {
    --光标箭头: url("../鼠标/箭头.cur");
    --光标钢笔: url("../鼠标/钢笔.cur");
    --光标墨水: url("../鼠标/墨水.cur");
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

  /* ---- 打字（放最后：label 里包着输入框时，输入框按打字算） */
  html :is(%(打字的)s),
  html :is(%(打字的)s) * {
    cursor: %(墨水)s !important;
  }
}

/* ============================================================ 兜底：自己画一颗（鼠标.js）
   为什么要它：
     极少数情况浏览器仍会丢掉自定义光标（比如 .cur 没加载到、或者某些系统设置下）。
     那时 鼠标.js 会把系统光标藏起来（html.藏光标），用 .鼠标身 顶上去。
     .cur 正常工作时这一段根本不会出现。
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
  transform: translate(-3px, -3px);
  will-change: transform;
}

.鼠标身.能点 { background-image: var(--光标钢笔); }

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
""" % {
    "箭头": 'url("../鼠标/箭头.cur"), auto',
    "钢笔": 'url("../鼠标/钢笔.cur"), pointer',
    "墨水": 'url("../鼠标/墨水.cur"), text',
    "能点的": 能点的,
    "打字的": 打字的,
}

with open(输出, "w", encoding="utf-8", newline="\n") as 文件:
    文件.write(内容)
print("写好了", 输出, len(内容), "字")

# 顺手出一张预览页（三个光标放大，两种底色）
预览 = os.path.join(目录, "备份", "_截图", "_鼠标预览.html")
os.makedirs(os.path.dirname(预览), exist_ok=True)
格们 = "".join(
    '<div style="background:%s;padding:16px"><img src="%s" width="128" height="128"></div>'
    % (底, "data:image/svg+xml," + urllib.parse.quote(图, safe=" '=:/.,-()"))
    for 图 in (箭头, 钢笔, 墨水I) for 底 in ("#fffdf7", "#1d2547")
)
with open(预览, "w", encoding="utf-8") as 文件:
    文件.write('<body style="margin:0;background:#f6f0e3;display:flex;gap:24px;padding:24px">%s</body>' % 格们)
print("预览页", 预览)
