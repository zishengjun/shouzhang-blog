# -*- coding: utf-8 -*-
"""验收：emo时间（音乐台）灌进整单歌单以后，分页 / 换歌 / 跨页连播 / 封面。

为什么要有这一份：
    歌单原来只有几首，一页铺得下；现在整单 419 首搬进来了，
    改成了「每页 24 首 + ?页= 翻页 + ?心情= 服务端筛选」。
    这几件事都在浏览器里才看得出对不对（服务端 200 不代表卡片连得上播放器），
    所以照 测滚动.py 那套 CDP 的办法跑一遍。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python _临时_验歌单.py
"""
import base64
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

入口 = "http://127.0.0.1:8094"
前缀入口 = "http://127.0.0.1:8090/zisheng"
输出目录 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "备份", "_截图")
总通过 = 0
失败 = 0


def 断言(条件, 说明, 附注=None):
    global 总通过, 失败
    if 条件:
        总通过 += 1
        print("PASS " + 说明)
    else:
        失败 += 1
        print("FAIL " + 说明 + ("  -> " + repr(附注) if 附注 is not None else ""))


def 开(地址, 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-歌单-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高), 地址],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    主机 = 地址.split("/")[2]
    候选 = []
    for _ in range(60):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        候选 = [x for x in 页们 if x.get("type") == "page" and 主机 in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
            {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.2)
    return 进程, 目录, 调


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


def 抓(调, 名):
    os.makedirs(输出目录, exist_ok=True)
    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True})
            or {}).get("result", {}).get("data")
    with open(os.path.join(输出目录, 名 + ".png"), "wb") as 文件:
        文件.write(base64.b64decode(数据))


态脚本 = """(function(){
  var 卡 = [].slice.call(document.querySelectorAll('.歌卡'));
  var 清单 = JSON.parse(document.getElementById('播放清单数据').textContent);
  return JSON.stringify({
    卡数: 卡.length,
    清单数: 清单.length,
    第一张编号: 卡.length ? 卡[0].dataset.编号 : '',
    编号们: 卡.slice(0,3).map(function(c){return c.dataset.编号}),
    墙题: (document.querySelector('.帐墙题')||{}).textContent || '',
    页数: (document.querySelectorAll('.帐页码').length),
    当前页: (document.querySelector('.帐页码.当前')||{}).textContent || '',
    翻页块: !!document.querySelector('.帐翻页'),
    歌名: (document.getElementById('歌名')||{}).textContent || '',
    歌手: (document.getElementById('歌手')||{}).textContent || '',
    当前编号: document.querySelector('.台纸').dataset.当前,
    正在放卡: (document.querySelector('.歌卡.当前')||{}).dataset ? document.querySelector('.歌卡.当前').dataset.编号 : '',
    索引贴: [].slice.call(document.querySelectorAll('.帐索引贴')).map(function(a){return a.textContent.trim()}),
    心情链接: [].slice.call(document.querySelectorAll('.帐索引贴')).map(function(a){return a.getAttribute('href')}),
    图已载: 卡.filter(function(c){var i=c.querySelector('img');return i && i.complete && i.naturalWidth>0}).length,
    图数: 卡.filter(function(c){return c.querySelector('img')}).length,
    懒加载: 卡.filter(function(c){var i=c.querySelector('img');return i && i.getAttribute('loading')==='lazy'}).length
  });})()"""


def 况(调):
    """读一次页面状态。求值抛异常时 CDP 只回错不回值，这里重试并给出原因。"""
    for _ in range(5):
        值 = 调.求值(态脚本)
        if 值 is not None:
            return json.loads(值)
        time.sleep(0.6)
    raise SystemExit("页面状态读不出来（脚本抛异常或元素还没就绪）：%r" % 调.求值("location.href"))


def 址(基, 路径):
    return 基 + urllib.parse.quote(路径, safe="/?=&%")


