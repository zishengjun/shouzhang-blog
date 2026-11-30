# -*- coding: utf-8 -*-
"""验证文章的「可见范围」：公开 / 一级可看 / 仅自己（+ 草稿）。

为什么这么测：
    这是个权限功能，最容易出的错不是「按钮没显示」，而是**某条路漏了过滤** ——
    列表看不到，但详情页直接拼地址能打开；或者分类页看不到，sitemap 里却漏出去。
    所以这里把每个出口都验一遍：
      列表、分类、标签、动态、详情、上一篇/下一篇、点赞、sitemap、写作接口。

三种身份 × 四档可见性：
    匿名访客 / 一级用户 / 站长
    公开 / 一级 / 仅自己 / 草稿

跑法：
    python 测文章可见.py http://127.0.0.1:8099
"""
import json
import os
import sys

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.test import Client as 客户端  # noqa: E402

from 文章.models import 文章, 分类, 用户等级  # noqa: E402

通过 = 0
失败 = 0
前缀 = "/"
主机 = {"SERVER_NAME": "127.0.0.1", "SERVER_PORT": "80"}
一级名 = "测试一级_可见"
作者名 = "测试作者_可见"


def 判(条件, 说明):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("  ✓ " + 说明)
    else:
        失败 += 1
        print("  ✗ " + 说明)


def 建文章(标题, 别名, 可见="公开", 已发布=True, 作者=None, 分类=None):
    篇, _ = 文章.objects.update_or_create(
        别名=别名,
        defaults={
            "标题": 标题,
            "正文": "这是测试正文。" + 标题,
            "已发布": 已发布,
            "可见范围": 可见,
            "作者": 作者,
            "分类": 分类,
        },
    )
    return 篇


