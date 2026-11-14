# -*- coding: utf-8 -*-
"""检查后台写文章页的真实 DOM 状态（登录后）。

关心的事：
  · CodeMirror 实例在不在
  · 行号栏渲染出来没
  · 编辑器高度对不对
  · 内容有没有同步

跑法：python 查编辑器.py http://127.0.0.1:8096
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

import 配置 as 本机配置
密码 = 本机配置.管理员["密码"]

浏览器 = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8096"


def 等端口(端口, 秒数=25):
    for _ in range(秒数 * 4):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % 端口, timeout=2):
                return True
        except Exception:
            time.sleep(0.25)
    return False


def 主函数():
    with socket.socket() as 套:
        套.bind(("127.0.0.1", 0))
        端口 = 套.getsockname()[1]

    目录 = os.path.join(os.environ["TEMP"], "edge-查-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--no-default-browser-check",
            "--window-size=1920,1080", 基址 + "/写/登录/",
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
        地址 = 候[0]["webSocketDebuggerUrl"]
        hp = 地址.split("/")[2]
        主机, 端 = hp.split(":")
        路 = "/" + "/".join(地址.split("/")[3:])
        套 = socket.create_connection((主机, int(端)), timeout=30)
        键 = base64.b64encode(os.urandom(16)).decode()
        套.sendall((
            "GET %s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (路, hp, 键)
        ).encode())
        套.settimeout(60)
        套.recv(4096)
        号 = [1]

        def 发(t):
            d = t.encode()
            m = os.urandom(4)
            if len(d) < 126:
                h = bytes([0x81, 0x80 | len(d)])
            elif len(d) < 65536:
                h = bytes([0x81, 0xFE]) + struct.pack(">H", len(d))
            else:
                h = bytes([0x81, 0xFF]) + struct.pack(">Q", len(d))
            套.sendall(h + m + bytes(b ^ m[i % 4] for i, b in enumerate(d)))

        def 收():
            h = 套.recv(2)
            if len(h) < 2:
                return ""
            n = h[1] & 0x7F
            if n == 126:
                n = struct.unpack(">H", 套.recv(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", 套.recv(8))[0]
            b = b""
            while len(b) < n:
                b += 套.recv(n - len(b))
            return b.decode("utf-8", "replace")

        def 求值(expr):
            i = 号[0]
            号[0] += 1
            发(json.dumps({
                "id": i, "method": "Runtime.evaluate",
                "params": {"expression": expr, "returnByValue": True, "awaitPromise": True},
            }))
            for _ in range(300):
                r = 收()
                if not r:
                    continue
                try:
                    d = json.loads(r)
                except Exception:
                    continue
                if d.get("id") == i:
                    res = d.get("result", {})
                    if "exceptionDetails" in res:
                        return "异常: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:200]
                    return res.get("result", {}).get("value")
            return None

        # 登录
        求值(
            "(function(){document.querySelector('input[name=username]').value='zisheng';"
            "document.querySelector('input[name=password]').value='" + 密码 + "';"
            "document.querySelector('form').submit();return 1})()"
        )
        time.sleep(4)

        # 进写文章页
        求值("location.href = %s" % json.dumps(基址 + "/写/文章/新/"))
        time.sleep(4)

        print("=" * 62)
        print("地址:", 求值("location.pathname"))
        print("CodeMirror 库:", 求值("typeof CodeMirror"))
        print(".CodeMirror 元素数:", 求值("document.querySelectorAll('.CodeMirror').length"))
        print("编辑器类名:", 求值("(document.querySelector('.CodeMirror')||{}).className"))
        print()
        print("--- 尺寸 ---")
        尺寸 = 求值(
            """(function(){
          var cm = document.querySelector('.CodeMirror');
          if (!cm) return null;
          var 行号 = cm.querySelector('.CodeMirror-gutters');
          var 光标 = cm.querySelector('.CodeMirror-cursor');
          var 滚 = cm.querySelector('.CodeMirror-scroll');
          var 框 = cm.getBoundingClientRect();
          return {
            编辑器宽: Math.round(框.width),
            编辑器高: Math.round(框.height),
            行号栏宽: 行号 ? Math.round(行号.getBoundingClientRect().width) : 0,
            行号栏可见: 行号 ? 行号.getBoundingClientRect().width > 0 : false,
            光标在: !!光标,
            滚动区高: 滚 ? Math.round(滚.getBoundingClientRect().height) : 0,
            背景色: getComputedStyle(cm).backgroundColor,
            空提示: !!document.querySelector('.空提示层')
          };
        })()"""
        )
        print(json.dumps(尺寸, ensure_ascii=False, indent=2))

        print()
        print("--- 试着输入一段字 ---")
        求值(
            """(function(){
          var cm = document.querySelector('.CodeMirror').CodeMirror;
          cm.setValue('# 测试标题\\n\\n这是一段**粗体**和*斜体*。\\n\\n- 列表一\\n- 列表二');
          return cm.getValue().length;
        })()"""
        )
        time.sleep(0.8)
        之后 = 求值(
            """(function(){
          var cm = document.querySelector('.CodeMirror').CodeMirror;
          return {
            字符数: cm.getValue().length,
            行数: cm.lineCount(),
            行号个数: document.querySelectorAll('.CodeMirror-linenumber').length,
            高亮标记数: document.querySelectorAll('.CodeMirror-line span[class*="cm-"]').length,
            标题有颜色: (function(){
              var s = document.querySelector('.CodeMirror-line span.cm-header');
              return s ? getComputedStyle(s).color : null;
            })(),
            空提示还在: !!document.querySelector('.空提示层')
          };
        })()"""
        )
        print(json.dumps(之后, ensure_ascii=False, indent=2))

        套.close()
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