print("=" * 60)
进程, 目录, 调 = 开(址(入口, "/emo/"))
try:
    第1页 = 况(调)
    print(第1页)
    断言(第1页["卡数"] == 24, "第 1 页铺 24 张卡片", 第1页["卡数"])
    断言(第1页["清单数"] == 419, "播放清单是全部 419 首（不只是本页 24 首）", 第1页["清单数"])
    断言("第 1 / 18 页" in 第1页["墙题"], "墙题上写了页码", 第1页["墙题"])
    断言(第1页["页数"] >= 5, "翻页条有页码按钮", 第1页["页数"])
    断言(第1页["当前页"] == "1", "页码 1 是当前页", 第1页["当前页"])
    断言(第1页["翻页块"], "翻页条渲染出来了")
    断言(第1页["图数"] == 24, "24 张卡片都有封面 img", 第1页["图数"])
    断言(第1页["懒加载"] == 24, "封面全部 loading=lazy", 第1页["懒加载"])
    断言(第1页["图已载"] >= 6, "首屏的封面真的加载出来了", 第1页["图已载"])
    断言(第1页["正在放卡"] == 第1页["当前编号"], "唱片机上那首就是墙上盖「正在放」那张")

    # ---- 点第 3 张卡：换歌，且地址栏只改 首=
    第3编号 = 调.求值("document.querySelectorAll('.歌卡')[2].dataset.编号")
    调.求值("document.querySelectorAll('.歌卡')[2].click()")
    time.sleep(1.2)
    换后 = 况(调)
    断言(换后["当前编号"] == 第3编号, "点卡片换到那首", (换后["当前编号"], 第3编号))
    断言(换后["正在放卡"] == 第3编号, "「正在放」的红戳跟着挪过去")
    断言(换后["歌名"] != 第1页["歌名"], "头条歌名变了", (第1页["歌名"], 换后["歌名"]))
    地址 = urllib.parse.unquote(调.求值("location.search"))
    断言("首=" + 第3编号 in 地址, "地址栏记下了 ?首=（中文参数名没被转成乱码）", 地址)
    断言("%" not in 地址, "地址栏里没有多余的百分号编码", 地址)

    # ---- 翻到第 2 页
    调.求值("var a=[].slice.call(document.querySelectorAll('.帐页码')).filter("
           "function(x){return x.textContent==='2'})[0]; a && a.click();")
    time.sleep(2.5)
    第2页 = 况(调)
    print(第2页)
    断言(第2页["卡数"] == 24, "第 2 页也是 24 张", 第2页["卡数"])
    断言(第2页["当前页"] == "2", "页码 2 点亮", 第2页["当前页"])
    断言(第2页["第一张编号"] == 第1页["编号们"][0] and False or
         int(第2页["第一张编号"]) > int(第1页["编号们"][2]),
         "第 2 页的编号排在前面那页之后", (第1页["编号们"], 第2页["编号们"]))
    断言("No.25" in 调.求值("document.querySelectorAll('.帐编号')[0].textContent"),
         "第 2 页第一张的编号是 No.25", 调.求值("document.querySelectorAll('.帐编号')[0].textContent"))
    断言(第2页["清单数"] == 419, "翻页以后播放清单还是全部 419 首", 第2页["清单数"])
    断言(第2页["当前编号"] == 第2页["第一张编号"], "翻到第 2 页，唱片机默认摆本页第一首")
    断言(第2页["图已载"] >= 6, "第 2 页封面也加载出来了", 第2页["图已载"])

    # ---- 跨页连播：本页最后一首点「下一首」应该走到第 3 页第一首
    末编号 = 调.求值("(function(){var c=document.querySelectorAll('.歌卡');"
                 "return c[c.length-1].dataset.编号})()")
    调.求值("(function(){var c=document.querySelectorAll('.歌卡');"
           "c[c.length-1].click()})()")
    time.sleep(0.8)
    在末首 = 况(调)["当前编号"]
    断言(在末首 == 末编号, "点到本页最后一首", (在末首, 末编号))
    调.求值("document.getElementById('下一首').click()")
    time.sleep(0.8)
    跨页后 = 况(调)
    断言(跨页后["当前编号"] != 末编号, "下一首确实往前走了（不是卡在本页）", 跨页后["当前编号"])
    断言(跨页后["当前编号"] not in 第2页["编号们"], "下一首走出了当前这一页（连播到第 3 页）",
         (第2页["编号们"], 跨页后["当前编号"]))
    下页首 = json.loads(调.求值(
        "JSON.stringify(JSON.parse(document.getElementById('播放清单数据').textContent)"
        ".slice(48, 51).map(function(x){return String(x.编号)}))"))
    断言(跨页后["当前编号"] == 下页首[0], "下一首正好是清单第 49 条（第 3 页第一首，接得上）",
         (下页首, 跨页后["当前编号"]))

    # ---- 心情索引：服务端筛（链接，不是本地藏卡片）
    断言(第2页["心情链接"][0] == "?", "「全部」指向不带参数的地址", 第2页["心情链接"][:3])
    断言(调.求值("document.querySelectorAll('.帐索引 button').length") == 0,
         "索引贴里没有旧的 button（改成了链接）")

    抓(调, "_临时_验_emo第2页")
finally:
    关(进程, 目录)

