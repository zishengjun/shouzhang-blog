# -*- coding: utf-8 -*-
"""gzip 压缩中间件。

为什么自己写、不用第三方的：
    这台机器上装依赖不方便（网被墙过），而且需求很简单 —— 只需要压文本类响应。
    80 行够了，还能按站里的路数写注释。

为什么需要它：
    实测这个站的样式表是原样发出去的：手帐.css 102,633 字节，
    没有 Content-Encoding。CSS / JS / HTML 都是文本，gzip 一般能压到 20% 上下，
    也就是说 102 KB 变成 18 KB 左右。这是纯白捡的收益，不改任何页面。

压哪些：
    只压文本类（CSS / JS / HTML / JSON / SVG / TXT / XML）。
    **图片、字体、.cur 光标一律不压** —— 它们本身已经是压缩格式，再压一遍
    只会白费 CPU，体积还可能变大（gzip 有固定开销）。

哪些情况不压：
    · 客户端没说要 gzip（没有 Accept-Encoding: gzip）
    · 响应已经压过了（有 Content-Encoding）
    · 响应小于 门槛字节（压了反而更大）
    · 不该压的类型（上面那条）
    · 流式响应（StreamingHttpResponse，压不了）
    · 服务器推送（SSE）/ 已经是 206 分段响应

关于「压完就没法 Nginx 压」：
    只看响应里有没有 Content-Encoding。有就不动，所以后面再套一层 Nginx
    （它自己的 gzip 模块会看到已有的 Content-Encoding 而跳过），不会双重压缩。

性能：
    gzip 用标准库的 zlib，级别 6（速度和压缩比的平衡点）。
    压缩结果按「路径 + 修改时间 + 大小」做进程内缓存 —— 静态文件改一次才会重算，
    不然每个页面请求都要把 102 KB 的 CSS 重压一遍，那才叫卡。
"""
import gzip
import io
import os
import threading
import time

from django.utils.cache import patch_vary_headers

# 这些类型值得压
值得压的后缀 = (
    ".css", ".js", ".html", ".htm", ".json", ".svg", ".txt", ".xml",
    ".map", ".webmanifest", ".ico", ".woff", ".ttf",
)

# 这些绝对不压（本身已是压缩格式，或者压了会坏）
不压的后缀 = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif",
    ".zip", ".gz", ".rar", ".7z",
    ".mp4", ".webm", ".mp3", ".m4a", ".ogg", ".wav",
    ".pdf", ".cur", ".ani", ".woff2",
)

最小字节 = 1024          # 小于 1KB 不压，gzip 头尾开销可能超过收益
压缩级别 = 6

# 压缩结果缓存：键是 (路径, 修改时间, 体积)，值是压好的字节
_缓存 = {}
_缓存锁 = threading.Lock()
_缓存上限 = 200


