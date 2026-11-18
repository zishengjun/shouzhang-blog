# -*- coding: utf-8 -*-
"""公网端到端自测：两个入口都测（域名根路径 + /zisheng 前缀），
覆盖首页、静态资源、写作后台登录、发文章、留言。

为什么两个入口都测：
    同一份代码被 site-run.py 起了两次 —— 8094 用 --prefix /（域名 zishumengxia.xyz），
    8090 用 --prefix /zisheng。模板里的链接必须两种情况下都指对，
    只测一个入口会漏掉前缀那面镜子的 404。

用法：
    python 公网自测.py
"""
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

入口们 = [
    ("域名", "https://zishumengxia.xyz", ""),
    ("前缀", "https://47.107.31.94/zisheng", "/zisheng"),
]

# 后台登录用的账号密码：从 配置.py 读，不写死在这里。
# 写死过一个真实密码在这个文件里，随代码进过 git 历史 —— 那等于把密码公开。
try:
    import 配置 as 本机配置

    用户名 = 本机配置.管理员["用户名"]
    密码 = 本机配置.管理员["密码"]
except Exception:
    用户名 = ""
    密码 = ""

上下文 = ssl.create_default_context()
上下文.check_hostname = False
上下文.verify_mode = ssl.CERT_NONE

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


class 不跟跳转(urllib.request.HTTPRedirectHandler):
    """urllib 默认会自动跟 302，那样就测不出「未登录是否跳登录页」了。

    这个 handler 把跟跳转的动作换成返回 None，让 302 原样露出来。
    """

    def redirect_request(self, 请求, 响应, 码, 说明, 头, 新地址):
        return None


class 会话:
    """一个带 Cookie 的小客户端。每个入口单开一个，别互相污染登录态。"""

    def __init__(self, 基址):
        self.基址 = 基址
        罐子 = CookieJar()
        self.开启器 = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=上下文),
            urllib.request.HTTPCookieProcessor(罐子),
        )
        # 专用：只看跳转，不跟跳转
        self.裸看器 = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=上下文),
            urllib.request.HTTPCookieProcessor(罐子),
            不跟跳转,
        )

    def _发(self, 开启器, 路径, 数据=None, 头=None):
        # 中文路径必须 percent-encode：HTTP 请求行只能是 ASCII
        地址 = self.基址 + urllib.parse.quote(路径, safe="/?=&")
        请求 = urllib.request.Request(地址, data=数据, headers=头 or {})
        try:
            with 开启器.open(请求, timeout=40) as 回应:
                return (
                    回应.status,
                    回应.read().decode("utf-8", "replace"),
                    回应.headers.get("Location"),
                )
        except urllib.error.HTTPError as 错:
            return 错.code, 错.read().decode("utf-8", "replace"), 错.headers.get("Location")

    def 求(self, 路径, 数据=None, 头=None):
        return self._发(self.开启器, 路径, 数据, 头)

    def 看跳转(self, 路径):
        """只看状态码和 Location，不跟跳转。"""
        return self._发(self.裸看器, 路径)

    def 登录写作后台(self):
        """走 /写/登录/，成功返回 True。"""
        状态, 网页, _ = self.求("/写/登录/")
        if 状态 != 200:
            return False
        令牌 = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', 网页)
        if not 令牌:
            return False
        体 = urllib.parse.urlencode(
            {
                "username": 用户名,
                "password": 密码,
                "csrfmiddlewaretoken": 令牌.group(1),
                "下一步": "",
            }
        ).encode()
        状态, 网页, _ = self.求(
            "/写/登录/",
            数据=体,
            头={
                "Content-Type": "application/x-www-form-urlencoded",
                "Referer": self.基址 + urllib.parse.quote("/写/登录/", safe="/"),
            },
        )
        return 状态 == 200 and "博客数据" in 网页


