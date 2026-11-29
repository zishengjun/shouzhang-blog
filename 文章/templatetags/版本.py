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

2026-11-30（第 4 层：构建期压缩）：
    样式表会优先指向 静态/样式/压缩/*.min.css（由 项目根目录的 压缩样式.py 生成）。
    实测 26 份 CSS 压完 gzip 从 201KB 降到 103KB，省一半。
    判先后很要紧：源文件改了却没重新压，这里会自动退回源文件 ——
    宁可多传几 KB，也不能让线上继续用旧样式。
"""
import os

from django import template
from django.conf import settings
from django.templatetags.static import static

register = template.Library()

压缩子目录 = "压缩"


def _找文件(相对路径):
    """在静态目录里找这个文件的真实路径，返回 (路径, 修改时间)；找不到返回 ("", 0)。"""
    根们 = list(getattr(settings, "STATICFILES_DIRS", []) or [])
    for 根 in 根们:
        全 = os.path.join(str(根), 相对路径.replace("/", os.sep))
        if os.path.isfile(全):
            try:
                return 全, int(os.path.getmtime(全))
            except OSError:
                return 全, 0
    return "", 0


def _压缩副本(相对路径):
    """样式表如果有一份不比源文件旧的压缩副本，就返回 (副本路径, 副本时间)。"""
    if not 相对路径.startswith("样式/") or not 相对路径.endswith(".css"):
        return None
    目录, 名 = 相对路径.rsplit("/", 1)
    副本 = "%s/%s/%s.min.css" % (目录, 压缩子目录, 名[:-4])
    _, 源时间 = _找文件(相对路径)
    副本路, 副本时间 = _找文件(副本)
    if not 副本路 or not 副本时间:
        return None
    if 源时间 and 副本时间 < 源时间:
        return None
    return 副本, 副本时间


@register.simple_tag
def 版本(相对路径):
    """返回带 ?m=<修改时间> 的静态文件地址。

    样式表优先用压缩副本（见文件头 2026-11-30 那段）。
    路径找不到时退回不带版本号的地址 —— 宁可没版本号，也别让页面 500。
    """
    副本 = _压缩副本(相对路径)
    if 副本:
        副本路, 副本时间 = 副本
        return "%s?m=%d" % (static(副本路), 副本时间)

    地址 = static(相对路径)
    _, 时间 = _找文件(相对路径)
    if not 时间:
        return 地址
    分隔 = "&" if "?" in 地址 else "?"
    return "%s%sm=%d" % (地址, 分隔, 时间)
