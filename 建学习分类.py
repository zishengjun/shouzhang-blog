# -*- coding: utf-8 -*-
"""建学习分类树（避让已存在的分类）。可重复运行。

现状：学习 下已有「前端」（7 篇旧前端笔记）和「考研英语学习」。
「前端」直接复用，不新建同名的 —— 名字字段有唯一约束，撞了会报 IntegrityError。

跑法：python 建学习分类.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")
import django

django.setup()

from 文章.models import 分类

# (名字, 别名, 上级别名, 描述, 排序)
# 已存在的分类只补描述和排序，不改名字/上级，避免动到用户已有的数据。
树 = [
    # 二级：四大方向
    ("前端", "前端", "学习", "浏览器这一侧：HTML/CSS、JavaScript、框架、工程化。", 10),
    ("后端", "后端", "学习", "服务器这一侧：Python、Django、FastAPI、Node、缓存与队列。", 20),
    ("建站", "建站", "学习", "把站跑到公网上：Linux、Nginx、Docker、部署与联调。", 30),
    ("工具", "工具库", "学习", "天天要用但不属于前后端的东西：Git、构建、编辑器。", 40),

    # 前端下面
    ("HTML / CSS", "html-css", "前端", "从盒模型到响应式，页面长什么样全靠它。", 11),
    ("JavaScript", "javascript", "前端", "语言本身：作用域、原型、异步、DOM、XHR。", 12),
    ("前端工程化", "工程化", "前端", "模块化、打包、构建、脚手架。", 13),
    ("Vue3", "vue3", "前端", "组合式 API、响应式原理、路由、状态管理。", 14),
    ("React / Next.js", "react-next", "前端", "React 本身 + Next.js 的服务端渲染与路由。", 15),
    ("TypeScript", "typescript", "前端", "给 JavaScript 加类型，以及类型体操。", 16),

    # 后端下面
    ("Python", "python", "后端", "语言基础、标准库、虚拟环境、常用写法。", 21),
    ("Django", "django", "后端", "MVT、ORM、模板、中间件、自写后台。", 22),
    ("FastAPI", "fastapi", "后端", "异步框架、Pydantic、依赖注入、自动文档。", 23),
    ("Node.js", "nodejs", "后端", "运行时、fs、http、npm 生态。", 24),
    ("Redis / Celery", "redis-celery", "后端", "缓存、队列、定时任务、异步任务。", 25),

    # 建站下面
    ("Linux / SSH", "linux-ssh", "建站", "命令行、权限、进程、远程登录与传文件。", 31),
    ("Nginx / 反向代理", "nginx", "建站", "静态资源、反向代理、HTTPS、前缀部署。", 32),
    ("Docker", "docker", "建站", "镜像、容器、Compose、把服务打包带走。", 33),
    ("CI / CD", "ci-cd", "建站", "自动测试、自动构建、自动发布。", 34),
    ("接口联调", "接口联调", "建站", "前后端对着接口吵架，以及怎么少吵。", 35),

    # 工具下面
    ("Git", "git", "工具库", "版本控制、分支、合并、改写历史。", 41),
    ("构建与包管理", "构建工具", "工具库", "npm/pnpm、Vite、依赖管理。", 42),
]


def 主():
    新建数, 已有数 = 0, 0
    for 名字, 别名, 上级别名, 描述, 排序 in 树:
        上 = 分类.objects.filter(别名=上级别名).first()
        if 上 is None:
            print(f"  !! 找不到上级「{上级别名}」，跳过 {名字}")
            continue

        已有 = 分类.objects.filter(别名=别名).first()
        if 已有:
            已有数 += 1
            # 只补描述和排序，不动名字和上级 —— 可能被用户手动调整过
            改了 = []
            if not 已有.描述:
                已有.描述 = 描述
                改了.append("描述")
            if 已有.排序 != 排序:
                已有.排序 = 排序
                改了.append("排序")
            if 改了:
                已有.save(update_fields=改了)
                print(f"  已有  {已有.路径()}（补了 {'/'.join(改了)}）")
            else:
                print(f"  已有  {已有.路径()}")
            continue

        对象 = 分类.objects.create(名字=名字, 别名=别名, 上级=上, 描述=描述, 排序=排序)
        新建数 += 1
        print(f"  新建  {对象.路径()}")

    print(f"\n新建 {新建数} 个，已有 {已有数} 个")
    print("\n分类树：")
    for 一级 in 分类.objects.filter(上级__isnull=True).order_by("排序", "id"):
        print(f"  {一级.名字}")
        for 二级 in 一级.子分类.all().order_by("排序", "id"):
            数 = 二级.文章数(含下级=True)
            print(f"    ├─ {二级.名字:18} {数} 篇")


if __name__ == "__main__":
    主()
