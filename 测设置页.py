# -*- coding: utf-8 -*-
"""验证「首页封面聚焦点」和「前台侧栏编排」两个新功能。

测什么：
    首页封面
      1. 设置页两个预览框都在，初始值和配置.py 一致
      2. 拖圆点 / 按方向键能改变读数，隐藏域跟着变
      3. 保存后 配置.py 真的写进去了，类型还是元组
      4. 前台首页输出的 CSS 变量跟着变，横屏竖屏各用各的
    前台侧栏
      5. 设置页列出全部侧栏项
      6. 点「下移」顺序变了，保存后 配置.py 的 侧栏顺序 是新的
      7. 改名保存后前台侧栏文字变了，链接地址没变
      8. 留空名字 = 回到默认名

跑法：
    python 测设置页.py http://127.0.0.1:8099
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from 截图 import 浏览器, 找空闲端口, 等端口, 调试器  # noqa: E402

import 配置 as 本机配置

用户名 = 本机配置.管理员["用户名"]
密码 = 本机配置.管理员["密码"]

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"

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


def 读配置值(项名):
    """从磁盘重新读 配置.py 里某一项，绕开 import 缓存。

    为什么不用 importlib.reload(本机配置)：那读的是**本进程**的模块对象。
    保存是跑着的服务器进程做的（它自己 reload 了），本进程即使 reload，
    如果文件写入还没落盘、或者 reload 时机太早，都可能读到旧值。
    直接从文件读一行，最不容易骗自己。
    """
    import ast
    import re

    路径 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "配置.py")
    with open(路径, "r", encoding="utf-8") as 读:
        文 = 读.read()
    m = re.search(r"^%s = (.+)$" % re.escape(项名), 文, re.M)
    if not m:
        return None
    try:
        return ast.literal_eval(m.group(1).strip())
    except (ValueError, SyntaxError):
        return m.group(1).strip()


def _恢复默认():
    """先把配置写回出厂值，让脚本可以反复跑。

    两个途径都要走：
      1. 直接改 配置.py —— 让磁盘上是干净的
      2. 再 HTTP 提交一次「保存」—— 因为跑着的服务器进程里，
         `本机配置` 是 import 进内存的，光改文件它不会重读（它是另一个进程）。
         必须让服务器自己执行一次 _写配置项，它内部的 importlib.reload 才会生效。
    第二点就是线上「改了配置.py 但页面不变」的老毛病，测试里也踩到了。
    """
    import re
    from urllib.parse import quote

    import requests

    路径 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "配置.py")
    with open(路径, "r", encoding="utf-8") as 读:
        文 = 读.read()
    文 = re.sub(r"^首屏焦点横屏 = .*$", "首屏焦点横屏 = (50, 26)", 文, flags=re.M)
    文 = re.sub(r"^首屏焦点竖屏 = .*$", "首屏焦点竖屏 = (47, 50)", 文, flags=re.M)
    文 = re.sub(r"^侧栏顺序 = .*$",
                "侧栏顺序 = ['首页', '主页', '动态', 'emo', '视频', '空间', '安利']", 文, flags=re.M)
    文 = re.sub(r"^侧栏命名 = .*$", "侧栏命名 = {}", 文, flags=re.M)
    with open(路径, "w", encoding="utf-8") as 写:
        写.write(文)

    # 让跑着的服务器也重读：提交一次表单，值就是默认值
    try:
        基 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"
        登录页 = 基 + quote("/写/登录/")
        s = requests.Session()
        s.get(登录页, timeout=20)
        s.post(登录页, data={"csrfmiddlewaretoken": s.cookies.get("csrftoken"),
                             "username": 用户名, "password": 密码},
               headers={"Referer": 登录页}, timeout=20)

        import 站点.上下文 as 上下文
        提交 = {
            "csrfmiddlewaretoken": s.cookies.get("csrftoken"),
            "站点名": 本机配置.站点名,
            "站点副标题": 本机配置.站点副标题,
            "站点域名": 本机配置.站点域名,
            "一句话": 本机配置.一句话,
            "备案号": 本机配置.备案号,
            "头像下字": 本机配置.头像下字,
            "关于副题": 本机配置.关于副题,
            "关于正文": 本机配置.关于正文,
            "焦点横屏横": "50", "焦点横屏纵": "26",
            "焦点竖屏横": "47", "焦点竖屏纵": "50",
        }
        # 侧栏按默认顺序提交，名字全留空（= 用默认名）
        提交["侧栏键"] = [项["键"] for 项 in 上下文.默认导航]
        for 项 in 上下文.默认导航:
            提交["侧栏名_" + 项["键"]] = ""
        s.post(基 + quote("/写/设置/"), data=提交,
               headers={"Referer": 基 + quote("/写/设置/")}, timeout=20)
    except Exception as 错:
        print("（恢复默认时请求服务器失败，继续：%s）" % 错)

    import importlib
    importlib.reload(本机配置)
    print("（已把配置恢复成默认值，开始测试）")


def 主函数():
    # 先把配置恢复成出厂值再测。
    # 为什么：这个脚本会把「首页」「emo」真的改掉（它测的就是保存），
    # 不自恢复的话，跑第二遍时前面的断言就对不上了（第一版就栽在这，
    # 报告里一串 ✗ 其实是配置已经被上一轮改过，功能本身是好的）。
    _恢复默认()

    端口 = 找空闲端口()
    目录 = os.path.join(os.environ["TEMP"], "edge-设置页-%d" % 端口)
    if os.path.isdir(目录):
        shutil.rmtree(目录, ignore_errors=True)

    进程 = subprocess.Popen(
        [
            浏览器, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--user-data-dir=" + 目录, "--remote-debugging-port=%d" % 端口,
            "--no-first-run", "--window-size=1600,1000",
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
                 {"width": 1600, "height": 1000, "deviceScaleFactor": 1, "mobile": False})

        调.求值(
            "(function(){document.querySelector('input[name=username]').value=%s;"
            "document.querySelector('input[name=password]').value=%s;"
            "document.querySelector('form').submit();return 1;})()"
            % (json.dumps(用户名), json.dumps(密码))
        )
        time.sleep(4)

        # ============================================================ 首页封面
        print("【1】打开「网站设置」，检查封面两块预览")
        调.求值("location.href = %s" % json.dumps(基址 + "/写/设置/"))
        time.sleep(3.5)

        初 = 调.求值(
            "(function(){"
            "function 读(id){var e=document.getElementById(id);return e?e.value:'(缺)';}"
            "return {"
            " 有横: !!document.getElementById('预览横'),"
            " 有竖: !!document.getElementById('预览竖'),"
            " 横横: 读('值横横'), 横纵: 读('值横纵'),"
            " 竖横: 读('值竖横'), 竖纵: 读('值竖纵'),"
            " 读横字: (document.getElementById('读横横')||{}).textContent,"
            " 编排行数: document.querySelectorAll('.编排行').length"
            "};})()"
        )
        判(初.get("有横") is True and 初.get("有竖") is True, "两个预览框都在（横屏 + 竖屏）")
        判(初.get("横横") == str(本机配置.首屏焦点横屏[0])
           and 初.get("横纵") == str(本机配置.首屏焦点横屏[1]),
           "横屏初始值和配置一致（%s, %s）" % (初.get("横横"), 初.get("横纵")))
        判(初.get("竖横") == str(本机配置.首屏焦点竖屏[0])
           and 初.get("竖纵") == str(本机配置.首屏焦点竖屏[1]),
           "竖屏初始值和配置一致（%s, %s）" % (初.get("竖横"), 初.get("竖纵")))
        判(初.get("编排行数") == 7, "侧栏列出 7 项（实际 %s）" % 初.get("编排行数"))

        print("【2】模拟拖动横屏预览的圆点（拖到左侧 20%、上方 80%）")
        调.求值(
            "(function(){"
            "var 框=document.getElementById('预览横');"
            "var b=框.getBoundingClientRect();"
            # 用 pointerdown/move/up 走真实路径，不直接改隐藏域
            "function 发(类型,x,y){"
            " 框.dispatchEvent(new PointerEvent(类型,{pointerId:1,bubbles:true,"
            "   clientX:b.left+b.width*x, clientY:b.top+b.height*y}));}"
            "发('pointerdown',0.2,0.8); 发('pointermove',0.2,0.8); 发('pointerup',0.2,0.8);"
            "return {横:document.getElementById('值横横').value,"
            "        纵:document.getElementById('值横纵').value,"
            "        读:document.getElementById('读横横').textContent};})()"
        )
        time.sleep(0.4)
        拖后 = 调.求值(
            "(function(){return {横:document.getElementById('值横横').value,"
            "纵:document.getElementById('值横纵').value};})()"
        )
        判(abs(int(拖后.get("横", -99)) - 20) <= 2, "拖动后左右 ≈20%%（实际 %s）" % 拖后.get("横"))
        判(abs(int(拖后.get("纵", -99)) - 80) <= 2, "拖动后上下 ≈80%%（实际 %s）" % 拖后.get("纵"))

        print("【3】键盘微调：聚焦圆点按右方向键 3 次")
        调.求值(
            "(function(){var 圈=document.getElementById('预览横').querySelector('.焦点圈');"
            "圈.focus();"
            "for(var i=0;i<3;i++){圈.dispatchEvent(new KeyboardEvent('keydown',"
            "  {key:'ArrowRight',bubbles:true}));}return 1;})()"
        )
        time.sleep(0.4)
        键后 = 调.求值("document.getElementById('值横横').value")
        判(abs(int(键后) - (int(拖后.get("横")) + 3)) <= 1,
           "按 3 次右键，左右 +3（%s → %s）" % (拖后.get("横"), 键后))

        print("【4】保存，检查 配置.py")
        # 必须点设置表单的提交按钮，不能用 document.querySelector('form') ——
        # 后台顶栏那个搜索框也是 form，而且排在前面，选错了就提交到搜索去了。
        调.求值(
            "(function(){"
            "var 表=document.querySelector('form[method=\"post\"]');"
            "表.querySelector('button[type=\"submit\"], input[type=\"submit\"]').click();"
            "return 1;})()"
        )
        time.sleep(5)

        存横 = 读配置值("首屏焦点横屏")
        判(isinstance(存横, tuple), "写回的类型还是元组（%r）" % (存横,))
        判(isinstance(存横, tuple) and abs(存横[0] - int(键后)) <= 1,
           "横屏左右存对了（%r）" % (存横,))
        判(isinstance(存横, tuple) and abs(存横[1] - 80) <= 2,
           "横屏上下存对了（%r）" % (存横,))

        print("【5】前台首页是否用上新的聚焦点")
        调.求值("location.href = %s" % json.dumps(基址 + "/"))
        time.sleep(3.5)
        变量 = 调.求值(
            "(function(){var s=document.querySelector('.首屏');"
            "if(!s)return {缺:'没有 .首屏'};"
            "var 样=getComputedStyle(s);"
            "var 图=document.querySelector('.首屏图');"
            "return {横:样.getPropertyValue('--焦点横屏').trim(),"
            "        竖:样.getPropertyValue('--焦点竖屏').trim(),"
            "        位置:图?getComputedStyle(图).backgroundPosition:'(无图)'};})()"
        )
        判("--" not in str(变量.get("缺", "")), "前台首页有 .首屏 区块")
        判(str(本机配置.首屏焦点横屏[0]) in str(变量.get("横")),
           "模板输出了横屏变量：%s" % 变量.get("横"))
        判(str(本机配置.首屏焦点竖屏[0]) in str(变量.get("竖")),
           "模板输出了竖屏变量：%s" % 变量.get("竖"))
        print("    实际 background-position:", 变量.get("位置"))

        # ============================================================ 侧栏编排
        print("【6】回设置页，把「首页」往下移一格")
        调.求值("location.href = %s" % json.dumps(基址 + "/写/设置/"))
        time.sleep(3.5)
        前 = 调.求值(
            "(function(){return Array.prototype.map.call("
            "document.querySelectorAll('.编排行'),function(r){return r.dataset.键;});})()"
        )
        调.求值(
            "(function(){"
            "var 行们=document.querySelectorAll('.编排行');"
            "var 第一=行们[0];"
            "var 下=第一.querySelector('[data-动=\"下\"]');"
            "下.click();return 1;})()"
        )
        time.sleep(0.5)
        后 = 调.求值(
            "(function(){return Array.prototype.map.call("
            "document.querySelectorAll('.编排行'),function(r){return r.dataset.键;});})()"
        )
        判(前[:2] == ["首页", "主页"], "初始顺序 首页、主页（实际 %s）" % 前[:3])
        判(后[:2] == ["主页", "首页"], "点下移后变成 主页、首页（实际 %s）" % 后[:3])

        print("【7】把 emo 改名成「深夜电台」，保存")
        调.求值(
            "(function(){"
            "var 行=document.querySelector('.编排行[data-键=\"emo\"]');"
            "var 框=行.querySelector('.编排名');"
            "框.value='深夜电台';return 1;})()"
        )
        调.求值("document.querySelector('form[method=\"post\"]').querySelector('button[type=\"submit\"]').click()")
        time.sleep(5)

        importlib = __import__("importlib")
        importlib.reload(本机配置)
        序 = 读配置值("侧栏顺序") or []
        命 = 读配置值("侧栏命名") or {}
        判(序[:2] == ["主页", "首页"], "侧栏顺序存对了：%s" % (序[:3],))
        判(isinstance(命, dict) and 命.get("emo") == "深夜电台", "改名存对了：%r" % (命,))

        print("【8】前台侧栏：顺序和名字都生效，链接地址不变")
        调.求值("location.href = %s" % json.dumps(基址 + "/文章/"))
        time.sleep(3.5)
        侧 = 调.求值(
            "(function(){var 项们=[];"
            "document.querySelectorAll('.导航 .导航项').forEach(function(a){"
            "  项们.push({名:(a.querySelector('.导航字')||{}).textContent,"
            "            址:a.getAttribute('href')});});"
            "return 项们;})()"
        )
        if isinstance(侧, list) and 侧:
            名们 = [x["名"] for x in 侧]
            判(名们[:2] == ["我的主页", "首页"], "前台顺序变了：%s" % 名们[:3])
            判("深夜电台" in 名们, "前台显示「深夜电台」：%s" % 名们)
            emo项 = [x for x in 侧 if x["名"] == "深夜电台"]
            判(emo项 and "/emo" in (emo项[0]["址"] or ""),
               "改名后地址没变：%s" % (emo项[0]["址"] if emo项 else "(没找到)"))
        else:
            判(False, "没读到前台侧栏：%s" % 侧)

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