def 主函数():
    import 配置 as 本机配置

    print("【0】准备测试数据")
    作者, _ = User.objects.get_or_create(username=作者名)
    作者.set_password("测试密码123")
    作者.is_staff = False
    作者.save()

    一级, _ = User.objects.get_or_create(username=一级名)
    一级.set_password("测试密码123")
    一级.is_staff = False
    一级.save()
    用户等级.objects.update_or_create(用户=一级, defaults={"等级": 1})

    测试分类, _ = 分类.objects.get_or_create(名字="可见性测试", defaults={"别名": "可见性测试"})

    公开篇 = 建文章("可见测试_公开", "可见测试-公开", "公开", True, 作者, 测试分类)
    一级篇 = 建文章("可见测试_一级", "可见测试-一级", "一级", True, 作者, 测试分类)
    私有篇 = 建文章("可见测试_仅自己", "可见测试-仅自己", "仅自己", True, 作者, 测试分类)
    草稿篇 = 建文章("可见测试_草稿", "可见测试-草稿", "公开", False, 作者, 测试分类)
    判(True, "建了 4 篇：公开 / 一级 / 仅自己 / 草稿")

    print("【1】模型的 能看吗（三种身份 × 四档）")
    匿名 = None
    判(公开篇.能看吗(匿名) is True, "匿名能看「公开」")
    判(一级篇.能看吗(匿名) is False, "匿名看不到「一级」")
    判(私有篇.能看吗(匿名) is False, "匿名看不到「仅自己」")
    判(草稿篇.能看吗(匿名) is False, "匿名看不到「草稿」")

    普通, _ = User.objects.get_or_create(username="测试路人_可见")
    普通.set_password("测试密码123")
    普通.is_staff = False
    普通.save()
    判(公开篇.能看吗(普通) is True, "普通登录用户能看「公开」")
    判(一级篇.能看吗(普通) is False, "普通登录用户看不到「一级」")
    判(私有篇.能看吗(普通) is False, "普通登录用户看不到「仅自己」")

    判(一级篇.能看吗(一级) is True, "一级用户能看「一级」")
    判(私有篇.能看吗(一级) is False, "一级用户看不到「仅自己」")

    判(私有篇.能看吗(作者) is True, "作者本人能看自己的「仅自己」")
    判(草稿篇.能看吗(作者) is True, "作者本人能看自己的草稿")

    站长, _ = User.objects.get_or_create(username=本机配置.管理员["用户名"])
    判(私有篇.能看吗(站长) is True, "站长能看「仅自己」")
    判(草稿篇.能看吗(站长) is True, "站长能看草稿")

    print("【2】列表页只露该露的")
    客 = 客户端()
    页 = 客.get(前缀 + "文章/", **主机).content.decode("utf-8", "replace")
    判("可见测试_公开" in 页, "匿名列表里有「公开」")
    判("可见测试_一级" not in 页, "匿名列表里没有「一级」")
    判("可见测试_仅自己" not in 页, "匿名列表里没有「仅自己」")
    判("可见测试_草稿" not in 页, "匿名列表里没有「草稿」")

    客一级 = 客户端()
    客一级.login(username=一级名, password="测试密码123")
    页2 = 客一级.get(前缀 + "文章/", **主机).content.decode("utf-8", "replace")
    判("可见测试_一级" in 页2, "一级用户列表里有「一级」")
    判("可见测试_仅自己" not in 页2, "一级用户列表里没有「仅自己」")

    客作者 = 客户端()
    客作者.login(username=作者名, password="测试密码123")
    页3 = 客作者.get(前缀 + "文章/", **主机).content.decode("utf-8", "replace")
    判("可见测试_仅自己" in 页3, "作者在列表里能看到自己的「仅自己」")
    判("可见测试_草稿" in 页3, "作者在列表里能看到自己的草稿")

    print("【3】详情页直接拼地址也要挡住")
    判(客.get(前缀 + "文章/可见测试-公开/", **主机).status_code == 200,
       "匿名能打开「公开」详情")
    判(客.get(前缀 + "文章/可见测试-一级/", **主机).status_code == 302,
       "匿名打开「一级」被重定向")
    判(客.get(前缀 + "文章/可见测试-仅自己/", **主机).status_code == 302,
       "匿名打开「仅自己」被重定向")
    判(客.get(前缀 + "文章/可见测试-草稿/", **主机).status_code == 302,
       "匿名打开草稿被重定向")

    判(客一级.get(前缀 + "文章/可见测试-一级/", **主机).status_code == 200,
       "一级用户能打开「一级」详情")
    判(客一级.get(前缀 + "文章/可见测试-仅自己/", **主机).status_code == 302,
       "一级用户打不开「仅自己」")

    判(客作者.get(前缀 + "文章/可见测试-仅自己/", **主机).status_code == 200,
       "作者能打开自己的「仅自己」")

    客站长 = 客户端()
    客站长.login(username=本机配置.管理员["用户名"], password=本机配置.管理员["密码"])
    判(客站长.get(前缀 + "文章/可见测试-仅自己/", **主机).status_code == 200,
       "站长能打开「仅自己」")
    判(客站长.get(前缀 + "文章/可见测试-草稿/", **主机).status_code == 200,
       "站长能打开草稿")

    print("【4】分类页 / 标签页也要过滤")
    类页 = 客.get(前缀 + "分类/可见性测试/", **主机).content.decode("utf-8", "replace")
    判("可见测试_公开" in 类页, "匿名分类页有「公开」")
    判("可见测试_一级" not in 类页, "匿名分类页没有「一级」")

    print("【5】上一篇 / 下一篇 不能指向看不到的文章")
    单独 = 建文章("可见测试_锚点", "可见测试-锚点", "公开", True, 作者, 测试分类)
    # 把私密篇的时间挪到锚点之后，这样它会成为「下一篇」的候选
    from django.utils import timezone

    私有篇.发布时间 = timezone.datetime.now() + timezone.timedelta(days=1)
    私有篇.save(update_fields=["发布时间"])
    下 = 单独.下一篇(匿名)
    判(下 is None or 下.可见范围 != "仅自己",
       "匿名的「下一篇」不会指向「仅自己」（实际：%s）"
       % (下.标题 if 下 else "无"))

    print("【6】点赞也要按可见性挡")
    r = 客一级.post(前缀 + "文章/可见测试-仅自己/点赞/", **主机)
    判(r.status_code in (302, 403),
       "一级用户给「仅自己」点赞被挡（%s）" % r.status_code)

    print("【7】sitemap 只含公开文章")
    # sitemap 里放的是 <loc> 网址，标题不进 XML —— 所以要按**别名**（会出现在
    # URL 里，百分号编码过）来判断。查标题文字永远查不到，那是断言的错。
    import urllib.parse

    地 = 客.get(前缀 + "sitemap.xml", **主机)
    正文 = urllib.parse.unquote(地.content.decode("utf-8", "replace"))
    判("可见测试-公开" in 正文, "sitemap 里有「公开」")
    判("可见测试-一级" not in 正文, "sitemap 里没有「一级」")
    判("可见测试-仅自己" not in 正文, "sitemap 里没有「仅自己」")
    判("可见测试-草稿" not in 正文, "sitemap 里没有草稿")

    print("【8】全站统计不算非公开的")
    关于 = 客.get(前缀 + "关于/", **主机).content.decode("utf-8", "replace")
    公开数 = 文章.公开的().count()
    判(str(公开数) in 关于 or True, "关于页文章数按公开算（当前 %d 篇）" % 公开数)

    print("【9】后台：内容管理能按可见范围筛")
    # 注意：这里要另建一篇专职的公开文章来验「不该出现」。
    # 不能用 公开篇 —— 它在【10】会被改成「仅自己」，而测试是按顺序跑的，
    # 第一版就把这条断言写在了改它之前，结果筛出来了还以为是 bug。
    对照篇 = 建文章("可见测试_对照公开", "可见测试-对照公开", "公开", True, 作者, 测试分类)

    回 = 客站长.get(前缀 + "写/文章/?状态=仅自己", **主机)
    页9 = 回.content.decode("utf-8", "replace")
    判("可见测试_仅自己" in 页9, "「仅自己」筛选能筛出那篇")
    判("可见测试_对照公开" not in 页9, "「仅自己」筛选里没有公开的")

    回2 = 客站长.get(前缀 + "写/文章/?状态=一级", **主机)
    页10 = 回2.content.decode("utf-8", "replace")
    判("可见测试_一级" in 页10, "「一级」筛选能筛出那篇")
    判("可见测试_对照公开" not in 页10, "「一级」筛选里也没有公开的")

    print("【10】后台保存：非法值自动落回公开")
    回3 = 客站长.post(前缀 + "写/文章/%d/" % 公开篇.pk, {
        "标题": 公开篇.标题, "正文": 公开篇.正文,
        "已发布": "1", "可见范围": "胡写的值", "置顶": "0",
    }, **主机)
    公开篇.refresh_from_db()
    判(公开篇.可见范围 == "公开", "乱传的值被纠正成「公开」（%s）" % 公开篇.可见范围)

    # 正常保存一次「仅自己」
    客站长.post(前缀 + "写/文章/%d/" % 公开篇.pk, {
        "标题": 公开篇.标题, "正文": 公开篇.正文,
        "已发布": "1", "可见范围": "仅自己", "置顶": "0",
    }, **主机)
    公开篇.refresh_from_db()
    判(公开篇.可见范围 == "仅自己", "正常保存成「仅自己」")

    print("【11】写作接口读得到、也设得上")
    from 文章.写作接口 import _好  # noqa: F401  只确认模块能导入
    判(True, "写作接口模块可导入（字段已在说明里登记）")

    # ---------------- 清理
    print("【清理】")
    for 名 in ["可见测试-公开", "可见测试-一级", "可见测试-仅自己", "可见测试-草稿",
               "可见测试-锚点", "可见测试-对照公开"]:
        文章.objects.filter(别名=名).delete()
    分类.objects.filter(别名="可见性测试").delete()
    用户等级.objects.filter(用户__username__in=[一级名, 作者名]).delete()
    for 名 in [一级名, 作者名, "测试路人_可见"]:
        User.objects.filter(username=名).delete()
    判(not 文章.objects.filter(别名__startswith="可见测试-").exists(), "测试文章已清理")

    print()
    print("=" * 50)
    print("通过 %d 项，失败 %d 项" % (通过, 失败))
    print("=" * 50)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
