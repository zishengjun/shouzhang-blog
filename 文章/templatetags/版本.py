# -*- coding: utf-8 -*-
"""模板标签：带版本号的静态文件地址。

为什么要有这个：
    本站的静态文件给了很长的缓存（样式表是 7 天，见 站点/urls.py 的 静态视图）。
    目的是让访问者不用每次重新下载二十几份 CSS —— 但也带来一个副作用：
    **改了 CSS 如果不改地址，浏览器根本不会来拿新的**。

    以前是手写 `?v=3`、`?v=4` 这样人工往上加。这个办法靠人记得住，
    忘一次就会出现「代码明明改了，手机上看着还是老样子」——
    2026-11 那一轮手机端改版就栽在这上面：后台.css 改了四版，
    模板里还写着 `?v=7`，怎么刷新都没用。

    现在改成按**文件的修改时间**自动算：
        {% 版本 '样式/后台.css' %}
        → /静态/样式/后台.css?m=1795012345
    文件一改，m 立刻变，浏览器就会重新下。人不用管，也不会忘。

    为什么用 mtime 而不是文件内容哈希：
        哈希要读整个文件算一遍，每次渲染都算太浪费；
        mtime 是 os.stat 的一次系统调用，几乎不要钱。
        用 mtime 唯一的"缺点"是部署时如果 rsync 保留了旧时间戳，
        版本号可能不变 —— 但那种情况下文件内容也确实没变，
        变了内容却不改 mtime 是很反常的，真要遇到就把时间戳打新。
"""
import os

from django import template
from django.conf import settings
from django.templatetags.static import static

register = template.Library()


@register.simple_tag
def 版本(相对路径):
    """返回带 ?m=<修改时间> 的静态文件地址。

    路径找不到时退回不带版本号的地址 —— 宁可没版本号，也别让页面 500。
    """
    地址 = static(相对路径)

    # 找到这个文件在磁盘上的真实位置：静态目录可能有多个
    根们 = list(getattr(settings, "STATICFILES_DIRS", []) or [])
    时间 = 0
    for 根 in 根们:
        全 = os.path.join(str(根), 相对路径.replace("/", os.sep))
        if os.path.isfile(全):
            try:
                时间 = int(os.path.getmtime(全))
            except OSError:
                时间 = 0
            break

    if not 时间:
        return 地址
    分隔 = "&" if "?" in 地址 else "?"
    return "%s%sm=%d" % (地址, 分隔, 时间)