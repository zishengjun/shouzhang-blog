# -*- coding: utf-8 -*-
"""验证「上传图片 → 插入正文 → 前台显示」这条完整链路。

为什么单独跑：这条链路穿过三层（上传接口 → Markdown 存储 → 渲染补前缀），
任何一层错了都是「图显示不出来」，但原因完全不同，得一次测到底。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 测图片链路.py
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django

django.setup()

from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.db import transaction  # noqa: E402
from django.test import Client  # noqa: E402
from PIL import Image  # noqa: E402

from 文章.models import 文章  # noqa: E402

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


def 做图(宽=60, 高=40, 色=(90, 120, 220)):
    缓冲 = io.BytesIO()
    Image.new("RGB", (宽, 高), 色).save(缓冲, "PNG")
    return 缓冲.getvalue()


客 = Client()
import 配置 as 本机配置
客.login(username=本机配置.管理员["用户名"], password=本机配置.管理员["密码"])

print("=" * 62)

# ---------------------------------------------------------------- 1 上传
图 = SimpleUploadedFile("链路测试.png", 做图(), content_type="image/png")
回应 = 客.post("/写/上传/", {"文件": 图, "种类": "图"})
数据 = 回应.json()
断言("上传返回 200", 回应.status_code == 200, 回应.status_code)
断言("  返回 ok", 数据.get("ok") is True, 数据)

正文路径 = 数据.get("路径") or ""
断言("  路径带 上传/ 前缀", 正文路径.startswith("上传/文内图/"), 正文路径)
断言("  网址带 /上传/ 前缀", (数据.get("网址") or "").startswith("/上传/"), 数据.get("网址"))

# 图片本身能取到
取 = 客.get(数据.get("网址") or "/")
# static.serve 返回的是 FileResponse（流式的），没有 .content 属性，得读 streaming_content
图长度 = sum(len(块) for 块 in 取.streaming_content) if 取.status_code == 200 else 0
断言("  上传的图能访问", 取.status_code == 200 and 图长度 > 0, (取.status_code, 图长度))

# ---------------------------------------------------------------- 2 存进正文
try:
    with transaction.atomic():
        回应 = 客.post(
            "/写/文章/新/",
            {
                "标题": "图片链路自测",
                "正文": "看图：\n\n![链路](" + 正文路径 + ")\n\n完",
                "已发布": "1",
                "继续写": "0",
            },
        )
        断言("发文成功", 回应.status_code == 302, 回应.status_code)

        篇 = 文章.objects.filter(标题="图片链路自测").first()
        断言("文章入库", 篇 is not None)

        if 篇:
            断言("  正文里存的是相对路径", 正文路径 in 篇.正文, 篇.正文[:100])

            # ------------------------------------------------------ 3 渲染
            网页 = 篇.正文网页()
            断言("渲染结果里有 img", "<img" in 网页, 网页[:150])
            # 关键：src 必须是 /上传/... 而不是 上传/...
            断言(
                "  src 补成了 /上传/ 开头",
                'src="/上传/' in 网页,
                网页[:200],
            )

            命中 = re.search(r'<img[^>]+src="([^"]+)"', 网页)
            断言("  能从句子里抠出地址", 命中 is not None, 网页[:150])

            if 命中:
                地址 = 命中.group(1)
                断言("  地址以 / 开头（不会被当成相对路径）", 地址.startswith("/"), 地址)

                # -------------------------------------------------- 4 前台
                前台 = Client()
                页 = 前台.get(地址)
                断言("  匿名访客也能取到图", 页.status_code == 200, 页.status_code)
                断言("  返回的是图片", "image" in (页.headers.get("Content-Type") or ""),
                     页.headers.get("Content-Type"))

                # 文章页本身能打开，且页里有这张图
                文章页 = 前台.get(篇.网址())
                断言("  文章页 200", 文章页.status_code == 200, 文章页.status_code)
                断言(
                    "  文章页里有这张图",
                    地址 in 文章页.content.decode("utf-8", "replace"),
                    地址,
                )
            raise RuntimeError("测完回滚")
except RuntimeError:
    pass

断言("测试文章已回滚", 文章.objects.filter(标题="图片链路自测").count() == 0)

# ---------------------------------------------------------------- 5 清掉测试图
for 相对 in ["文内图/链路测试.png"]:
    全 = os.path.join("上传", 相对)
    if os.path.exists(全):
        os.remove(全)
        print("  清掉了测试图 " + 全)

print("-" * 62)
print("通过 %d，失败 %d" % (通过, 失败))
print("=" * 62)
sys.exit(0 if 失败 == 0 else 1)