# ---- 前缀入口 /zisheng 下也要正常（模板里禁止写死 /emo/ 这种绝对路径）
进程, 目录, 调 = 开(址(前缀入口, "/emo/?页=18"))
try:
    末页 = 况(调)
    print(末页)
    断言(末页["卡数"] == 11, "前缀入口第 18 页是剩下的 11 首", 末页["卡数"])
    断言(末页["当前页"] == "18", "前缀入口页码也对", 末页["当前页"])
    断言(末页["翻页块"], "前缀入口有翻页条")
    图 = 调.求值("(document.querySelector('.歌卡 img')||{}).getAttribute "
            "? document.querySelector('.歌卡 img').getAttribute('src') : ''")
    断言(图.startswith("/zisheng/上传/"), "前缀入口的封面地址带前缀（不会 404）", 图)
finally:
    关(进程, 目录)

# ---- 心情筛选：真的按 ?心情= 筛（服务端），筛不到时给空状态
# 导进来的歌心情都是空的（心情是「那天想说的话」一类的人工标签，不能替用户编），
# 所以这里临时给两首歌打上心情，测完立刻改回去，不留痕迹。
import django  # noqa: E402

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
django.setup()
from 文章.models import 歌曲  # noqa: E402

试的 = list(歌曲.objects.filter(已上架=True).order_by("排序")[:2])
原心情 = [歌.心情 for 歌 in 试的]
for 序, 歌 in enumerate(试的):
    歌.心情 = "深夜"
    歌.save(update_fields=["心情"])
try:
    进程, 目录, 调 = 开(址(入口, "/emo/?心情=深夜"))
    try:
        筛后 = 况(调)
        print(筛后)
        断言(筛后["卡数"] == 2, "按心情筛出 2 首（服务端筛，不是本地藏卡片）", 筛后["卡数"])
        断言(筛后["清单数"] == 419, "筛选不影响播放清单（还是全部 419 首）", 筛后["清单数"])
        断言(any("深夜" in 贴 for 贴 in 筛后["索引贴"]), "索引贴里出现「深夜」这一档", 筛后["索引贴"])
        当前 = 调.求值("(document.querySelector('.帐索引贴.当前')||{}).textContent || ''")
        断言("深夜" in 当前, "「深夜」这一档点亮", 当前)
        断言(挑 := 调.求值(
            "(document.querySelector('.帐目录行.当前 span')||{}).textContent || ''") == "深夜",
            "右侧心情目录也跟着点亮", 挑)
    finally:
        关(进程, 目录)

    进程, 目录, 调 = 开(址(入口, "/emo/?心情=不存在的档"))
    try:
        空 = 况(调)
        提示 = 调.求值("(document.querySelector('.帐空 p')||{}).textContent || ''")
        断言(空["卡数"] == 0, "没有歌的那一档是 0 张", 空["卡数"])
        断言("不存在的档" in 提示, "空状态里点名了是哪一档", 提示)
        断言("全部 419 首" in 调.求值(
            "(document.querySelector('.帐空 small')||{}).textContent || ''"),
            "空状态给了「看全部」的出路")
    finally:
        关(进程, 目录)
finally:
    for 歌, 心情 in zip(试的, 原心情):
        歌.心情 = 心情
        歌.save(update_fields=["心情"])
    print("（试用的心情已改回：%r）" % 原心情)

# ---- 后台「歌单管理」：419 首都在一张表里，能搜、能改排序
from django.contrib.auth.models import User  # noqa: E402
from django.test import Client  # noqa: E402

后台客 = Client(HTTP_HOST="127.0.0.1")
后台客.force_login(User.objects.filter(is_staff=True).first())
回 = 后台客.get("/写/歌单/")
断言(回.status_code == 200, "后台歌单管理 200", 回.status_code)
网页 = 回.content.decode("utf-8", "replace")
断言(网页.count("媒体缩略") == 419, "后台列表把 419 首都列出来了", 网页.count("媒体缩略"))
断言("共 <b>419</b>" in 网页 or "共 <b>419</b>\n" in 网页, "统计上写着共 419 首")
回 = 后台客.get("/写/歌单/?找=" + urllib.parse.quote("朋友"))
断言(回.status_code == 200 and "周华健" in 回.content.decode("utf-8", "replace"),
     "后台能按歌名搜到")
回 = 后台客.get("/写/歌单/?找=" + urllib.parse.quote("周华健"))
断言("没找到" in 回.content.decode("utf-8", "replace"),
     "按歌手搜是搜不到的（后台搜索只匹配歌名，原有行为，没被这次改动波及）")

print("-" * 60)
print("通过 %d，失败 %d" % (总通过, 失败))
sys.exit(0 if 失败 == 0 else 1)
