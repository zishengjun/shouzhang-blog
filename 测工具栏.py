# -*- coding: utf-8 -*-
"""用真实浏览器验证写作工具栏：按钮在不在、点了有没有反应。

为什么不用 Django 测试客户端：它不执行 JS。工具栏是纯前端的东西，
只有真的跑一遍浏览器才知道按钮有没有绑上事件、插入的语法对不对。

跑法（在 F:\\wwwroot\\zisheng 里，先确保站点在跑）：
    python 测工具栏.py http://127.0.0.1:8094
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
基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8094"

通过 = 0
失败 = 0


def 断言(名字, 条件, 附注=None):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("PASS  " + 名字)
    else:
        失败 += 1
        print("FAIL  " + 名字 + ("  -> " + repr(附注)[:180] if 附注 is not None else ""))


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


def 主函数():
    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-工具栏-%d" % 端口)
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
            "--window-size=1600,1000",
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
            一
            for 一 in 页们
            if 一.get("type") == "page" and not (一.get("url") or "").startswith("edge://")
        ]
        调 = 调试器(候选[0]["webSocketDebuggerUrl"])
        调.命令(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1600, "height": 1000, "deviceScaleFactor": 1, "mobile": False},
        )

        # 登录
        调.求值(
            "(function(){document.querySelector('input[name=username]').value='zisheng';"
            "document.querySelector('input[name=password]').value='" + 密码 + "';"
            "document.querySelector('form').submit();return 1})()"
        )
        time.sleep(3.5)

        # 进写文章页
        调.求值("location.href = %s" % json.dumps(基址 + "/写/文章/新/"))
        time.sleep(3.5)
        for _ in range(30):
            if 调.求值("!!window.写文章编辑器"):
                break
            time.sleep(0.3)

        print("=" * 64)
        断言("编辑器实例存在", 调.求值("!!window.写文章编辑器") is True)
        断言("工具栏已插入", 调.求值("!!document.querySelector('.工具栏')") is True)

        钮数 = 调.求值("document.querySelectorAll('.工具钮').length")
        断言("工具按钮有 %s 个" % 钮数, (钮数 or 0) >= 20, 钮数)

        断言("字数统计已显示", bool(调.求值("(document.querySelector('.字数')||{}).textContent")))
        断言("全屏按钮在", 调.求值("!!document.querySelector('.工具钮[title*=\"全屏\"]')") is True)

        # ---- 逐个点按钮，看插进去的语法对不对
        def 点(选择器):
            调.求值("document.querySelector(%s).click()" % json.dumps(选择器))
            time.sleep(0.25)

        def 清空写(文本):
            调.求值("window.写文章编辑器.setValue(%s)" % json.dumps(文本))
            time.sleep(0.15)

        内容 = lambda: 调.求值("window.写文章编辑器.getValue()") or ""

        清空写("")
        点(".工具钮[title^='一级标题']")
        断言("H1 插入 # ", 内容().startswith("# "), 内容())

        清空写("")
        点(".工具钮[title^='无序列表']")
        断言("无序列表插入 - ", 内容().startswith("- "), 内容())

        清空写("")
        点(".工具钮[title^='引用']")
        断言("引用插入 > ", 内容().startswith("> "), 内容())

        清空写("")
        点(".工具钮[title^='待办']")
        断言("待办插入 - [ ] ", 内容().startswith("- [ ] "), 内容())

        清空写("")
        点(".工具钮[title^='分割线']")
        断言("分割线插入 ---", "---" in 内容(), 内容())

        # 粗体：选中文字后再点，应该包起来
        清空写("要被加粗的字")
        调.求值(
            "window.写文章编辑器.setSelection({line:0,ch:0},{line:0,ch:4})"
        )
        time.sleep(0.15)
        点(".工具钮[title^='粗体']")
        断言("粗体包住选中文字", "**要被加粗**" in 内容(), 内容())

        # 斜体
        清空写("斜体字")
        调.求值("window.写文章编辑器.setSelection({line:0,ch:0},{line:0,ch:3})")
        time.sleep(0.15)
        点(".工具钮[title^='斜体']")
        断言("斜体包住选中文字", "*斜体字*" in 内容(), 内容())

        # 删除线
        清空写("删掉")
        调.求值("window.写文章编辑器.setSelection({line:0,ch:0},{line:0,ch:2})")
        time.sleep(0.15)
        点(".工具钮[title^='删除线']")
        断言("删除线用 ~~", "~~删掉~~" in 内容(), 内容())

        # 行内代码
        清空写("x")
        调.求值("window.写文章编辑器.setSelection({line:0,ch:0},{line:0,ch:1})")
        time.sleep(0.15)
        点(".工具钮[title^='行内代码']")
        断言("行内代码用反引号", "`x`" in 内容(), 内容())

        # 表格
        清空写("")
        点(".工具钮[title^='表格']")
        表 = 内容()
        断言("表格插入了表头行", "| 表头1 |" in 表, 表[:80])
        断言("  有分隔行", "| --- |" in 表, 表[:80])

        # 链接
        清空写("点这里")
        调.求值("window.写文章编辑器.setSelection({line:0,ch:0},{line:0,ch:3})")
        time.sleep(0.15)
        点(".工具钮[title^='链接']")
        断言("链接语法正确", "[点这里](https://)" in 内容(), 内容())

        # 换行
        清空写("")
        点(".工具钮[title^='换行']")
        断言("换行插入 <br>", "<br>" in 内容(), 内容())

        # ---- 弹窗类按钮
        清空写("")
        点(".工具钮[title^='表情']")
        断言("表情面板打开", 调.求值("!!document.querySelector('.表情格')") is True)
        断言("  表情有 56 个", 调.求值("document.querySelectorAll('.表情项').length") == 56,
             调.求值("document.querySelectorAll('.表情项').length"))
        调.求值("document.querySelector('.表情项').click()")
        time.sleep(0.3)
        断言("  点了表情插进正文", len(内容()) > 0, 内容())
        断言("  面板自动关闭", 调.求值("!document.querySelector('.表情格')") is True)

        清空写("")
        点(".工具钮[title^='视频']")
        断言("视频面板打开", 调.求值("!!document.querySelector('#BV框')") is True)
        调.求值("document.querySelector('#BV框').value='BV1jUAKeLEbG'")
        调.求值("document.querySelector('#BV确定').click()")
        time.sleep(0.3)
        断言("  BV 号插入成 @[bilibili]", "@[bilibili](BV1jUAKeLEbG)" in 内容(), 内容())

        清空写("")
        点(".工具钮[title^='音乐']")
        断言("音乐面板打开", 调.求值("!!document.querySelector('#音框')") is True)
        调.求值("document.querySelector('#音框').value='2136278792'")
        调.求值("document.querySelector('#音框').click()")
        调.求值("document.querySelector('#音确定').click()")
        time.sleep(0.3)
        断言("  网易云 ID 插入成 @[网易云]", "@[网易云](2136278792)" in 内容(), 内容())

        # ---- 全屏
        点(".工具钮[title*='全屏']")
        断言("全屏模式打开", 调.求值("document.body.classList.contains('写作全屏')") is True)
        点(".工具钮[title*='退出全屏']")
        断言("全屏能退出", 调.求值("document.body.classList.contains('写作全屏')") is False)

        # ---- 字数
        清空写("一二三四五")
        time.sleep(0.3)
        字 = 调.求值("(document.querySelector('.字数')||{}).textContent") or ""
        断言("字数统计对（5 字）", "5 字" in 字, 字)

        # ---- 拖入图片（模拟一个 image/png 的 drop 事件）
        # 注意：绑的是 CodeMirror 外层 DOM，不是编辑器实例 ——
        # CodeMirror 自己会吞掉 drop/paste，绑实例上收不到事件。
        调.求值(
            """(async function(){
          var dt = new DataTransfer();
          var 字节 = atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg==');
          var 数组 = new Uint8Array(字节.length);
          for (var i=0;i<字节.length;i++) 数组[i]=字节.charCodeAt(i);
          var 文件 = new File([数组], '拖入测试.png', {type:'image/png'});
          dt.items.add(文件);
          var 事 = new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true});
          document.querySelector('.CodeMirror').dispatchEvent(事);
          await new Promise(function(r){setTimeout(r, 2500)});
          return 1;
        })()"""
        )
        time.sleep(0.8)
        有图 = 内容()
        # 重名会自动加 -2、-3 后缀，所以只验路径形式，不验确切文件名
        断言(
            "拖入图片自动上传并插入",
            "![拖入测试" in 有图 and "](上传/文内图/拖入测试" in 有图,
            有图[:160],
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