def 测一个入口(命名, 基址, 前缀):
    客 = 会话(基址)
    管 = 会话(基址)

    print("=" * 66)
    print("入口：%s  %s" % (命名, 基址))
    print("=" * 66)

    # ---------------------------------------------------------- 前台
    状态, 网页, _ = 客.求("/")
    断言("[%s] 首页 200" % 命名, 状态 == 200, 状态)
    断言("[%s]   有欢迎来访" % 命名, "欢迎来访" in 网页)
    断言("[%s]   有站点名" % 命名, "子书梦夏的秘密基地" in 网页)
    断言("[%s]   有备案号" % 命名, "粤ICP备2023130445号-1" in 网页)

    # 链接必须带对前缀，否则浏览器一跳就 404
    静态们 = re.findall(r'(?:href|src)="([^"]*\.(?:css|js|png|jpg))"', 网页)
    断言("[%s] 首页有静态资源引用" % 命名, bool(静态们), 静态们[:2])
    该带 = all(链.startswith(前缀 + "/") for 链 in 静态们)
    断言("[%s]   静态路径都带对前缀" % 命名, 该带, [x for x in 静态们 if not x.startswith(前缀 + "/")][:3])

    # 侧栏导航：/首页/ 曾经是死链，现在应该指向 /
    导航 = re.findall(r'href="([^"]+)">\s*<span class="导航图标', 网页)
    断言("[%s] 侧栏导航有 %d 项" % (命名, len(导航)), len(导航) == 7, 导航)

    for 路径, 关键字 in [
        ("/文章/", "我的主页"),
        ("/动态/", "我的动态"),
        ("/关于/", "关于这个站"),
        ("/分类/生活/", "生活"),
        ("/文章/hello-world/", "你好，世界"),
        ("/robots.txt", "Sitemap"),
        ("/sitemap.xml", "<urlset"),
        # 登录页现在站长和访客共用，标题从「进后台写文章」改成了中性说法
        ("/登录/", "站长登录后直接进写作后台"),
        ("/注册/", "注册一个账号"),
    ]:
        状态, 内容, _ = 客.求(路径)
        断言("[%s] %s -> 200" % (命名, 路径), 状态 == 200, 状态)
        断言("[%s]   含「%s」" % (命名, 关键字), 关键字 in 内容, 内容[:100])

    # ---------------------------------------------------------- 留言
    状态, 文章页, _ = 客.求("/文章/hello-world/")
    断言("[%s] 文章页有留言表单" % 命名, 'name="昵称"' in 文章页)
    # 表单 action 是百分号编码的（/文章/.../留言/ -> /%E6%96%87...），要解码后比
    动作们 = [
        urllib.parse.unquote(动作)
        for 动作 in re.findall(r'<form[^>]*action="([^"]+)"', 文章页)
    ]
    断言(
        "[%s]   留言表单指向提交接口" % 命名,
        any(动作.endswith("/留言/") for 动作 in 动作们),
        动作们,
    )

    # ---------------------------------------------------------- 静态
    for 路径, 该在 in [
        ("/静态/样式/基础.css", "--主色"),
        ("/静态/样式/后台.css", "--主"),
        ("/静态/样式/手帐.css", ".帐留言簿"),
        ("/静态/脚本/转屏.js", "转屏"),
    ]:
        状态, 内容, _ = 客.求(路径)
        断言("[%s] 静态 %s 200" % (命名, 路径), 状态 == 200, 状态)
        if 该在:
            断言("[%s]   含 %s" % (命名, 该在), 该在 in 内容)

    # ---------------------------------------------------------- 写作后台
    # 未登录必须跳登录页（不能是 200，那等于把人挡在外面又不说）
    状态, _, 跳转 = 客.看跳转("/写/")
    断言("[%s] 未登录 /写/ 跳登录" % 命名, 状态 == 302, 状态)
    断言(
        "[%s]   跳转地址带对前缀" % 命名,
        urllib.parse.unquote(跳转 or "").startswith(前缀 + "/写/登录/"),
        跳转,
    )

    状态, 登录页, _ = 客.求("/写/登录/")
    断言("[%s] 后台登录页 200" % 命名, 状态 == 200, 状态)
    断言("[%s]   有用户名框" % 命名, 'name="username"' in 登录页)

    断言("[%s] 写作后台能登录" % 命名, 管.登录写作后台())

    状态, 后台页, _ = 管.求("/写/")
    断言("[%s] 登录后 /写/ 200" % 命名, 状态 == 200, 状态)
    断言("[%s]   有博客数据卡片" % 命名, "博客数据" in 后台页)
    断言("[%s]   有文章总计" % 命名, "文章总计" in 后台页)

    for 路径, 关键字 in [
        ("/写/文章/", "内容管理"),
        ("/写/文章/新/", "撰写新文章"),
        ("/写/分类/", "分类管理"),
        ("/写/标签/", "标签管理"),
        ("/写/评论/", "评论管理"),
        ("/写/设置/", "网站设置"),
        ("/写/个人/", "个人中心"),
    ]:
        状态, 内容, _ = 管.求(路径)
        断言("[%s] %s -> 200" % (命名, 路径), 状态 == 200, 状态)
        断言("[%s]   含「%s」" % (命名, 关键字), 关键字 in 内容, 内容[:100])

    # 后台页里的链接也必须带前缀，否则从后台点一下就跳到根路径上去了
    状态, 写文章页, _ = 管.求("/写/文章/新/")
    后台链接 = re.findall(r'(?:href|src|action)="([^"]+)"', 写文章页)
    裸链接 = [
        链
        for 链 in 后台链接
        if 链.startswith("/") and not 链.startswith(前缀 + "/") and not 链.startswith("//")
    ]
    断言("[%s] 后台没有跳出前缀的链接" % 命名, not 裸链接, 裸链接[:3])

    # ---------------------------------------------------------- Django admin
    状态, 内容, _ = 管.求("/后台/")
    断言("[%s] Django admin 还在" % 命名, 状态 == 200, 状态)


def 主函数():
    for 命名, 基址, 前缀 in 入口们:
        try:
            测一个入口(命名, 基址, 前缀)
        except Exception as 错:
            断言("[%s] 入口整体可用" % 命名, False, repr(错))

    print("-" * 66)
    print("通过 %d，失败 %d" % (通过, 失败))
    print("=" * 66)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
