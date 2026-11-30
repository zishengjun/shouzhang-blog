# -*- coding: utf-8 -*-
"""网站空间的应用包：收包、解压、托管、跑服务。

后台「空间应用」页和写作 API 共用这里的函数。分两类：

静态包（zip / 单个 HTML）
    解压进 上传/空间应用/<键>/，由 站点/urls.py 的 空间包视图 托管。
    浏览器 iframe 里直接跑，不需要任何进程。

服务包（zip，里面是要跑的 Python/Node 程序）
    解压进 配置.py 的 空间应用目录/<键>/，交给 站点体系目录 里的部署脚本
    脚本负责拉起进程、分配独立端口、挂反向代理。
    部署 / 启停都是后台点按钮，这里代跑对应的 PowerShell 脚本。

安全边界（都想清楚了才写的）：
    · 解压逐条检查路径穿越（../、绝对路径、盘符一律拒绝），先解到临时目录，
      全部通过才整体换入 —— 半个包不会留在正式目录里
    · 静态包只收前端后缀（html/js/css/图/字体/音视频…），.py/.exe 等一律拒收：
      静态目录是公开托管的，不该混进可执行的东西
    · 服务包允许代码文件 —— 它本来就是要执行的，但那一步只有站长后台
      和站长令牌能做，且跑在独立进程/独立端口里，不碰博客进程
    · 包大小、解压后总大小、文件数都有上限，防 zip 炸弹
"""
import os
import re
import shutil
import subprocess
import tempfile
import zipfile

from django.conf import settings

# ---------------------------------------------------------------- 常量
包上限 = 100 * 1024 * 1024          # 上传的 zip 最大 100MB
解压上限 = 300 * 1024 * 1024        # 解压后总大小最大 300MB（防 zip 炸弹）
文件数上限 = 2000                    # 一个包最多 2000 个文件

# 静态包允许的后缀：纯前端能用的东西。没有 .py/.exe/.html 之外的服务端文件。
静态后缀 = {
    ".html", ".htm", ".js", ".mjs", ".css", ".json", ".map", ".txt", ".md",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".avif", ".ico", ".svg",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp3", ".m4a", ".aac", ".ogg", ".wav", ".flac",
    ".mp4", ".webm", ".ogv", ".mov",
    ".wasm", ".xml", ".webmanifest", ".cur",
}
# 说明：静态包里的 .svg/.html 本来就能带脚本，但应用本体就是网页，
# 这是「装应用」这个功能的本义 —— 和附件上传禁 .html 不是一回事。
# iframe 同源跑，等于站长自己往站里放页面，权限上没有问题（只有站长能传）。

# 服务包额外允许的后缀（要跑的代码和依赖清单）
服务后缀 = 静态后缀 | {
    ".py", ".pyc", ".pyd", ".toml", ".cfg", ".ini", ".yaml", ".yml",
    ".lock", ".sql", ".db", ".sqlite", ".sqlite3", ".csv", ".tsv",
    ".sh", ".bat", ".cmd", ".ps1", ".c", ".h", ".go", ".rs", ".node", ".dll",
}

from django.conf import settings as _设置

# 2026-11-30 开源：这两个路径原来写死成作者机器上的 F:\，现在从 配置.py 读。
# 留空时服务根落在项目旁边的 空间应用/；站点体系目录留空 = 服务类部署不可用。
服务根 = _设置.空间应用目录
站点体系目录 = _设置.站点体系目录
import sys as _sys
默认解释器 = _sys.executable
# 「服务类应用」要用的三个脚本名，全部从 配置.py 读（那边留空 = 这一档不可用）。
# 这些脚本放在 站点体系目录 里，是这个站自己的部署约定，不属于本站代码。
部署脚本名 = str(getattr(_设置, "部署脚本名", "") or "")
启动脚本名 = str(getattr(_设置, "启动脚本名", "") or "")
删除脚本名 = str(getattr(_设置, "删除脚本名", "") or "")


# ---------------------------------------------------------------- 解压
def _删目录(目录):
    """删掉旧包目录。Windows 上 serve() 的 FileResponse 可能还握着刚发过的
    文件句柄（惰性关闭），直接 rmtree 会 WinError 32。先整体删，删不动就
    逐文件容错删 —— 残留的空目录不碍事，新包照样往里写。"""
    if not os.path.isdir(目录):
        return
    try:
        shutil.rmtree(目录)
        return
    except OSError:
        pass
    for 根, 目录们, 文件们 in os.walk(目录, topdown=False):
        for 件 in 文件们:
            try:
                os.unlink(os.path.join(根, 件))
            except OSError:
                pass
        try:
            os.rmdir(根)
        except OSError:
            pass


