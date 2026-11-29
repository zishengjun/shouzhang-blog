# -*- coding: utf-8 -*-
"""改 CSS 之前的"安全网"：把主要页面整套拍下来，改完逐张做像素对比。

为什么需要它：
    CSS 重构最怕的是"看不出来的回归"——某个页面在某个宽度下偏了 4px，
    或者某个浮层被别的规则压住了。光看一两个页面发现不了，
    所以先拍一份基准，改完自动比，差异超过噪声底就报警。

跑法（都在项目根目录）：
    python 截图对比.py 拍 _基准/改前          # 拍基准
    python 截图对比.py 拍 _基准/改后          # 改完再拍
    python 截图对比.py 比 _基准/改前 _基准/改后   # 逐张对比

为什么一处起浏览器、连拍所有页面：
    每次新开 Edge 要 3~8 秒，十几页就是一两分钟；一个浏览器里连着 navigate，
    一页 1~2 秒，整轮不到一分钟，跑得多了才愿意每次都跑。
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

根目录 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 根目录)

import 截图 as 工具  # noqa: E402  复用它的 CDP 客户端（同一套浏览器、同一个端口探测）

主机 = "http://127.0.0.1:8094"

# 要拍的页面：名字（也是文件名）、路径、要不要登录
# 挑的原则：凡是引了 CSS 的页面各来一张，桌面 / 手机各一套。
页面们 = [
    ("首页", "/", False),
    ("文章列表", "/文章/", False),
    ("动态", "/动态/", False),
    ("安利", "/安利/", False),
    ("视频", "/视频/", False),
    ("emo", "/emo/", False),
    ("空间", "/空间/", False),
    ("空间留言板", "/空间/留言板/", False),
    ("空间照片墙", "/空间/照片墙/", False),
    ("空间聊天", "/空间/聊天/", True),
    ("登录", "/登录/", False),
    ("后台首页", "/写/", True),
    ("后台文章", "/写/文章/", True),
    ("后台视频", "/写/视频/", True),
    ("后台安利", "/写/安利/", True),
    ("后台空间应用", "/写/空间应用/", True),
    ("后台照片墙", "/写/照片墙/", True),
    ("后台留言审核", "/写/留言审核/", True),
    # 2026-11-30 加：这三类页也引了 手帐.css，拆它的时候得一起看着
    ("分类页", "/分类/前端/", False),
    ("关于", "/关于/", False),
    ("我的", "/我的/", True),
    ("写文章", "/写/文章/新/", True),
]

尺寸们 = [("桌面", 1440, 900, False), ("手机", 390, 844, True)]

# 让两次截图可比的"定身术"（2026-11-30）：
#   第一版直接拍，同一页面连拍两遍就有 9 张对不上 —— 首页差 17%（标题在做抖动动画）、
#   空间照片墙差 6.9%、emo 差 0.2%（唱片在转）。这种页面用"差异像素"当回归报警没有意义。
#   所以在页面脚本跑之前注入一段：
#     1. Math.random 换成固定种子的伪随机（有些地方靠它挑随机文章/打散相册）
#     2. 所有动画暂停在第一帧、过渡直接关掉（动画是抖动的根源）
#   注入用 Page.addScriptToEvaluateOnNewDocument，每个新文档都先跑它。
定身脚本 = r"""
(function () {
  var 种 = 20261130;
  Math.random = function () {
    种 = (种 * 1103515245 + 12345) & 0x7fffffff;
    return 种 / 0x7fffffff;
  };
  var 上线 = "*,*::before,*::after{animation-play-state:paused!important;" +
             "animation-delay:0s!important;transition:none!important;" +
             "caret-color:transparent!important}";
  function 贴() {
    if (document.querySelector("style[data-截图定身]")) return;
    var 份 = document.createElement("style");
    份.setAttribute("data-截图定身", "");
    份.textContent = 上线;
    (document.head || document.documentElement).appendChild(份);
  }
  /* 立刻贴到 documentElement 上，不等 DOMContentLoaded —— 等它就会晚个几十毫秒，
     动画已经跑到不同相位，"暂停"住的帧每跑一次都不一样（首页那两个药丸就是这么抖的）。 */
  贴();
  document.addEventListener("DOMContentLoaded", 贴);
})();
"""


def 造登录会话():
    """给测试浏览器塞一枚站长的 sessionid，后台和聊天页才拍得到真内容。"""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
    import django

    django.setup()
    from django.contrib.auth.models import User
    from django.contrib.sessions.backends.db import SessionStore

    用户 = User.objects.get(username="zisheng")
    会 = SessionStore()
    会["_auth_user_id"] = str(用户.pk)
    会["_auth_user_backend"] = "django.contrib.auth.backends.ModelBackend"
    会["_auth_user_hash"] = 用户.get_session_auth_hash()
    会.create()
    return 会.session_key


def 拍(目录, 只=None):
    os.makedirs(目录, exist_ok=True)
    要拍 = [x for x in 页面们 if not 只 or x[0] in 只]
    会话键 = 造登录会话()
    端口 = 工具.找空闲端口()
    影子目录 = os.path.join(os.environ["TEMP"], "edge-对比-%d" % 端口)
    shutil.rmtree(影子目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [工具.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 影子目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--no-default-browser-check",
         "--force-device-scale-factor=1", "--window-size=1440,900", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    张数 = 0
    try:
        if not 工具.等端口(端口):
            print("浏览器没起来")
            return 0
        time.sleep(2)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候选 = [一 for 一 in 页们 if 一.get("type") == "page"]
        调 = 工具.调试器(候选[0]["webSocketDebuggerUrl"])
        调.命令("Network.enable", {})
        调.命令("Network.setCookie", {
            "name": "sessionid", "value": 会话键, "domain": "127.0.0.1", "path": "/"})
        调.命令("Page.addScriptToEvaluateOnNewDocument", {"source": 定身脚本})
        for 尺寸名, 宽, 高, 手机 in 尺寸们:
            调.命令("Emulation.setDeviceMetricsOverride",
                    {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 手机})
            for 名, 路, 要登录 in 要拍:
                调.命令("Page.navigate", {"url": 主机 + 路})
                调.求值("new Promise(r=>{if(document.readyState==='complete')r(1);"
                       "else window.addEventListener('load',()=>r(1));})")
                time.sleep(1.2)
                # 再补一刀：CSS 动画暂停了，但有些地方是 JS 用 requestAnimationFrame
                # 一帧帧改 transform 的（聊天页那条匀速走动的纸带就是），
                # 页面已经摆好之后再把手发的"帧循环"掐掉，截到的就永远是同一帧。
                调.求值("(function(){window.requestAnimationFrame=function(){return 0;};"
                       "window.cancelAnimationFrame=function(){};return 1;})()")
                time.sleep(0.15)
                回 = 调.命令("Page.captureScreenshot",
                            {"format": "png", "captureBeyondViewport": False,
                             "fromSurface": True})
                数据 = (回 or {}).get("result", {}).get("data")
                出 = os.path.join(目录, "%s-%s.png" % (名, 尺寸名))
                if 数据:
                    with open(出, "wb") as 文件:
                        文件.write(base64.b64decode(数据))
                    张数 += 1
                else:
                    print("  没截到:", 名, 尺寸名)
        调.关()
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(影子目录, ignore_errors=True)
    print("拍了 %d 张 -> %s" % (张数, 目录))
    return 张数


# 这几页的内容是**服务端随机挑的**（首页随机挂一篇、照片墙随机打散），
# 每次请求 HTML 都不一样 —— 前端再"定身"也没用。它们只做人工看图，不进自动判定。
# emo-桌面：唱片在转 + 歌词在滚，掐掉 rAF 之后还差 0.2%，也只能人工看。
随机页们 = {"首页-桌面.png", "首页-手机.png", "空间照片墙-桌面.png", "空间照片墙-手机.png",
          "emo-桌面.png"}


def 算噪声底(甲目录, 乙目录, 输出):
    """拿两遍「同一个状态」的截图，量出每页自己的噪声（装饰光点、时间文字、随机内容）。
    存成 JSON 之后，比() 会按「这页自己的噪声 × 2.5」当门槛 ——
    否则统一的 0.15% 会把空间页上那些会飘的小光点当成回归。"""
    from PIL import Image, ImageChops

    底 = {}
    for 名 in sorted(os.listdir(甲目录)):
        乙径 = os.path.join(乙目录, 名)
        if not (名.endswith(".png") and not 名.startswith("差异-") and os.path.exists(乙径)):
            continue
        甲 = Image.open(os.path.join(甲目录, 名)).convert("RGB")
        乙 = Image.open(乙径).convert("RGB")
        if 甲.size != 乙.size:
            底[名] = 1.0
            continue
        差 = ImageChops.difference(甲, 乙)
        直方 = 差.point(lambda v: 255 if v else 0).convert("L").histogram()
        底[名] = sum(直方[1:]) / (甲.size[0] * 甲.size[1])
    with open(输出, "w", encoding="utf-8") as 文件:
        json.dump(底, 文件, ensure_ascii=False, indent=1, sort_keys=True)
    print("噪声底写好了:", 输出, "共 %d 页，最大 %.4f%%"
          % (len(底), max(底.values(), default=0) * 100))


def 读底(路径=None):
    路径 = 路径 or os.path.join(根目录, "_基准", "噪声底.json")
    if not os.path.exists(路径):
        return {}
    with open(路径, encoding="utf-8") as 文件:
        return json.load(文件)


def 比(甲目录, 乙目录, 阈值=0.0015, 只=None):
    """逐张比像素。阈值是"差异占比"：0.0015 ≈ 1440×900 里的 1900 个像素。
    实测噪声底：非随机页最坏 0.1%（页面角落的时间/计数会变），
    所以放到 0.15%；超过就当回事，把差异图存到 乙目录/差异-*.png。"""
    from PIL import Image, ImageChops

    甲们 = sorted(f for f in os.listdir(甲目录)
              if f.endswith(".png") and not f.startswith("差异-"))
    if 只:
        甲们 = [f for f in 甲们 if f.split("-")[0] in 只]
    底 = 读底()
    问题 = 0
    跳过 = 0
    for 名 in 甲们:
        甲径 = os.path.join(甲目录, 名)
        乙径 = os.path.join(乙目录, 名)
        if 名 in 随机页们:
            print("○ 跳过（服务端随机内容）: " + 名)
            跳过 += 1
            continue
        if not os.path.exists(乙径):
            print("❌ 缺图:", 名)
            问题 += 1
            continue
        甲 = Image.open(甲径).convert("RGB")
        乙 = Image.open(乙径).convert("RGB")
        if 甲.size != 乙.size:
            print("❌ 尺寸变了:", 名, 甲.size, "->", 乙.size)
            问题 += 1
            continue
        差 = ImageChops.difference(甲, 乙)
        框 = 差.getbbox()
        if not 框:
            print("✅ 一样:", 名)
            continue
        # 数"有多少像素变了"：先把每个通道的差值压成 0/255，再取亮度直方图。
        # 全在 C 里跑，比逐像素 getdata() 快一个数量级（逐像素在 1440×900 上要一秒多）。
        直方 = 差.point(lambda v: 255 if v else 0).convert("L").histogram()
        变了 = sum(直方[1:])
        占比 = 变了 / (甲.size[0] * 甲.size[1])
        本页阈值 = max(阈值, 底.get(名, 0) * 2.5)
        标 = "❌" if 占比 > 本页阈值 else "✅"
        if 占比 > 本页阈值:
            问题 += 1
            存 = os.path.join(乙目录, "差异-" + 名)
            差.point(lambda v: 255 if v else 0).convert("RGB").save(存)
            print("%s %s  差异 %.4f%%（本页门槛 %.4f%%）区域 %s  差异图 %s"
                  % (标, 名, 占比 * 100, 本页阈值 * 100, 框, os.path.basename(存)))
        else:
            print("%s %s  差异 %.4f%%（噪声级，门槛 %.4f%%）区域 %s"
                  % (标, 名, 占比 * 100, 本页阈值 * 100, 框))
    print("\n有问题的 %d 张 / 共 %d 张（跳过随机页 %d 张）" % (问题, len(甲们), 跳过))
    return 问题


def 主函数():
    命令 = sys.argv[1] if len(sys.argv) > 1 else "拍"
    # 「只=emo,空间聊天」这种参数：只拍/只比指定的几页，查单页噪声时用
    只 = None
    for 参 in sys.argv[1:]:
        if 参.startswith("只="):
            只 = [x for x in 参[2:].split(",") if x]
    if 命令 == "算底":
        甲 = sys.argv[2]
        乙 = sys.argv[3]
        出 = sys.argv[4] if len(sys.argv) > 4 else os.path.join(根目录, "_基准", "噪声底.json")
        算噪声底(甲, 乙, 出)
        return 0
    if 命令 == "拍":
        目录 = sys.argv[2] if len(sys.argv) > 2 else "_基准/改前"
        return 0 if 拍(目录, 只) else 1
    if 命令 == "比":
        甲 = sys.argv[2] if len(sys.argv) > 2 else "_基准/改前"
        乙 = sys.argv[3] if len(sys.argv) > 3 else "_基准/改后"
        return 0 if 比(甲, 乙, 只=只) == 0 else 2
    print("用法: python 截图对比.py 拍 <目录> [只=页名,页名]")
    print("      python 截图对比.py 比 <甲目录> <乙目录> [只=页名,页名]")
    return 1


if __name__ == "__main__":
    sys.exit(主函数())
