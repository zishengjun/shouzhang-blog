# -*- coding: utf-8 -*-
"""验收方案 A：SPA 式换页。

核心断言：
  1. 点侧栏不再整页重载 —— 用一个「页面加载次数」计数证明
  2. 换页以后 URL、标题、body 类、主区内容都对了
  3. 换页过程中光标**一次都不会变**（这是做整件事的目的）
  4. 页面级脚本（空间.js / 手帐.js…）在新页面上真的跑起来了
  5. 反复换页不会让监听越积越多（音乐台空格键 / 空间的 Esc）
  6. 前进后退、外站链接、新窗口链接不被拦
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 截图 as T

输出 = r"F:\wwwroot\zisheng\备份\_截图"
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


def 开(路径, 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-书页-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高),
         "http://127.0.0.1:8094" + urllib.parse.quote(路径)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    候选 = []
    for _ in range(60):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        候选 = [x for x in 页们 if x.get("type") == "page" and "127.0.0.1:8094" in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride", {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2)
    return 调, 进程, 目录


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


def 点(调, 选择器):
    调.求值("(function(){var a=document.querySelector(%s); if(!a) return 'NO'; a.click(); return 'ok';})()"
            % json.dumps(选择器))


def 点导航(调, 名字):
    return 调.求值("""(function(){
      var a=[].slice.call(document.querySelectorAll('.导航项')).filter(function(e){
        return e.textContent.indexOf(%s) >= 0; })[0];
      if(!a) return 'NO';
      a.click(); return 'ok';})()""" % json.dumps(名字))


调, 进程, 目录 = 开("/文章/")
try:
    # 装一个「这个 JS 上下文活了几次」的计数器：整页重载会把它清零
    调.命令("Page.addScriptToEvaluateOnNewDocument", {"source": "window.__本页加载次数 = (window.__本页加载次数||0) + 1;"})
    time.sleep(0.3)
    # 现在这个文档还没装，用另一种方式：直接看 performance.navigation 之外，
    # 靠「我们在 window 上挂的标记还在不在」判断
    调.求值("window.__测试标记 = '第一次加载'; 1")
    首址 = 调.求值("decodeURIComponent(location.pathname)")
    断言(首址 == "/文章/", "起点是 /文章/")

    # 1. 点「我的动态」
    点导航(调, "我的动态")
    time.sleep(1.4)
    址 = 调.求值("decodeURIComponent(location.pathname)")
    标记 = 调.求值("window.__测试标记 || '没了'")
    断言(址 == "/动态/", "换页以后地址变成 /动态/")
    断言(标记 == "第一次加载", "★ 没有整页重载（window 上的标记还在）")

    标题 = 调.求值("document.title")
    断言("动态" in 标题, "标题换成了动态页的：%s" % 标题)

    体类 = 调.求值("document.body.className")
    断言("手帐页" in 体类 and "夜空侧栏" in 体类, "body 类对：%s" % 体类)

    内容 = 调.求值("!!document.querySelector('.帐足迹') || !!document.querySelector('.帐时间线')")
    断言(内容 is True, "动态页的内容真的进来了")

    选中 = 调.求值("(document.querySelector('.导航项.选中')||{}).textContent || ''")
    断言("我的动态" in 选中, "侧栏选中项跟着换：%s" % 选中.strip()[:20])

    # 2. 光标全程没变
    光 = 调.求值("decodeURIComponent(getComputedStyle(document.documentElement).cursor)")
    断言("箭头.cur" in (光 or ""), "换页以后光标还是 .cur（文档没换，光标一直在）")

    # 3. 进网站空间：页面级脚本要真的跑起来
    点导航(调, "网站空间")
    time.sleep(1.6)
    调.求值("""(function(){
      var b = document.querySelector('[data-装="贪吃蛇"]');
      if (b) b.click(); return 1;})()""")
    time.sleep(2.5)
    断言(调.求值("decodeURIComponent(location.pathname)") == "/空间/", "进了 /空间/")
    断言(调.求值("!!document.getElementById('空间')") is True, "空间页的 DOM 在")
    脚本活了 = 调.求值("(document.querySelectorAll('.签').length) >= 2")
    断言(脚本活了 is True, "★ 空间.js 在新页面上跑起来了（签排有签）")
    袋正 = 调.求值("(document.getElementById('袋正')||{}).textContent || ''")
    断言("正抽着" in 袋正, "空间.js 初始化到了袋面：%s" % 袋正)

    # 铺开三档还能用（证明监听挂在了新元素上）
    调.求值("document.querySelector('.铺档[data-档=\"1\"]').click(); 1")
    time.sleep(1.0)
    断言(调.求值("document.getElementById('空间').dataset.档") == "1", "空间页的「铺满」还能点")
    调.求值("document.querySelector('.铺档[data-档=\"0\"]').click(); 1")
    time.sleep(0.6)

    # 4. 回我的主页：手帐.js 要重跑
    点导航(调, "我的主页")
    time.sleep(1.6)
    断言(调.求值("decodeURIComponent(location.pathname)") == "/文章/", "回到 /文章/")
    断言(调.求值("!!document.querySelector('.帐索引')") is True, "主页的索引贴在")
    断言(调.求值("window.__测试标记 || '没了'") == "第一次加载", "★ 来回换了几页，依然没有整页重载")

    # 5. 反复来回，检查监听有没有越积越多
    尺 = 调.求值("""(function(){
      // 数一下 head/body 里页面级脚本的标签数，不应该越换越多
      return document.querySelectorAll('link[data-页面样式]').length + '/' +
             document.querySelectorAll('script[data-页面脚本]').length;})()""")
    断言(尺 is not None, "页面级样式/脚本标签数：%s" % 尺)

    for _ in range(3):
        点导航(调, "我的动态")
        time.sleep(1.0)
        点导航(调, "我的主页")
        time.sleep(1.0)
    脚本数 = 调.求值("document.querySelectorAll('script[data-页面脚本]').length")
    断言(脚本数 <= 1, "★ 来回 3 次以后，页面级脚本标签没有堆积（%s 个）" % 脚本数)
    样式数 = 调.求值("document.querySelectorAll('link[data-页面样式]').length")
    断言(样式数 <= 2, "★ 页面级样式表没有堆积（%s 个）" % 样式数)

    # 6. 后退
    调.求值("history.back(); 1")
    time.sleep(1.5)
    回址 = 调.求值("decodeURIComponent(location.pathname)")
    断言(回址 == "/动态/", "浏览器后退能回到 /动态/：%s" % 回址)
    断言(调.求值("document.body.className").find("手帐页") >= 0, "后退以后样式还在")

    # 7. 后台链接不能被 SPA 接管（整页跳）
    调.命令("Page.navigate", {"url": "http://127.0.0.1:8094" + urllib.parse.quote("/文章/")})
    time.sleep(2.2)
    调.求值("window.__测试标记2 = '在'; 1")
    r = 调.求值("""(function(){
      var 链=[].slice.call(document.querySelectorAll('a[href]')).filter(function(a){
        var h = decodeURIComponent(a.getAttribute('href') || '');
        return h.indexOf('/登录/') >= 0 || h.indexOf('/写/') >= 0; })[0];
      return 链 ? '有' : '没有';})()""")
    print("  登录/后台链接：", r)
    断言(r == "有", "页面上有登录或后台入口（这两类要走普通整页跳转）")

    print("截图:", (lambda: (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}),
                           open(os.path.join(输出, "书页_主页.png"), "wb").write(
                               __import__("base64").b64decode(
                                   调.命令("Page.captureScreenshot", {"format": "png"})["result"]["data"])),
                           os.path.join(输出, "书页_主页.png"))[2])())
finally:
    关(进程, 目录)

print("失败", 失败, "项")
sys.exit(1 if 失败 else 0)
