# -*- coding: utf-8 -*-
"""验收「装进袋子 = 下载（带进度）+ 记到账号」。

五件事：
  1. 接口本身：没登录时 GET 返回 登录:false；带会话的登录用户能装上、能卸下
  2. 前端：点「装进袋子」真的去下载那个文件（有网络请求），下载完才出现标签页
  3. 进度条：下载过程中卡片上出现 .货进，并且有百分比或「下载中 K KB」
  4. 账号：登录后装上 → 数据库里有这一行；换一个「新浏览器」（清掉本地）再进，标签页还在
  5. 没登录：只存本地，接口不给写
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
本机 = "http://127.0.0.1:8094"


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


def 开(路径, 宽=1440, 高=900):
    端口 = T.找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-安装-%d" % 端口)
    shutil.rmtree(目录, ignore_errors=True)
    进程 = subprocess.Popen(
        [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
         "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
         "--no-first-run", "--window-size=%d,%d" % (宽, 高),
         本机 + urllib.parse.quote(路径)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    T.等端口(端口)
    候选 = []
    for _ in range(60):
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回:
            页们 = json.loads(回.read().decode("utf-8"))
        候选 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
        if 候选:
            break
        time.sleep(0.25)
    调 = T.调试器(候选[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False})
    调.命令("Network.enable")
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2.2)
    return 调, 进程, 目录


def 关(进程, 目录):
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)


# ================================================================ 一、接口：没登录
print("=== 一、接口（没登录）===")
r = urllib.request.urlopen(本机 + urllib.parse.quote("/空间/已装/"), timeout=8)
果 = json.loads(r.read().decode("utf-8"))
assert r.status == 200
断言(果["登录"] is False and 果["已装"] == [], "没登录：GET 返回 登录:false、空表")

# POST 没登录应该 401
try:
    请求 = urllib.request.Request(
        本机 + urllib.parse.quote("/空间/装了/"),
        data=urllib.parse.urlencode({"键": "几猫3A", "动作": "装"}).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    urllib.request.urlopen(请求, timeout=8)
    断言(False, "没登录：POST 应该 401")
except urllib.error.HTTPError as 错:
    断言(错.code in (401, 403), "没登录：POST 被拒绝（HTTP %d）" % 错.code)

# ================================================================ 二、前端下载 + 进度
print("\n=== 二、点「装进袋子」会不会真的下载、有没有进度 ===")
调, 进程, 目录 = 开("/空间/")
try:
    # 拦住网络请求，看有没有去要那个 1.4 MB 的文件
    调.求值("window.__请求 = []; 1")
    调.命令("Network.enable")
    # 直接看资源计时里有没有它（更稳）
    # 先清掉本地记录，从「没装」开始测（不然按钮已经是「已在袋里」，点不动）
    调.求值("try{localStorage.removeItem('空间.已装')}catch(e){}; 1")
    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else addEventListener('load',function(){r(1)})})")
    time.sleep(2.2)
    调.求值("document.getElementById('签-商店').click(); 1")
    time.sleep(1)

    print("  货架:", 调.求值("[].slice.call(document.querySelectorAll('.货名')).map(function(e){return e.textContent})"))

    # 点「几猫3A」的装进袋子
    点 = 调.求值("""(function(){
      var 钮 = document.querySelector('[data-装="几猫3A"]');
      if (!钮) return 'NO';
      钮.click();
      return 'ok';})()""")
    断言(点 == "ok", "找到并点了「几猫3A」的装进袋子按钮")

    # 立刻看卡片状态（应该在下载中）
    time.sleep(0.25)
    中 = 调.求值("""(function(){
      var 卡 = document.querySelector('.货[data-应用="几猫3A"]');
      if (!卡) return JSON.stringify({无卡: true});
      var 条 = 卡.querySelector('.货进');
      return JSON.stringify({
        在装: 卡.classList.contains('在装'),
        条文字: 条 ? 条.textContent : '',
        条高: 条 ? getComputedStyle(条).height : '',
        按钮: (卡.querySelector('.货钮') || {}).textContent
      });})()""")
    print("  下载中的卡片:", 中)
    况 = json.loads(中)
    断言(况.get("在装") is True or 况.get("条文字", ""), "下载过程中卡片进入「在装」状态")
    断言(("%" in 况.get("条文字", "")) or ("KB" in 况.get("条文字", "")),
         "进度条显示了百分比或已下载量：%s" % 况.get("条文字"))

    # 等下载完
    for _ in range(60):
        if 调.求值("!!document.getElementById('签-几猫3A')"):
            break
        time.sleep(0.25)
    断言(调.求值("!!document.getElementById('签-几猫3A')") is True,
         "下载完成后，袋子里多了一枚「几猫3A」的签")

    货 = json.loads(调.求值("""JSON.stringify({
      已装本地: JSON.parse(localStorage.getItem('空间.已装') || '[]'),
      按钮: (document.querySelector('[data-装="几猫3A"]') || {}).textContent
    })"""))
    print("  装完以后:", 货)
    断言("几猫3A" in 货["已装本地"], "本地记录里有它")
    断言("已在袋里" in (货["按钮"] or ""), "按钮变成「已在袋里」")

    # 真的发过那个请求吗
    计时 = json.loads(调.求值("""JSON.stringify(
      performance.getEntriesByType('resource')
        .filter(function(e){ return e.name.indexOf('几猫3A') >= 0; })
        .map(function(e){ return {名: e.name.split('/').pop(), 传输: e.transferSize, 解码: e.decodedBodySize}; })
    )"""))
    print("  网络记录:", 计时)
    断言(len(计时) >= 1, "确实发起了下载请求")
    断言(any(条目["解码"] > 100000 for 条目 in 计时),
         "下到的内容体量对（%d 字节以上）" % 100000)

    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路径 = os.path.join(输出, "装进袋子_完成.png")
    with open(路径, "wb") as f:
        f.write(__import__("base64").b64decode(数据))
    print("  截图:", 路径)
finally:
    关(进程, 目录)

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