class 压缩中间件:
    """把文本类响应 gzip 掉。放在 MIDDLEWARE 末尾，好在最外层处理响应。"""

    def __init__(self, 下一个):
        self.下一个 = 下一个

    def __call__(self, 请求):
        回应 = self.下一个(请求)
        try:
            self._给页面加不缓存(回应)
            return self._试试压缩(请求, 回应) or 回应
        except Exception:
            # 压缩出任何问题都不能让页面 500，原样返回就好
            return 回应

    @staticmethod
    def _给页面加不缓存(回应):
        """页面（HTML）一律「每次都得回来问一遍」：Cache-Control: no-cache。

        为什么必须这么做（2026-11-30 踩的坑）：
            样式表地址带 ?m=<修改时间>，文件一改地址就变，本来不怕缓存。
            但**页面本身**从来没设过 Cache-Control，浏览器就按启发式自己猜着缓存。
            那天把 116KB 的 手帐.css 切成六份、旧名字全没了，
            浏览器里那份旧页面还在，它请求的 手帐.css 已经不存在 ——
            整整一份手帐排版拿不到，卡片塌掉、档案卡掉进正文。
            而且它不会自己好：旧页面一直从缓存里出来，只有手动刷新才重新取。
            用户看到的就是「第一次错乱，刷新才正常」。

            no-cache 的含义是「可以存，但每次用之前必须问服务器」。
            页面没有 ETag / Last-Modified，这一问就等于重新整页取，
            所以永远拿到当前版本的资源地址，不会再被旧页面的死链拖住。

        静态文件完全不受影响：它们不是 text/html，
        各自带着 7 天缓存和 ?m= 版本号，该省的一个字节都没多花。
        """
        if 回应.status_code >= 400:
            return
        类型 = (回应.get("Content-Type") or "").split(";")[0].strip().lower()
        if 类型 != "text/html":
            return
        if 回应.get("Cache-Control"):
            return
        回应["Cache-Control"] = "no-cache"

    def _试试压缩(self, 请求, 回应):
        # ---- 客户端要不要
        接受 = (请求.META.get("HTTP_ACCEPT_ENCODING") or "").lower()
        if "gzip" not in 接受:
            return None
        # ---- 是不是能压的响应
        if 回应.status_code != 200:
            return None
        if 回应.get("Content-Encoding"):
            return                                   # 已经压过了
        if 回应.get("Content-Disposition", "").startswith("attachment"):
            return                                   # 下载文件别动

        类型 = (回应.get("Content-Type") or "").split(";")[0].strip().lower()

        路径 = 请求.path
        后缀 = os.path.splitext(路径)[1].lower()
        if 后缀 in 不压的后缀:
            return None
        # 有后缀的按后缀判断；没有后缀的（比如页面）看内容类型
        if 后缀:
            if 后缀 not in 值得压:
                return None
        elif not (类型.startswith("text/") or 类型 in ("application/json", "application/javascript",
                                                      "application/xml", "image/svg+xml")):
            return None
        if 类型.startswith(("image/", "audio/", "video/", "font/")) and 类型 != "image/svg+xml":
            return None

        # ---- 取内容
        # 静态文件走的是 FileResponse（streaming=True），不能直接读 .content，
        # 但它都是几十 KB 的小文件，整个读进来压一次比流式省得多（而且有缓存）。
        # 真正的流式响应（SSE、大文件下载）仍然跳过。
        内容 = None
        来自文件 = None
        if getattr(回应, "streaming", False):
            文件 = getattr(回应, "file_to_stream", None) or getattr(回应, "file", None)
            是否文件 = getattr(回应, "file_to_stream", None) is not None or \
                (文件 is not None and hasattr(文件, "read"))
            if not 是否文件 or 文件 is None:
                return None
            try:
                位 = 文件.tell() if hasattr(文件, "tell") else None
                文件.seek(0)
                内容 = 文件.read()
                if 位 is not None:
                    文件.seek(位)
                else:
                    文件.seek(0)
                来自文件 = 文件
            except Exception:
                return None
        else:
            try:
                内容 = 回应.content
            except Exception:
                return None

        if not 内容 or len(内容) < 最小字节:
            return None

        # ---- 静态文件可以缓存压缩结果，页面每次都新鲜算
        键 = None
        if 后缀:
            键 = (路径, len(内容), str(回应.get("Last-Modified") or ""))
            with _缓存锁:
                已有 = _缓存.get(键)
            if 已有 is not None:
                return self._换成压缩的(回应, 已有)

        压缩后 = self._压(内容)
        if 压缩后 is None or len(压缩后) >= len(内容):
            return                                   # 压不动就不压（比如本来就很小的 JSON）

        if 键 is not None:
            with _缓存锁:
                if len(_缓存) > _缓存上限:
                    _缓存.clear()
                _缓存[键] = 压缩后

        return self._换成压缩的(回应, 压缩后)

    @staticmethod
    def _压(内容):
        try:
            缓 = io.BytesIO()
            with gzip.GzipFile(fileobj=缓, mode="wb", compresslevel=压缩级别, mtime=0) as 压:
                压.write(内容)
            return 缓.getvalue()
        except Exception:
            return None

    @staticmethod
    def _换成压缩的(回应, 压缩后):
        """把响应换成「压好的字节」。

        为什么不是直接改 回应.content：
            静态文件走 FileResponse，内容是 _iterator 边读文件边发的，
            给它赋 content 是无效的（Setting content 只是设置 _container，迭代器照旧）。
            所以这里整体换成一个普通 HttpResponse —— 我们已经有全部字节了，
            再按「一次发完」的方式返回最直接。
        """
        from django.http import HttpResponse

        旧 = HttpResponse(压缩后, status=回应.status_code,
                          content_type=回应.get("Content-Type") or "application/octet-stream")
        旧["Content-Encoding"] = "gzip"
        旧["Content-Length"] = str(len(压缩后))
        # 把原来的头（缓存、CSP、X-Frame-Options…）原样搬过来，只跳过和长度、编码有关的
        for 键, 值 in 回应.items():
            if 键.lower() in ("content-length", "content-encoding", "content-type", "vary"):
                continue
            旧[键] = 值
        # 同一个地址可能压也可能不压，缓存必须按 Accept-Encoding 分开存，否则会把
        # 压缩过的版本发给不支持 gzip 的客户端
        patch_vary_headers(旧, ("Accept-Encoding",))
        return 旧


def 清缓存():
    """改完静态文件想立刻生效时用（正常不用管：键里有体积和修改时间）。"""
    with _缓存锁:
        _缓存.clear()


# ---------------------------------------------------------------- 给静态视图用
# 静态文件在 站点/urls.py 的 静态视图 里就地压（那边说明为什么不能靠中间件）。
# 这两个函数把「该不该压」和「压 + 缓存」暴露出去，免得规则写两份。
def 可压缩Path(全路径):
    """这个文件值不值得压。看后缀，不看 MIME（没读文件也能判断）。"""
    后缀 = os.path.splitext(全路径)[1].lower()
    if 后缀 in 不压的后缀:
        return False
    return 后缀 in 值得压的后缀


def 压缩字节(全路径, 原始):
    """压好返回字节；不值得压（压不动、太小）返回 None。

    结果按「路径 + 体积 + 修改时间」缓存：同一个 CSS 第二次请求直接拿现成的，
    不用把 100 KB 重新压一遍（那才是真卡）。
    """
    if len(原始) < 最小字节:
        return None
    try:
        戳 = os.path.getmtime(全路径)
    except OSError:
        戳 = 0
    键 = (全路径, len(原始), 戳)
    with _缓存锁:
        已有 = _缓存.get(键)
    if 已有 is not None:
        return 已有

    压好 = 压缩中间件._压(原始)
    if 压好 is None or len(压好) >= len(原始):
        return None
    with _缓存锁:
        if len(_缓存) > _缓存上限:
            _缓存.clear()
        _缓存[键] = 压好
    return 压好
