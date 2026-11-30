# -*- coding: utf-8 -*-
"""验证后台侧栏折叠交互（真浏览器里点，不靠猜）。

测什么：
    1. 默认只有「当前页所在那一组」展开（其余收着）
    2. 点标题能展开 / 再点能收起（手风琴：开了新的，旧的要收）
    3. 换页到别的栏目，默认展开的组跟着换
    4. 手机宽度下抽屉整块贴满高度（不能短一截，露出背后页面）
    5. 侧栏底部「进入前台 / 退出登录」在任何尺寸下都在可视区内

跑法：
    python 测折叠.py http://127.0.0.1:8099
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request

浏览器 = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"

import 配置 as 本机配置
用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]

通过 = 0
失败 = 0


def 判(条件, 说明):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("  ✓ " + 说明)
    else:
        失败 += 1
        print("  ✗ " + 说明)


def 找空闲端口():
    with socket.socket() as 套:
        套.bind(("127.0.0.1", 0))
        return 套.getsockname()[1]


def 等端口(端口, 秒数=25):
    for _ in range(秒数 * 4):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % 端口, timeout=2):
                return True
        except Exception:
            time.sleep(0.25)
    return False


class 调试器:
    def __init__(self, 地址):
        主机端口 = 地址.split("/")[2]
        主机, 端口号 = 主机端口.split(":")
        路径 = "/" + "/".join(地址.split("/")[3:])
        self.套 = socket.create_connection((主机, int(端口号)), timeout=60)
        键 = base64.b64encode(os.urandom(16)).decode()
        握手 = (
            "GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (路径, 主机端口, 键)
        )
        self.套.sendall(握手.encode())
        self.套.settimeout(120)
        if b"101" not in self.套.recv(4096):
            raise RuntimeError("握手失败")
        self.下一个 = 1

    def 发(self, 文本):
        数据 = 文本.encode("utf-8")
        掩码 = os.urandom(4)
        if len(数据) < 126:
            头 = bytes([0x81, 0x80 | len(数据)])
        elif len(数据) < 65536:
            头 = bytes([0x81, 0xFE]) + struct.pack(">H", len(数据))
        else:
            头 = bytes([0x81, 0xFF]) + struct.pack(">Q", len(数据))
        遮蔽 = bytes(字节 ^ 掩码[序号 % 4] for 序号, 字节 in enumerate(数据))
        self.套.sendall(头 + 掩码 + 遮蔽)

    def 收(self):
        头 = self.套.recv(2)
        if len(头) < 2:
            return ""
        长度 = 头[1] & 0x7F
        if 长度 == 126:
            长度 = struct.unpack(">H", self.套.recv(2))[0]
        elif 长度 == 127:
            长度 = struct.unpack(">Q", self.套.recv(8))[0]
        块 = b""
        while len(块) < 长度:
            块 += self.套.recv(长度 - len(块))
        return 块.decode("utf-8", "replace")

    def 命令(self, 方法, 参数=None):
        编号 = self.下一个
        self.下一个 += 1
        体 = {"id": 编号, "method": 方法}
        if 参数:
            体["params"] = 参数
        self.发(json.dumps(体))
        for _ in range(600):
            回包 = self.收()
            if not 回包:
                continue
            try:
                数据 = json.loads(回包)
            except Exception:
                continue
            if 数据.get("id") == 编号:
                return 数据
        return None

    def 求值(self, 表达式):
        回 = self.命令(
            "Runtime.evaluate",
            {"expression": 表达式, "returnByValue": True, "awaitPromise": True},
        )
        if not 回:
            return None
        res = 回.get("result", {})
        if "exceptionDetails" in res:
            return "异常: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:400]
        return res.get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


# 读出当前哪些组是展开的
# 组名取值要兼顾两种来源：新模板带 data-组，旧模板（线上缓存未刷新时）
# 没有这个属性，改动由 后台.js 运行时补上 —— 但补的是 dataset.组，
# 属性名会变成 data-组，所以这里统一优先 dataset，再退回标题文字。
读状态 = """(function(){
  var 开 = [], 关 = [];
  document.querySelectorAll('.后导航 .导航组').forEach(function(组){
    var 标 = 组.querySelector('.后导航标');
    var 名 = 组.dataset.组 || (标 ? 标.textContent.trim() : '(无名)');
    if (组.classList.contains('展开')) 开.push(名); else 关.push(名);
  });
  var 标们 = [];
  document.querySelectorAll('.后导航 .后导航标').forEach(function(标){
    标们.push({名: 标.textContent.trim(), 可展开: 标.getAttribute('aria-expanded')});
  });
  return {展开: 开, 收起: 关, 标: 标们};
})()"""

# 底部按钮 + 抽屉几何
读几何 = """(function(){
  var 侧 = document.querySelector('.后侧栏');
  var 底 = document.querySelector('.后侧底');
  var 视高 = window.innerHeight;
  var sb = 侧.getBoundingClientRect();
  var db = 底 ? 底.getBoundingClientRect() : null;
  return {
    视高: 视高,
    侧: {上: Math.round(sb.top), 下: Math.round(sb.bottom), 高: Math.round(sb.height),
         滚高: 侧.scrollHeight, 可滚高: 侧.clientHeight},
    底: db ? {上: Math.round(db.top), 下: Math.round(db.bottom),
              在屏内: db.top >= 0 && db.bottom <= 视高 + 1} : null
  };
})()"""


def 点标题(调, 序号):
    return 调.求值(
        "(function(){var 标=document.querySelectorAll('.后导航 .后导航标')[%d];"
        "标.click();return 1;})()" % 序号
    )


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-测折叠-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1920,1080",
            基址 + "/写/登录/",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return 1
        time.sleep(4)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候 = [x for x in 页们 if x.get("type") == "page" and not (x.get("url") or "").startswith("edge://")]
        调 = 调试器(候[0]["webSocketDebuggerUrl"])
        调.命令("Emulation.setDeviceMetricsOverride",
                 {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(用户名), json.dumps(密码))
        )
        time.sleep(4)

        # ---------------- 1. 首页：默认展开「写作」
        print("【1】后台首页（后台栏目=首页）")
        调.求值("location.href = %s" % json.dumps(基址 + "/写/"))
        time.sleep(3.5)
        态 = 调.求值(读状态)
        判(isinstance(态, dict) and 态.get("展开") == ["写作"],
           "默认只展开「写作」组，实际：%s" % (态.get("展开") if isinstance(态, dict) else 态))
        判(len(态.get("收起") or []) == 6, "其余 6 组都收着")

        几 = 调.求值(读几何)
        判(几["侧"]["滚高"] <= 几["侧"]["可滚高"] + 1, "侧栏不溢出（滚高 %s ≤ 可视 %s）"
           % (几["侧"]["滚高"], 几["侧"]["可滚高"]))
        判(几["底"] and 几["底"]["在屏内"], "「进入前台 / 退出登录」在可视区内")

        # ---------------- 2. 点开「多媒体」
        print("【2】点「多媒体」标题")
        点标题(调, 3)
        time.sleep(0.5)
        态 = 调.求值(读状态)
        判(态.get("展开") == ["多媒体"], "点开后只剩「多媒体」展开（手风琴），实际：%s" % 态.get("展开"))
        项数 = 调.求值(
            "(function(){"
            "var 组们=document.querySelectorAll('.后导航 .导航组');"
            "for(var i=0;i<组们.length;i++){"
            "  var 标=组们[i].querySelector('.后导航标');"
            "  var 名=组们[i].dataset.组||(标?标.textContent.trim():'');"
            "  if(名==='多媒体'){"
            "    var 包=组们[i].querySelector('.导航项们');"
            "    return (包||组们[i]).querySelectorAll('.后导航项').length;"
            "  }"
            "}"
            "return -1;})()"
        )
        判(项数 == 7, "「多媒体」展开后有 7 个入口可见（实际 %s）" % 项数)
        几 = 调.求值(读几何)
        判(几["侧"]["滚高"] <= 几["侧"]["可滚高"] + 1,
           "展开 7 项后仍不溢出（滚高 %s / 可视 %s）" % (几["侧"]["滚高"], 几["侧"]["可滚高"]))
        判(几["底"] and 几["底"]["在屏内"], "底部按钮依旧在屏内")

        # ---------------- 3. 再点一次收起
        print("【3】再点「多媒体」标题（收起）")
        点标题(调, 3)
        time.sleep(0.5)
        态 = 调.求值(读状态)
        判(态.get("展开") == [], "再点一次就收起，实际：%s" % 态.get("展开"))

        # ---------------- 4. 换页：默认展开的组跟着换
        print("【4】跳到「附件管理」（后台栏目=附件，属于站点组）")
        调.求值("location.href = %s" % json.dumps(基址 + "/写/附件/"))
        time.sleep(3.5)
        态 = 调.求值(读状态)
        判(态.get("展开") == ["站点"], "默认展开换成「站点」，实际：%s" % 态.get("展开"))
        选中在组内 = 调.求值(
            "(function(){var 项=document.querySelector('.后导航项.选中');"
            "if(!项)return '没有选中项';"
            "var 组=项.closest('.导航组');"
            "return (组.dataset.组||'')+' / 可见='+(组.classList.contains('展开'))+' / 字='+项.textContent.trim();})()"
        )
        判("可见=true" in str(选中在组内), "当前页的菜单项在展开的组里：%s" % 选中在组内)

        # ---------------- 5. 手机宽度
        print("【5】手机宽度 390x844：抽屉形态")
        调.命令("Emulation.setDeviceMetricsOverride",
                 {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
        time.sleep(1.2)
        调.求值("location.reload()")
        time.sleep(4)
        几 = 调.求值(读几何)
        判(几["侧"]["上"] <= 1 and 几["侧"]["高"] >= 几["视高"] - 2,
           "抽屉贴满整屏高（上 %s，高 %s，视口 %s）" % (几["侧"]["上"], 几["侧"]["高"], 几["视高"]))
        判(几["底"] and 几["底"]["在屏内"], "手机抽屉底部按钮在屏内")

        # 手机打开抽屉
        调.求值("document.querySelector('.顶菜单').click()")
        time.sleep(0.8)
        开 = 调.求值("document.querySelector('.后台体').classList.contains('菜单开着')")
        判(开 is True, "点汉堡键能拉开抽屉")
        几 = 调.求值(读几何)
        判(几["侧"]["上"] <= 1, "抽屉拉出来后仍贴顶（上 %s）" % 几["侧"]["上"])
        判(几["底"] and 几["底"]["在屏内"], "抽屉拉出来后底部按钮仍在屏内")
        态 = 调.求值(读状态)
        判(len(态.get("展开") or []) == 1, "手机上同样只展开一组：%s" % 态.get("展开"))

        调.关()
        print()
        print("=" * 50)
        print("通过 %d 项，失败 %d 项" % (通过, 失败))
        print("=" * 50)
        return 0 if 失败 == 0 else 1
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(主函数())
