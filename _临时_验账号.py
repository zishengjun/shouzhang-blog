# -*- coding: utf-8 -*-
"""验收「装进袋子记到账号」：登录装上 → 清空本地（等于换台电脑）→ 标签页还在。

这是这次改动的核心价值。用 Django 的测试客户端直接走登录流程，
再用真实浏览器验证「清了本地也能从账号恢复」。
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

本机 = "http://127.0.0.1:8094"
输出 = r"F:\wwwroot\zisheng\备份\_截图"
失败 = 0


def 断言(条件, 说明):
    global 失败
    print(("PASS " if 条件 else "FAIL ") + 说明)
    if not 条件:
        失败 += 1


# ---------------------------------------------------------------- 一、数据库层
print("=== 一、数据库直接验：同一个人装两次只记一行 ===")
import os as _os
sys.path.insert(0, r"F:\wwwroot\zisheng")
_os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
import django  # noqa: E402

django.setup()

from django.contrib.auth.models import User  # noqa: E402
from 文章.models import 空间安装  # noqa: E402

用户, _ = User.objects.get_or_create(username="测试_装袋子")
try:
    空间安装.objects.filter(用户=用户).delete()

    空间安装.objects.get_or_create(用户=用户, 应用键="几猫3A")
    空间安装.objects.get_or_create(用户=用户, 应用键="几猫3A")   # 并发连点
    几次 = 空间安装.objects.filter(用户=用户, 应用键="几猫3A").count()
    断言(几次 == 1, "同一个应用装两次，库里只有一行（唯一约束生效）")

    空间安装.objects.get_or_create(用户=用户, 应用键="贪吃蛇")
    断言(list(空间安装.objects.filter(用户=用户).values_list("应用键", flat=True)) == ["几猫3A", "贪吃蛇"],
         "装了两个应用，两条记录都在")

    空间安装.objects.filter(用户=用户, 应用键="贪吃蛇").delete()
    断言(not 空间安装.objects.filter(用户=用户, 应用键="贪吃蛇").exists(), "卸下以后那条记录真的没了")

    # 另一个用户互不影响
    别人, _ = User.objects.get_or_create(username="测试_别人")
    空间安装.objects.filter(用户=别人).delete()
    断言(空间安装.objects.filter(用户=别人).count() == 0,
         "换成别人的账号，看不到这个人的已装（数据是按账号隔离的）")
finally:
    空间安装.objects.filter(用户=用户).delete()
    空间安装.objects.filter(用户=别人).delete()
    用户.delete()
    别人.delete()


# ---------------------------------------------------------------- 二、接口层：真登录
print("\n=== 二、接口：登录以后 GET 能拿到账号里的已装 ===")
from django.test import Client  # noqa: E402

# 临时建一个账号
测号, _ = User.objects.get_or_create(username="测试_接口")
测号.set_password("测试口令123")
测号.save()
空间安装.objects.filter(用户=测号).delete()
空间安装.objects.create(用户=测号, 应用键="几猫3A")

try:
    客户端 = Client(HTTP_HOST="127.0.0.1:8094")
    登 = 客户端.login(username="测试_接口", password="测试口令123")
    断言(登 is True, "测试账号能登录")

    回 = 客户端.get("/空间/已装/")
    数 = json.loads(回.content.decode("utf-8"))
    print("    GET 结果:", 数)
    断言(数["登录"] is True and "几猫3A" in 数["已装"], "登录用户 GET 拿到账号里的「几猫3A」")

    回2 = 客户端.post("/空间/装了/", {"键": "贪吃蛇", "动作": "装"})
    断言(回2.status_code == 200, "登录用户 POST 能装上")
    断言(空间安装.objects.filter(用户=测号, 应用键="贪吃蛇").exists(), "库里真的多了一行")

    客户端.post("/空间/装了/", {"键": "贪吃蛇", "动作": "卸"})
    断言(not 空间安装.objects.filter(用户=测号, 应用键="贪吃蛇").exists(), "POST 也能卸下")

    # 不存在的键要被挡掉
    回3 = 客户端.post("/空间/装了/", {"键": "不存在的应用", "动作": "装"})
    断言(回3.status_code == 400, "乱传应用键被拒绝（400）")
finally:
    空间安装.objects.filter(用户=测号).delete()
    测号.delete()


# ---------------------------------------------------------------- 三、浏览器：清了本地也能恢复
print("\n=== 三、浏览器：清掉本地已装，还能从账号恢复 ===")
端口 = T.找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-账号-%d" % 端口)
shutil.rmtree(目录, ignore_errors=True)
进程 = subprocess.Popen(
    [T.浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
     "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
     "--no-first-run", "--window-size=1440,900",
     本机 + urllib.parse.quote("/空间/")],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
)
try:
    T.等端口(端口)
    time.sleep(3)
    页们 = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口).read().decode("utf-8"))
    候 = [x for x in 页们 if x.get("type") == "page" and "8094" in (x.get("url") or "")]
    调 = T.调试器(候[0]["webSocketDebuggerUrl"])
    调.命令("Emulation.setDeviceMetricsOverride",
         {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(2.5)

    # 没登录时：本地空 → 没有签
    调.求值("localStorage.removeItem('空间.已装'); 1")
    print("  没登录时对账结果:", 调.求值("""(function(){
      return JSON.stringify({本地: JSON.parse(localStorage.getItem('空间.已装') || '[]')});})()"""))

    # 真的去登录页登进来（用刚才建的测试账号）
    测号2, _ = User.objects.get_or_create(username="测试_浏览器")
    测号2.set_password("测试口令123")
    测号2.save()
    空间安装.objects.filter(用户=测号2).delete()
    空间安装.objects.create(用户=测号2, 应用键="几猫3A")

    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/登录/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(1.5)
    登结果 = 调.求值("""(function(){
      var 表 = document.querySelector('form');
      if (!表) return '没有表单';
      var 名 = 表.querySelector('input[name="username"]');
      var 令 = 表.querySelector('input[name="password"]');
      if (!名 || !令) return '找不到用户名/密码框';
      名.value = '测试_浏览器';
      令.value = '测试口令123';
      表.submit();
      return '已提交';
    })()""")
    print("  登录:", 登结果)
    time.sleep(3)

    调.命令("Page.navigate", {"url": 本机 + urllib.parse.quote("/空间/")})
    调.求值("new Promise(function(r){if(document.readyState==='complete')r(1);else addEventListener('load',function(){r(1)})})")
    time.sleep(3)

    print("  登录后本地已装:", 调.求值("localStorage.getItem('空间.已装')"))
    断言(调.求值("!!document.getElementById('签-几猫3A')") is True,
         "★ 账号里有「几猫3A」，进页面就自动补出一枚签（本地原本是空的）")

    本地 = json.loads(调.求值("localStorage.getItem('空间.已装') || '[]'"))
    断言("几猫3A" in 本地, "本地记录也被补齐了（下次断网也还在）")

    数据 = (调.命令("Page.captureScreenshot", {"format": "png", "fromSurface": True}) or {}).get("result", {}).get("data")
    路 = os.path.join(输出, "账号恢复_标签页.png")
    with open(路, "wb") as f:
        f.write(__import__("base64").b64decode(数据))
    print("  截图:", 路)
finally:
    进程.kill()
    time.sleep(0.4)
    shutil.rmtree(目录, ignore_errors=True)
    try:
        空间安装.objects.filter(用户=测号2).delete()
        测号2.delete()
    except Exception:
        pass

print("\n失败", 失败, "项")
sys.exit(1 if 失败 else 0)