def _条目安全(名字):
    """zip 里一条路径能不能落盘。拒绝穿越、绝对路径、盘符、控制字符。"""
    if not 名字 or "\x00" in 名字:
        return False
    原名 = 名字.replace("\\", "/")
    if 原名.startswith("/") or re.match(r"^[A-Za-z]:", 原名):
        return False
    for 段 in 原名.split("/"):
        if 段 in ("..",):
            return False
    return True


def _猜编码(信息):
    """zip 文件名的编码：标准 UTF-8 旗标没立时，Windows 打包的多半是 GBK。"""
    if 信息.flag_bits & 0x800:
        return 信息.filename
    try:
        return 信息.filename.encode("cp437").decode("gbk")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return 信息.filename


def 解开包(文件, 目标目录, 允许后缀):
    """把上传的 zip 安全解压到 目标目录（先清空原内容）。

    返回 (入口候选列表, 错误说明)。错误时目标目录保持原样。
    入口候选 = 包里的 html 文件（相对路径），给后台挑「入口文件」用。
    """
    try:
        包 = zipfile.ZipFile(文件)
    except zipfile.BadZipFile:
        return [], "这不是一个合法的 zip 包。"

    with 包:
        条目们 = [条 for 条 in 包.infolist() if not 条.is_dir()]
        if not 条目们:
            return [], "包是空的。"
        if len(条目们) > 文件数上限:
            return [], "包里文件太多（上限 %d 个）。" % 文件数上限
        总大小 = sum(条.file_size for 条 in 条目们)
        if 总大小 > 解压上限:
            return [], "解压后太大（上限 %d MB，这个包解开有 %d MB）。" % (
                解压上限 // 1024 // 1024, 总大小 // 1024 // 1024)

        名单 = []
        for 条 in 条目们:
            名 = _猜编码(条)
            if not _条目安全(名):
                return [], "包里有不安全的路径：%s（不许 ../ 或绝对路径）。" % 名[:80]
            后缀 = os.path.splitext(名)[1].lower()
            if 后缀 and 后缀 not in 允许后缀:
                return [], "包里有不收的文件类型：%s" % 名[:80]
            名单.append((条, 名.replace("\\", "/")))

        # 常见打包习惯：整个包套在一层同名文件夹里。只有「所有文件都在
        # 同一个顶层目录下」时才把这层剥掉，避免入口变成 xx/xx/index.html。
        顶层们 = {名.split("/")[0] for 条, 名 in 名单 if "/" in 名}
        有散文件 = any("/" not in 名 for 条, 名 in 名单)
        剥一层 = len(顶层们) == 1 and not 有散文件
        if 剥一层:
            前缀 = next(iter(顶层们)) + "/"
            名单 = [(条, 名[len(前缀):]) for 条, 名 in 名单]

        # 先解到临时目录，全部成功才换入正式目录 —— 中途失败不留半个包
        临时 = tempfile.mkdtemp(prefix="空间包_")
        try:
            for 条, 名 in 名单:
                落点 = os.path.normpath(os.path.join(临时, 名.replace("/", os.sep)))
                if not 落点.startswith(os.path.normpath(临时) + os.sep):
                    return [], "包里有不安全的路径：%s" % 名[:80]
                os.makedirs(os.path.dirname(落点), exist_ok=True)
                with 包.open(条) as 源, open(落点, "wb") as 写:
                    shutil.copyfileobj(源, 写, 1024 * 256)

            _删目录(目标目录)
            os.makedirs(目标目录, exist_ok=True)
            # 不能用 shutil.move：目标目录已存在时它会整个搬进去变成子目录
            for 项 in os.listdir(临时):
                shutil.move(os.path.join(临时, 项), os.path.join(目标目录, 项))
            os.rmdir(临时)
        finally:
            if os.path.isdir(临时):
                shutil.rmtree(临时, ignore_errors=True)

    入口们 = sorted(名 for 条, 名 in 名单 if 名.lower().endswith((".html", ".htm")))
    return 入口们, ""


def 收单页(文件, 目标目录):
    """单个 HTML 直接当包收：落成 入口.html。返回 (入口候选, 错误)。"""
    名 = (文件.name or "").lower()
    if not 名.endswith((".html", ".htm")):
        return [], "单文件只收 .html（多文件请打成 zip）。"
    if 文件.size > 包上限:
        return [], "文件太大（上限 %d MB）。" % (包上限 // 1024 // 1024)
    _删目录(目标目录)
    os.makedirs(目标目录, exist_ok=True)
    with open(os.path.join(目标目录, "入口.html"), "wb") as 写:
        for 块 in 文件.chunks():
            写.write(块)
    return ["入口.html"], ""


def 挑入口(候选们, 指定=""):
    """从 html 候选里定入口：指定的优先（必须在包里），否则按惯例挑。"""
    if not 候选们:
        return ""
    if 指定:
        指定 = 指定.replace("\\", "/").strip("/")
        return 指定 if 指定 in 候选们 else ""
    for 惯例 in ("入口.html", "index.html", "index.htm", "main.html"):
        if 惯例 in 候选们:
            return 惯例
    # 顶层的 html 优先于深层的
    return sorted(候选们, key=lambda 名: (名.count("/"), 名))[0]


# ---------------------------------------------------------------- 服务：代跑站点体系脚本
def _跑脚本(命令行, 超时秒=240):
    """跑一条 PowerShell 命令，返回 (退出码, 输出文本)。

    用列表参数、不经 shell 拼接：站名等入参在调用前已按白名单校验。

    为什么输出走临时文件而不是 capture_output（实测两次卡死才定下来的方案）：
        部署脚本里 Start-Process -RedirectStandardOutput 起的
        pythonw / frpc 是长驻进程，会继承调用链上的 stdout 管道句柄。
        用管道收输出时，communicate() 要等**所有**持句柄的进程退出才返回，
        脚本本身早跑完了也永远等不到。CREATE_NO_WINDOW 只解决控制台窗口，
        解决不了句柄继承。改成 `-File 脚本 *> 临时文件`：
        PowerShell 自己把输出写进文件，我们的管道里一个字节都没有，
        主进程一退出 wait() 立刻返回，长驻子进程爱活多久活多久。

    编码：Windows PowerShell 5.1 的 *> 重定向写 Unicode(UTF-16LE)，
    读回来按 UTF-16 解；带 BOM 的 UTF-8 也顺手认一下。
    """
    输出件 = tempfile.NamedTemporaryFile(prefix="空间脚本_", suffix=".txt", delete=False)
    输出路 = 输出件.name
    输出件.close()
    try:
        # 包一层 -Command：& { … } *> 文件 —— 脚本块级重定向才能把里面
        # 所有语句的全部流都收进文件（`a; b *> f` 只重定向 b，实测踩过）。
        # 两种调用形态：
        #   ["-File", 脚本, "-Name", 值, ...] → & { & '脚本' -Name '值' } *> '文件'
        #   ["-Command", 整段命令]           → & { 整段 } *> '文件'
        # 注意 -File 是 powershell.exe 的开关，不能出现在 -Command 字符串里，
        # 要翻译成调用运算符 &（第一版直接拼进去，解析报错退出码 1，实测踩过）。
        引 = lambda 文: "'" + str(文).replace("'", "''") + "'"
        # PowerShell 5.1 读无 BOM 的 -Command 字符串按 GBK 猜，中文路径会乱码
        # （Start-Process 报 WorkingDirectory 无效，实测踩过）。
        # 用 -EncodedCommand（UTF-16LE + base64）绕开一切编码猜测。
        import base64

        if 命令行 and 命令行[0] == "-Command":
            内层 = "& { " + 命令行[1] + " } *> " + 引(输出路)
        else:
            段们 = []
            期待值 = False
            for 项 in 命令行:
                if 项 == "-File":
                    段们.append("&")
                    期待值 = True
                elif 项.startswith("-") and not 期待值:
                    段们.append(项)
                    期待值 = 项 != "-KeepFiles"   # 开关型参数后面不跟值
                elif 期待值:
                    段们.append(引(项))
                    期待值 = False
                else:
                    段们.append(引(项))
            内层 = "& { " + " ".join(段们) + " } *> " + 引(输出路)
        # 脚本里的 exit N 会直接结束 powershell.exe，进程退出码就是脚本退出码
        编码令 = base64.b64encode(内层.encode("utf-16-le")).decode("ascii")
        try:
            果 = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-EncodedCommand", 编码令],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=超时秒, cwd=站点体系目录,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            码 = 果.returncode
        except subprocess.TimeoutExpired:
            return -1, "脚本跑超时了（%d 秒）。可能卡在 SSH 连云服务器，去看守护日志。" % 超时秒
        except OSError as 异常:
            return -1, "没法启动 PowerShell：%s" % 异常

        try:
            with open(输出路, "rb") as 读:
                字节 = 读.read()
            if 字节.startswith(b"\xff\xfe"):
                # utf-16 解码会连 BOM 一起解成 \ufeff，用 utf-16-le 跳过 BOM 字节
                文 = 字节[2:].decode("utf-16-le", "replace")
            elif 字节.startswith(b"\xef\xbb\xbf"):
                文 = 字节[3:].decode("utf-8", "replace")
            else:
                try:
                    文 = 字节.decode("utf-8")
                except UnicodeDecodeError:
                    文 = 字节.decode("gbk", "replace")
        except OSError:
            文 = ""
        return 码, 文.strip()
    finally:
        try:
            os.unlink(输出路)
        except OSError:
            pass


def 服务名合法(名):
    return bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,29}", 名 or ""))


def 部署服务(应用):
    """把服务类应用交给部署脚本：分配端口 → 起进程 → 开隧道 → 配反向代理。

    返回 (成功?, 说明, 本机端口, 云端端口)。成功后把端口写回应用对象（不 save，
    调用方统一 save）。脚本失败会自己回滚隧道配置，这里不用收拾。
    """
    if not 服务名合法(应用.服务名):
        return False, "站点名要用字母开头，只含字母数字下划线短横线（2~30 位）。", 0, 0
    目录 = 应用.服务目录()
    if not os.path.isdir(目录):
        return False, "项目目录不存在，先传服务包。", 0, 0
    if 应用.启动方式 == "入口":
        if not 应用.入口 or not os.path.isfile(os.path.join(目录, 应用.入口)):
            return False, "入口文件不存在：%s" % (应用.入口 or "（没填）"), 0, 0
    elif 应用.启动方式 == "命令":
        if not 应用.命令:
            return False, "启动命令是空的。", 0, 0
    else:
        return False, "先选启动方式（入口文件 / 命令）。", 0, 0

    已有配置 = os.path.join(站点体系目录, "frpc-%s.toml" % 应用.服务名)
    if os.path.exists(已有配置):
        return False, "站点体系里已经有 %s 了（可能是以前手动建的）。先删掉或换个站点名。" % 应用.服务名, 0, 0

    参数 = ["-File", os.path.join(站点体系目录, 部署脚本名),
            "-Name", 应用.服务名, "-Dir", 目录,
            "-Python", 应用.解释器 or 默认解释器]
    if 应用.启动方式 == "入口":
        参数 += ["-Entry", 应用.入口]
        if 应用.对象名:
            参数 += ["-AppObject", 应用.对象名]
    else:
        参数 += ["-Command", 应用.命令]

    码, 输出 = _跑脚本(参数, 超时秒=300)

    # 端口从脚本写下的 frpc 配置里读回来（比解析脚本输出可靠）
    本机端口 = 云端端口 = 0
    if os.path.exists(已有配置):
        with open(已有配置, "r", encoding="utf-8") as 读:
            文 = 读.read()
        匹 = re.search(r"localPort\s*=\s*(\d+)", 文)
        if 匹:
            本机端口 = int(匹.group(1))
        匹 = re.search(r"remotePort\s*=\s*(\d+)", 文)
        if 匹:
            云端端口 = int(匹.group(1))

    if 码 != 0:
        return False, "部署脚本没跑成功：\n%s" % 输出[-1500:], 本机端口, 云端端口
    return True, 输出[-1500:], 本机端口, 云端端口


def _设停用旗(应用, 停用):
    """往项目目录的 _site.json 写 disabled 旗标。

    守护脚本和启动脚本都认这个旗：
    停用 = 不自动拉起。不写它的话，后台点了「停止」，
    2 分钟后守护又把进程拉回来，按钮等于没按。
    """
    import json

    路径 = os.path.join(应用.服务目录(), "_site.json")
    try:
        # utf-8-sig：这文件可能是我们上次带 BOM 写的，普通 utf-8 读会多出
        # \ufeff 让 json 解析炸掉、停用旗永远放不下（实测踩过）
        with open(路径, "r", encoding="utf-8-sig") as 读:
            元 = json.load(读)
    except (OSError, ValueError):
        return
    元["disabled"] = bool(停用)
    # 带 BOM 的 UTF-8：目录名是中文，PS 5.1 的 Get-Content 不带 -Encoding 时
    # 按 GBK 猜无 BOM 文件，中文路径会乱码（Start-Process 报目录不存在，实测踩过）
    with open(路径, "w", encoding="utf-8-sig") as 写:
        json.dump(元, 写, ensure_ascii=False)


def 停服务(应用):
    """停进程 + 停隧道，但保留配置和云端规则（之后还能一键启动）。"""
    停了 = []
    _设停用旗(应用, True)
    if 应用.本机端口:
        _跑脚本(["-Command",
                 "Get-NetTCPConnection -State Listen -LocalPort %d -ErrorAction SilentlyContinue "
                 "| ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
                 % 应用.本机端口], 超时秒=30)
        停了.append("进程")
    if 应用.服务名:
        _跑脚本(["-Command",
                 "Get-CimInstance Win32_Process -Filter \"Name='frpc.exe'\" -ErrorAction SilentlyContinue "
                 "| Where-Object { $_.CommandLine -like '*frpc-%s.toml*' } "
                 "| ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                 % 应用.服务名], 超时秒=30)
        停了.append("隧道")
    return True, "已停：" + "、".join(停了)


def 起服务(应用):
    """按已有配置把进程和隧道拉起来（启动脚本只拉缺的，幂等）。"""
    配置 = os.path.join(站点体系目录, "frpc-%s.toml" % 应用.服务名)
    if not os.path.exists(配置):
        return False, "还没部署过（没有隧道配置），先点「部署」。"
    _设停用旗(应用, False)
    码, 输出 = _跑脚本(["-File", os.path.join(站点体系目录, 启动脚本名)], 超时秒=180)
    if 码 != 0:
        return False, "启动脚本没跑成功：\n%s" % 输出[-1200:]
    return True, "已拉起（守护每 2 分钟也会兜底）。\n%s" % 输出[-800:]


def 拆服务(应用):
    """彻底拆掉：云端规则 + 隧道 + 进程 + 配置 + 项目目录（调用 配置.py 里的 删除脚本）。"""
    if not 应用.服务名:
        return False, "没有站点名，没什么可拆的。"
    码, 输出 = _跑脚本(["-File", os.path.join(站点体系目录, 删除脚本名),
                        "-Name", 应用.服务名], 超时秒=180)
    # 卸载脚本只认配置里那两个根目录，空间应用的服务目录
    # 在 空间应用目录 下，它删不到 —— 这里自己删（路径由 键 拼出，不含用户输入）
    目录 = 应用.服务目录()
    if os.path.isdir(目录) and os.path.normpath(目录).startswith(os.path.normpath(服务根) + os.sep):
        _删目录(目录)
    # del-site 对「本来就不存在」的东西也会跑完，退出码不总是 0，看输出兜底
    return 码 == 0, 输出[-1500:]


def 服务状态(应用):
    """进程 / 隧道 是否在跑。返回 {"进程": bool, "隧道": bool}。"""
    状态 = {"进程": False, "隧道": False}
    if not 应用.服务名:
        return 状态
    码, 输出 = _跑脚本(["-Command",
                        "$p = @(Get-NetTCPConnection -State Listen -LocalPort %d -ErrorAction SilentlyContinue).Count; "
                        "$t = @(Get-CimInstance Win32_Process -Filter \"Name='frpc.exe'\" -ErrorAction SilentlyContinue "
                        "| Where-Object { $_.CommandLine -like '*frpc-%s.toml*' }).Count; "
                        "Write-Output (\"{0},{1}\" -f ($p -gt 0), ($t -gt 0))"
                        % (应用.本机端口 or 0, 应用.服务名)], 超时秒=30)
    if 码 == 0 and 输出:
        # lstrip BOM：*> 重定向文件是 UTF-16 带 BOM，解出来头上有 \ufeff，
        # 不剥掉 startswith("True") 永远 False（实测踩过）
        尾 = 输出.lstrip("\ufeff").strip().splitlines()[-1].strip()
        状态["进程"] = 尾.startswith("True")
        状态["隧道"] = 尾.endswith("True")
    return 状态


def 读服务日志(应用, 行数=40):
    """把 app-<站名>.err / .log 的尾巴读出来给后台看。"""
    结果 = {}
    for 种 in ("err", "log"):
        路径 = os.path.join(站点体系目录, "app-%s.%s" % (应用.服务名, 种))
        try:
            with open(路径, "r", encoding="utf-8", errors="replace") as 读:
                结果[种] = "".join(读.readlines()[-行数:])
        except OSError:
            结果[种] = ""
    return 结果