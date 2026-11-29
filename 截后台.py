# -*- coding: utf-8 -*-
"""给后台页面截图（先自动登录）。

跑法：
    python 截后台.py http://127.0.0.1:8096 首页
    python 截后台.py http://127.0.0.1:8096 写文章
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
用户名 = "zisheng"
import 配置 as 本机配置
用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]

页面表 = {
    "首页": "/写/",
    "写文章": "/写/文章/新/",
    "文章列表": "/写/文章/",
    "分类": "/写/分类/",
    "标签": "/写/标签/",
    "评论": "/写/评论/",
    # 空间那两个后台页（2026-11-27 补进表里，之前截图脚本里也没有）
    "留言审核": "/写/留言审核/",
    "照片墙": "/写/照片墙/",
    "空间应用": "/写/空间应用/",
    "设置": "/写/设置/",
    "个人": "/写/个人/",
    "登录": "/写/登录/",
    "歌单": "/写/歌单/",
    "视频": "/写/视频/",
    "安利": "/写/安利/",
    "安利新": "/写/安利/新/",
    "附件": "/写/附件/",
}

尺寸表 = {
    "宽屏": (1920, 1080),
    "桌面": (1440, 900),
    "笔记本": (1366, 768),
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


def 主函数():
    基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8096"
    名字 = sys.argv[2] if len(sys.argv) > 2 else "首页"
    尺寸 = sys.argv[3] if len(sys.argv) > 3 else "宽屏"
    路径 = 页面表.get(名字, "/写/")
    宽, 高 = 尺寸表.get(尺寸, (1920, 1080))

    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-后台-%d" % 端口)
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
            "--window-size=%d,%d" % (宽, 高),
            基址 + "/写/登录/",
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
            一 for 一 in 页们
            if 一.get("type") == "page" and not (一.get("url") or "").startswith("edge://")
        ]
        调 = 调试器(候选[0]["webSocketDebuggerUrl"])
        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {"width": 宽, "height": 高, "deviceScaleFactor": 1, "mobile": False},
        )

        # 登录
        if 名字 != "登录":
            调.求值(
                "(function(){document.querySelector('input[name=username]').value=%s;"
                "document.querySelector('input[name=password]').value=%s;"
                "document.querySelector('form').submit();return 1;})()"
                % (json.dumps(用户名), json.dumps(密码))
            )
            time.sleep(4)

        调.求值("location.href = %s" % json.dumps(基址 + 路径))
        time.sleep(3.2)
        调.求值(
            "new Promise(function(r){if(document.readyState==='complete')r(1);"
            "else window.addEventListener('load',function(){r(1)});})"
        )
        time.sleep(2.0)

        回 = 调.命令(
            "Page.captureScreenshot",
            {"format": "png", "captureBeyondViewport": False, "fromSurface": True},
        )
        数据 = (回 or {}).get("result", {}).get("data")
        if not 数据:
            print("没拿到截图")
            return 1

        输出 = os.path.join(
            r"F:\wwwroot\zisheng", "_后台_%s_%s.png" % (名字, 尺寸)
        )
        with open(输出, "wb") as 文件:
            文件.write(base64.b64decode(数据))
        print("存了", 输出, os.path.getsize(输出), "字节")
        调.关()
        return 0
    finally:
        try:
            进程.kill()
        except Exception:
            pass
        time.sleep(0.4)
        shutil.rmtree(目录, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(主函数())
