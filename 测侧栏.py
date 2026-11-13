# -*- coding: utf-8 -*-
"""验证：侧栏在任何窗口尺寸下都不出现滚动条。

用户的硬要求：「右边的登录、我的主页这些，永远不会有滚动条」。
所以这里横扫几十种窗口尺寸，逐一读浏览器算出来的 scrollHeight，
只要有一个超出就报失败。

跑法：python 测侧栏.py [地址]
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
地址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8096/"

# 要扫的窗口尺寸：常见笔记本、外接屏、手机横竖、极端窗口
尺寸们 = [
    (1920, 1080, "24寸屏"),
    (1680, 1050, "22寸屏"),
    (1600, 900, "16:9 小屏"),
    (1536, 864, "笔记本 125%"),
    (1440, 900, "MacBook Air"),
    (1440, 810, "超极本"),
    (1366, 768, "老笔记本"),
    (1280, 800, "13寸"),
    (1280, 720, "720p 笔记本"),
    (1152, 864, "老式 4:3"),
    (1024, 768, "小笔记本"),
    (1024, 600, "上网本"),
    (900, 600, "小窗口"),
    (844, 390, "手机横屏 iPhone"),
    (932, 430, "手机横屏 Pro Max"),
    (667, 375, "手机横屏 SE"),
    (812, 375, "手机横屏 X"),
    (390, 844, "手机竖屏"),
]

通过 = 0
失败 = 0


def 断言(名字, 条件, 附注=None):
    global 通过, 失败
    if 条件:
        通过 += 1
    else:
        失败 += 1
        print("FAIL  " + 名字 + ("  -> " + repr(附注) if 附注 is not None else ""))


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
        for _ in range(500):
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
        return 回.get("result", {}).get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


读取 = """(function(){
  var 侧 = document.querySelector('.侧栏');
  var 主 = document.querySelector('.主区');
  var 根 = document.scrollingElement || document.documentElement;
  if (!侧) return {找不到侧栏: true};
  var 导航项 = 侧.querySelectorAll('.导航项');
  return {
    视口宽: window.innerWidth,
    视口高: window.innerHeight,
    侧栏可视高: 侧.clientHeight,
    侧栏内容高: 侧.scrollHeight,
    侧栏溢出: 侧.scrollHeight - 侧.clientHeight,
    侧栏overflowY: getComputedStyle(侧).overflowY,
    导航项数: 导航项.length,
    最后一个导航项可见: (function(){
      if (!导航项.length) return null;
      var 末 = 导航项[导航项.length - 1];
      var r = 末.getBoundingClientRect();
      var 侧框 = 侧.getBoundingClientRect();
      return r.bottom <= 侧框.bottom + 1 && r.top >= 侧框.top - 1;
    })(),
    整页能滚: 根.scrollHeight > window.innerHeight + 1,
    主区溢出: 主 ? 主.scrollHeight - 主.clientHeight : 0
  };
})()"""

print("=" * 78)
端口 = 找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-侧栏-%d" % 端口)
if os.path.isdir(目录):
    shutil.rmtree(目录, ignore_errors=True)

进程 = subprocess.Popen(
    [
        浏览器,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--user-data-dir=" + 目录,
        "--remote-debugging-port=%d" % 端口,
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1920,1080",
        地址,
    ],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

try:
    if not 等端口(端口):
        print("浏览器没起来")
        raise SystemExit(1)
    time.sleep(4)

    with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
        页们 = json.loads(回应.read().decode("utf-8"))
    候选 = [
        一 for 一 in 页们
        if 一.get("type") == "page" and not (一.get("url") or "").startswith("edge://")
    ]
    调 = 调试器(候选[0]["webSocketDebuggerUrl"])

    print("%-16s %-12s %-10s %-10s %s" % ("尺寸", "说明", "侧栏可视", "侧栏内容", "结果"))
    print("-" * 78)
    for 宽, 高, 说明 in 尺寸们:
        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 宽 < 700},
        )
        time.sleep(0.65)
        信 = 调.求值(读取) or {}
        溢出 = 信.get("侧栏溢出", 0)
        末项好 = 信.get("最后一个导航项可见")
        导航全 = 信.get("导航项数", 0) >= 7
        好 = 溢出 <= 1 and 末项好 and 导航全
        print(
            "%-16s %-12s %-10s %-10s %s"
            % (
                "%dx%d" % (宽, 高),
                说明,
                信.get("侧栏可视高"),
                信.get("侧栏内容高"),
                "OK" if 好 else "溢出 %d px" % 溢出,
            )
        )
        断言("%dx%d 侧栏不滚" % (宽, 高), 好, 信.get("侧栏溢出"))
        断言("%dx%d 导航 7 项都在" % (宽, 高), 导航全, 信.get("导航项数"))
        断言("%dx%d 整页不滚" % (宽, 高), 信.get("整页能滚") is False, 信.get("整页能滚"))

    调.关()
finally:
    try:
        进程.kill()
    except Exception:
        pass
    time.sleep(0.5)
    shutil.rmtree(目录, ignore_errors=True)

print("-" * 78)
print("通过 %d，失败 %d（共 %d 个尺寸 × 3 项检查）" % (通过, 失败, len(尺寸们)))
print("=" * 78)
sys.exit(0 if 失败 == 0 else 1)
