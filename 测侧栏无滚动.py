# -*- coding: utf-8 -*-
"""验证：侧栏不出现滚动条，也不含分类列表。

为什么专门写这个：
    「左侧栏不能有滚动条」是反复强调的要求。之前为了给分类腾地方，
    我给 .导航 加了 overflow-y: auto，结果侧栏多出一条滚动条 —— 方向就错了。
    正确的做法是分类根本不进侧栏。这个脚本把结论固化成断言，
    以后再有人往里塞东西会立刻失败。

判据（直接读浏览器算出来的值，不靠眼睛）：
    · 侧栏 scrollHeight <= clientHeight   —— 内容没超出
    · 导航区 scrollHeight <= clientHeight —— 导航自己也不滚
    · 侧栏里不存在 .侧栏分类 / .数目

跑法（在 F:\\wwwroot\\zisheng 里，先确保站点在跑）：
    python 测侧栏无滚动.py http://127.0.0.1:8094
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
基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8094"

# 每种页面都要检查：不同页面的侧栏内容可能不一样（首页曾经藏分类）
页面们 = [
    ("/", "首页"),
    ("/文章/", "文章列表"),
    ("/动态/", "动态"),
    ("/emo/", "emo"),
    ("/关于/", "关于"),
    ("/商店/", "商店"),
    ("/文章/hello-world/", "文章详情"),
    ("/分类/前端/", "分类页"),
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
        print("FAIL  " + 名字 + ("  -> " + repr(附注)[:200] if 附注 is not None else ""))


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
            return "异常: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:200]
        return res.get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


读取侧栏 = """(function(){
  var 侧 = document.querySelector('.侧栏');
  var 导 = document.querySelector('.导航');
  if (!侧) return {找不到侧栏: true};
  var 侧样式 = getComputedStyle(侧);
  var 导样式 = 导 ? getComputedStyle(导) : null;
  return {
    侧栏内容高: 侧.scrollHeight,
    侧栏可视高: 侧.clientHeight,
    侧栏能滚: 侧.scrollHeight > 侧.clientHeight + 1,
    侧栏overflowY: 侧样式.overflowY,
    导航内容高: 导 ? 导.scrollHeight : 0,
    导航可视高: 导 ? 导.clientHeight : 0,
    导航能滚: 导 ? 导.scrollHeight > 导.clientHeight + 1 : false,
    导航overflowY: 导样式 ? 导样式.overflowY : null,
    有分类块: !!document.querySelector('.侧栏分类'),
    有数目: !!document.querySelector('.数目'),
    导航项数: document.querySelectorAll('.导航项').length,
    有写作后台: !!document.querySelector('.侧栏小字')
  };
})()"""


def 主函数():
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
            "--window-size=1440,900",
            基址 + "/",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return 1
        time.sleep(4)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候选 = [
            一
            for 一 in 页们
            if 一.get("type") == "page" and not (一.get("url") or "").startswith("edge://")
        ]
        调 = 调试器(候选[0]["webSocketDebuggerUrl"])
        # 用最常见的笔记本尺寸，1440x900
        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False},
        )

        print("=" * 64)
        for 路径, 名字 in 页面们:
            调.求值("location.href = %s" % json.dumps(基址 + 路径))
            time.sleep(2.2)
            for _ in range(20):
                if 调.求值("!!document.querySelector('.侧栏')"):
                    break
                time.sleep(0.2)

            信 = 调.求值(读取侧栏) or {}
            断言(
                "%s：侧栏没有滚动条（内容 %s ≤ 可视 %s）"
                % (名字, 信.get("侧栏内容高"), 信.get("侧栏可视高")),
                信.get("侧栏能滚") is False,
                信,
            )
            断言(
                "%s：导航区不单独滚（%s ≤ %s）"
                % (名字, 信.get("导航内容高"), 信.get("导航可视高")),
                信.get("导航能滚") is False,
                信,
            )
            断言("%s：没有分类块" % 名字, 信.get("有分类块") is False, 信)
            断言("%s：没有分类计数" % 名字, 信.get("有数目") is False, 信)
            断言(
                "%s：7 个导航项都在" % 名字,
                信.get("导航项数") == 7,
                信.get("导航项数"),
            )
            断言("%s：底部「写作后台」在" % 名字, 信.get("有写作后台") is True, 信)

        # 再压一次：极矮的屏幕也不该滚
        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1440, "height": 620, "deviceScaleFactor": 1, "mobile": False},
        )
        调.求值("location.href = %s" % json.dumps(基址 + "/文章/"))
        time.sleep(2.5)
        信 = 调.求值(读取侧栏) or {}
        断言(
            "矮屏 620px：侧栏仍不滚（%s ≤ %s）"
            % (信.get("侧栏内容高"), 信.get("侧栏可视高")),
            信.get("侧栏能滚") is False,
            信,
        )

        调.关()
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.5)
        shutil.rmtree(目录, ignore_errors=True)

    print("-" * 64)
    print("通过 %d，失败 %d" % (通过, 失败))
    print("=" * 64)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
