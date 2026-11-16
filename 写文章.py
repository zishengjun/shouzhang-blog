# -*- coding: utf-8 -*-
"""批量写文章：从一个 JSON 清单读标题/分类/日期/正文，写进数据库。

为什么用清单而不是硬编码：一次写几十篇，内容和时间线都放在数据里好核对，
脚本只负责「按清单落库」，出问题回滚也简单。

清单格式（每项）：
    {
      "标题": "...",
      "别名": "...",            可省，用标题生成
      "分类": "别名",            分类别名，必须是 分类.别名
      "日期": "2024-04-20",     发布时间
      "摘要": "...",            可省，留空自动从正文抠
      "标签": ["Vue3", "..."],   可省
      "正文": "Markdown 原文"
    }

跑法：
    python 写文章.py 清单.json           # 预览，不写库
    python 写文章.py 清单.json --写      # 真的写进去
    python 写文章.py 清单.json --写 --覆盖  # 已存在的按标题更新正文
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
import django

django.setup()

from datetime import datetime

from django.contrib.auth.models import User
from django.utils import timezone

from 文章.models import 分类, 文章, 标签


def 生成别名(标题):
    """标题 -> 网址别名。中文可以直接当别名，去掉标点即可。"""
    名 = re.sub(r"[^\w\u4e00-\u9fa5\-]+", "-", 标题).strip("-")
    return 名[:80] or "未命名"


def 主():
    清单路径 = sys.argv[1] if len(sys.argv) > 1 else ""
    if not 清单路径 or not os.path.isfile(清单路径):
        print("用法：python 写文章.py <清单.json> [--写] [--覆盖]")
        return 1

    真写 = "--写" in sys.argv
    覆盖 = "--覆盖" in sys.argv

    with open(清单路径, "r", encoding="utf-8") as f:
        清单 = json.load(f)

    print(f"清单：{清单路径}  共 {len(清单)} 篇  {'（写库）' if 真写 else '（预览）'}")
    print("=" * 70)

    作者 = User.objects.filter(is_staff=True).first()
    新建数 = 更新数 = 跳过数 = 0
    失败 = []

    for 序, 项 in enumerate(清单, 1):
        标题 = (项.get("标题") or "").strip()
        分类别名 = (项.get("分类") or "").strip()
        日期 = (项.get("日期") or "").strip()
        正文 = 项.get("正文") or ""

        if not 标题 or not 正文:
            失败.append((序, 标题 or "(无标题)", "缺标题或正文"))
            continue

        类 = 分类.objects.filter(别名=分类别名).first()
        if 类 is None:
            失败.append((序, 标题, f"找不到分类「{分类别名}」"))
            continue

        try:
            if len(日期) == 10:
                发布 = datetime.strptime(日期, "%Y-%m-%d")
            else:
                发布 = datetime.strptime(日期, "%Y-%m-%d %H:%M")
        except ValueError:
            失败.append((序, 标题, f"日期格式不对：{日期}"))
            continue

        别名 = (项.get("别名") or 生成别名(标题)).strip()
        已有 = 文章.objects.filter(标题=标题).first()

        if 已有 and not 覆盖:
            跳过数 += 1
            print(f"  [{序:3}] 已存在，跳过  {标题}")
            continue

        if 真写:
            if 已有:
                篇 = 已有
                更新数 += 1
            else:
                篇 = 文章()
                新建数 += 1
            篇.标题 = 标题
            篇.别名 = 已有.别名 if 已有 else 别名
            篇.正文 = 正文
            篇.摘要 = (项.get("摘要") or "").strip()
            篇.分类 = 类
            篇.作者 = 作者
            篇.已发布 = True
            篇.发布时间 = 发布
            篇.save()
            for 签 in 项.get("标签") or []:
                标, _ = 标签.objects.get_or_create(名字=签, defaults={"别名": 生成别名(签)})
                篇.标签.add(标)
            字数 = len(re.sub(r"\s", "", 正文))
            print(f"  [{序:3}] {'更新' if 已有 else '新建'}  {日期}  {类.名字:12} {字数:5}字  {标题}")
        else:
            字数 = len(re.sub(r"\s", "", 正文))
            print(f"  [{序:3}] {日期}  {类.名字:12} {字数:5}字  {标题}")

    print("=" * 70)
    if 失败:
        print(f"失败 {len(失败)} 篇：")
        for 序, 标题, 原因 in 失败:
            print(f"  [{序}] {标题}  <- {原因}")
    if 真写:
        print(f"新建 {新建数}，更新 {更新数}，跳过 {跳过数}，失败 {len(失败)}")
    else:
        print(f"预览完成，跳过 {跳过数}，失败 {len(失败)}（加 --写 才入库）")
    return 0 if not 失败 else 1


if __name__ == "__main__":
    sys.exit(主())
