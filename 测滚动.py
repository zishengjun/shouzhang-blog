# -*- coding: utf-8 -*-
"""验证：整站视口不滚，只有主区内部滚。

判据直接读浏览器算出来的结果，不靠眼睛：
  · document.scrollingElement.scrollHeight 应该 <= 视口高（说明视口不滚）
  · 主区的 scrollHeight 可以 > clientHeight（说明它内部滚，这是对的）

跑法：python 测滚动.py [地址]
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

# 要检查的页面
页面们 = [
    ("/", "首页"),
    ("/文章/", "文章列表"),
    ("/文章/hello-world/", "文章详情"),
    ("/动态/", "动态"),
    ("/关于/", "关于"),
    ("/商店/", "商店"),
]

通过 = 0
失败 = 0


def 断言(名字, 条件, 附注=None):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("PASS  " + 名字)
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

    def 求值(self, 表达式):
        编号 = self.下一个
        self.下一个 += 1
        self.发(
            json.dumps(
                {
                    "id": 编号,
                    "method": "Runtime.evaluate",
                    "params": {"expression": 表达式, "returnByValue": True, "awaitPromise": True},
                }
            )
        )
        for _ in range(400):
            回包 = self.收()
            if not 回包:
                continue
            try:
                数据 = json.loads(回包)
            except Exception:
                continue
            if 数据.get("id") != 编号:
                continue
            return 数据.get("result", {}).get("result", {}).get("value")
        return None

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


读取滚动信息 = """(function(){
  var 根 = document.scrollingElement || document.documentElement;
  var 主 = document.querySelector('.主区');
  var 侧 = document.querySelector('.侧栏');
  return {
    视口高: window.innerHeight,
    文档高: 根.scrollHeight,
    文档能滚: 根.scrollHeight > window.innerHeight + 1,
    主区高: 主 ? 主.clientHeight : 0,
    主区内容高: 主 ? 主.scrollHeight : 0,
    主区能滚: 主 ? 主.scrollHeight > 主.clientHeight + 1 : false,
    侧栏高: 侧 ? 侧.clientHeight : 0,
    侧栏内容高: 侧 ? 侧.scrollHeight : 0,
    body溢出: getComputedStyle(document.body).overflow,
    html溢出: getComputedStyle(document.documentElement).overflow,
    有大标题: !!document.querySelector('.大标题'),
    大标题阴影: (function(){
      var t = document.querySelector('.大标题');
      return t ? getComputedStyle(t).textShadow.slice(0, 60) : null;
    })(),
    有天空带: !!document.querySelector('.天空带'),
    云数: document.querySelectorAll('.云').length,
    有头像下字: !!document.querySelector('.头像下字'),
    横幅字: (document.querySelector('.头像下字') || {}).textContent || ''
  };
})()"""

print("=" * 70)
端口 = 找空闲端口()
目录 = os.path.join(os.environ["TEMP"], "edge-滚动-%d" % 端口)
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
        "--window-size=1440,900",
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

    for 路径, 名字 in 页面们:
        调.求值("location.href = %s" % json.dumps(地址.rstrip("/") + 路径))
        time.sleep(2.6)
        信 = 调.求值(读取滚动信息) or {}
        文档能滚 = 信.get("文档能滚")
        断言(
            "%s：整页不滚（文档高 %s ≤ 视口 %s）"
            % (名字, 信.get("文档高"), 信.get("视口高")),
            文档能滚 is False,
            信,
        )

    # 回到首页检查视觉细节（等久一点，确保页面真的换过来了）
    调.求值("location.href = %s" % json.dumps(地址))
    time.sleep(3.2)
    for _ in range(20):
        有 = 调.求值("!!document.querySelector('.大标题')")
        if 有:
            break
        time.sleep(0.3)

    调.求值("window.scrollTo(0,0)")
    time.sleep(0.4)
    信 = 调.求值(读取滚动信息) or {}
    print("  [调试] 大标题存在:", 信.get("有大标题"), " 地址:", 调.求值("location.pathname"))

    断言("首页有发光大标题", 信.get("有大标题") is True, 信.get("有大标题"))
    阴影 = 信.get("大标题阴影") or ""
    断言("大标题有光晕（多层 text-shadow）", 阴影.count("px") >= 3 or "rgba" in 阴影, 阴影)
    断言("侧栏有天空带", 信.get("有天空带") is True)
    断言("天空带里有云", (信.get("云数") or 0) >= 2, 信.get("云数"))
    断言("头像下方有小字", 信.get("有头像下字") is True, 信.get("横幅字"))
    断言("头像下字不为空", bool((信.get("横幅字") or "").strip()), 信.get("横幅字"))

    调.关()
finally:
    try:
        进程.kill()
    except Exception:
        pass
    time.sleep(0.5)
    shutil.rmtree(目录, ignore_errors=True)

print("-" * 70)
print("通过 %d，失败 %d" % (通过, 失败))
print("=" * 70)
sys.exit(0 if 失败 == 0 else 1)
