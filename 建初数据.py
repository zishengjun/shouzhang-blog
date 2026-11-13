# -*- coding: utf-8 -*-
"""建管理员 + 建几个分类 + 写第一篇示例文章。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python manage.py shell < 建初数据.py
或者：
    python 建初数据.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django

django.setup()

import 配置 as 本机配置
from django.contrib.auth.models import User
from 文章.models import 分类, 文章, 标签

print("=" * 60)

# ---------------------------------------------------------------- 管理员
用户名 = 本机配置.管理员["用户名"]
if not User.objects.filter(username=用户名).exists():
    用户 = User.objects.create_superuser(
        用户名,
        本机配置.管理员["邮箱"],
        本机配置.管理员["密码"],
    )
    print("1) 建了管理员:", 用户名)
else:
    用户 = User.objects.get(username=用户名)
    用户.set_password(本机配置.管理员["密码"])
    用户.is_superuser = True
    用户.is_staff = True
    用户.save()
    print("1) 管理员已存在，重置密码:", 用户名)

# ---------------------------------------------------------------- 分类
分类表 = [
    ("动态", "动态", "随手记两句", 1),
    ("emo", "emo", "心情不好的时候", 2),
    ("学习", "学习", "读书、写代码的笔记", 3),
    ("生活", "生活", "吃饭、走路、看天", 4),
    ("作品", "作品", "自己做的工具和玩具", 5),
]
已建 = 0
for 名, 别, 描, 序 in 分类表:
    对象, 新 = 分类.objects.get_or_create(别名=别, defaults={"名字": 名, "描述": 描, "排序": 序})
    if 新:
        已建 += 1
print("2) 分类：新建 %d 个，现有 %d 个" % (已建, 分类.objects.count()))

# ---------------------------------------------------------------- 标签
标签表 = ["Python", "Django", "前端", "MySQL", "随笔"]
已建 = 0
for 名 in 标签表:
    对象, 新 = 标签.objects.get_or_create(别名=名.lower(), defaults={"名字": 名})
    if 新:
        已建 += 1
print("3) 标签：新建 %d 个，现有 %d 个" % (已建, 标签.objects.count()))

# ---------------------------------------------------------------- 示例文章
if not 文章.objects.filter(标题="你好，世界").exists():
    正文 = """这是一个用 **Django + MariaDB** 搭起来的个人博客。

## 为什么是这个组合

因为博客的核心不是炫技，是**能稳定地写下去**。所以选了两个最省心的东西：

- Django 自带后台，写文章不用自己画界面
- MariaDB 就装在本地，备份就是一个文件夹

## 怎么写文章

登录 <a href="/后台/">写作后台</a>，点「文章」，用 Markdown 写。

## 代码长这样

```python
def 打招呼(名字):
    return f"你好，{名字}"

print(打招呼("世界"))
```

## 表格也支持

| 项目 | 值 |
| --- | --- |
| 后端 | Django 5.0 |
| 数据库 | MariaDB 10.11 |
| 前端 | 模板 + Vue 3 |

> 因为热爱，所以才有动力。

就先这样，往后慢慢加。
"""
    对象 = 文章.objects.create(
        标题="你好，世界",
        别名="hello-world",
        正文=正文,
        分类=分类.objects.filter(别名="生活").first(),
        作者=用户,
        已发布=True,
        置顶=True,
    )
    对象.标签.set(标签.objects.filter(名字__in=["随笔"]))
    print("4) 写了第一篇:", 对象.标题, "->", 对象.网址())
else:
    print("4) 示例文章已存在")

# ---------------------------------------------------------------- 汇总
print("-" * 60)
print("文章 %d 篇（已发布 %d）" % (文章.objects.count(), 文章.objects.filter(已发布=True).count()))
print("管理员：%s / %s" % (用户名, 本机配置.管理员["密码"]))
print("=" * 60)
