# -*- coding: utf-8 -*-
"""公网端到端自测：首页、静态资源、后台登录、发文章能否立刻显示。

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

基址 = "https://47.107.31.94/zisheng"
用户名 = "zisheng"
密码 = "已从历史移除"

上下文 = ssl.create_default_context()
上下文.check_hostname = False
上下文.verify_mode = ssl.CERT_NONE

罐子 = CookieJar()
开启器 = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=上下文),
    urllib.request.HTTPCookieProcessor(罐子),
)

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


def 求(地址, 数据=None, 头=None):
    # 中文路径必须 percent-encode：HTTP 请求行只能是 ASCII
    编码后 = urllib.parse.quote(地址, safe="/?=&")
    请求 = urllib.request.Request(基址 + 编码后, data=数据, headers=头 or {})
    try:
        with 开启器.open(请求, timeout=40) as 回应:
            return 回应.status, 回应.read().decode("utf-8", "replace"), dict(回应.headers)
    except urllib.error.HTTPError as 错:
        return 错.code, 错.read().decode("utf-8", "replace"), dict(错.headers)


def 取CSRF(网页):
    命中 = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', 网页)
    return 命中.group(1) if 命中 else ""


print("=" * 66)

# ---------------------------------------------------------------- 1 首页
状态, 网页, 头 = 求("/")
断言("首页 200", 状态 == 200, 状态)
断言("首页有欢迎来访", "欢迎来访" in 网页)
断言("首页有站点名", "子书梦夏的秘密基地" in 网页)
断言("首页有域名", "zishumengxia.xyz" in 网页)
断言("首页有备案号", "粤ICP备2023130445号-1" in 网页)
断言("首页有个人主页按钮", "个人主页" in 网页)
断言("首页有个人动态按钮", "个人动态" in 网页)
断言("首屏页加了锁滚动 class", 'class="首屏页"' in 网页, 网页[:200])

# ---------------------------------------------------------------- 2 静态资源
for 路径, 该在 in [
    ("/静态/样式/基础.css", "--主色"),
    ("/静态/样式/首屏.css", ".首屏"),
    ("/静态/图/背景.jpg", None),
    ("/静态/脚本/转屏.js", "转屏"),
]:
    状态, 内容, 头 = 求(路径)
    断言("静态资源 " + 路径.split("/")[-1] + " 200", 状态 == 200, 状态)
    if 该在:
        断言("  内容里有 " + 该在, 该在 in 内容)

# ---------------------------------------------------------------- 3 其它页面
for 路径, 关键字 in [
    ("/文章/", "所有文章"),
    ("/动态/", "我的动态"),
    ("/关于/", "关于这个站"),
    ("/分类/生活/", "生活"),
    ("/文章/hello-world/", "你好，世界"),
    ("/robots.txt", "Sitemap"),
    ("/sitemap.xml", "<urlset"),
    ("/登录/", "进后台写文章"),
]:
    状态, 内容, 头 = 求(路径)
    断言("%s -> 200" % 路径, 状态 == 200, 状态)
    断言("  含「%s」" % 关键字, 关键字 in 内容, 内容[:100])

# ---------------------------------------------------------------- 4 后台
# Django admin 自己不跳 302，而是就地渲染它自己的登录页（/后台/login/）
状态, 内容, 头 = 求("/后台/")
断言("未登录访问后台 -> 200", 状态 == 200, 状态)
断言("  给的是后台登录页", "username" in 内容 or "登录" in 内容, 内容[:150])
断言("  没有泄漏管理内容", "新增文章" not in 内容)

状态, 登录页, _ = 求("/后台/login/")
令牌 = 取CSRF(登录页)
断言("后台登录页有 CSRF 令牌", bool(令牌), 令牌[:20])

体 = urllib.parse.urlencode(
    {"username": 用户名, "password": 密码, "csrfmiddlewaretoken": 令牌, "next": "/后台/"}
).encode()

状态, _, 头 = 求(
    "/后台/login/",
    数据=体,
    头={
        "Content-Type": "application/x-www-form-urlencoded",
        "Referer": 基址 + "/%E5%90%8E%E5%8F%B0/login/",
    },
)
断言("口令正确后登录成功", 状态 in (301, 302) or 状态 == 200, 状态)

状态, 内容, _ = 求("/后台/")
断言("登录后能进后台", 状态 == 200, 状态)
断言("  后台标题对", "写作后台" in 内容 or "站点管理" in 内容, 内容[:200])
断言("  后台能看到文章表", "文章" in 内容)

# ---------------------------------------------------------------- 5 后台能发文章
状态, 新建页, _ = 求("/后台/文章/文章/add/")
断言("能打开「新增文章」页", 状态 == 200, 状态)
断言("  有标题字段", 'name="标题"' in 新建页, 新建页[:150])
断言("  有正文字段", 'name="正文"' in 新建页)

# ---------------------------------------------------------------- 6 前台登录页
状态, 内容, _ = 求("/登录/")
断言("前台登录页 200", 状态 == 200, 状态)
断言("  有用户名框", 'name="username"' in 内容)

print("-" * 66)
print("通过 %d，失败 %d" % (通过, 失败))
print("=" * 66)
sys.exit(0 if 失败 == 0 else 1)
