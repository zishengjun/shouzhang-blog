# -*- coding: utf-8 -*-
"""给页面截个图，好看效果。

用 CDP 而不是 --screenshot：新版 Edge 的 --screenshot 经常截到空白，
CDP 能等到字体、图片都加载完再截。

跑法：
    python 截图.py http://127.0.0.1:8090/ 桌面
    python 截图.py http://127.0.0.1:8090/ 手机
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

尺寸 = {
    "桌面": (1440, 900),
    "宽屏": (1920, 1080),
    "笔记本": (1366, 768),
    "手机竖": (390, 844),
    "手机横": (844, 390),
    "平板横": (1024, 768),
}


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
        return 回.get("result", {}).get("result", {}).get("value")

    def 关(self):
        try:
            self.套.close()
        except Exception:
            pass


def 截(地址, 名字, 宽, 高, 输出):
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-截图-%d" % 端口)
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
            "--force-device-scale-factor=1",
            "--window-size=%d,%d" % (宽, 高),
            地址,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not 等端口(端口):
            print("浏览器没起来")
            return False
        time.sleep(4)
        with urllib.request.urlopen("http://127.0.0.1:%d/json" % 端口, timeout=10) as 回应:
            页们 = json.loads(回应.read().decode("utf-8"))
        候选 = [
            一 for 一 in 页们
            if 一.get("type") == "page" and not (一.get("url") or "").startswith("edge://")
        ]
        if not 候选:
            print("找不到页面")
            return False

        调 = 调试器(候选[0]["webSocketDebuggerUrl"])
        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": 宽 < 600},
        )
        # 等图片和字体
        调.求值("new Promise(r=>{if(document.readyState==='complete')r(1);else window.addEventListener('load',()=>r(1));})")
        time.sleep(2.5)

        回 = 调.命令(
            "Page.captureScreenshot",
            {"format": "png", "captureBeyondViewport": False, "fromSurface": True},
        )
        数据 = (回 or {}).get("result", {}).get("data")
        if not 数据:
            print("没拿到截图数据")
            return False

        with open(输出, "wb") as 文件:
            文件.write(base64.b64decode(数据))
        调.关()
        print("  存了", 输出, os.path.getsize(输出), "字节")
        return True
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


def 主函数():
    地址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090/"
    名字 = sys.argv[2] if len(sys.argv) > 2 else "桌面"
    宽, 高 = 尺寸.get(名字, (1440, 900))
    输出 = sys.argv[3] if len(sys.argv) > 3 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "_截图_%s.png" % 名字
    )
    print("截 %s (%dx%d) -> %s" % (地址, 宽, 高, 输出))
    return 0 if 截(地址, 名字, 宽, 高, 输出) else 1


if __name__ == "__main__":
    sys.exit(主函数())
