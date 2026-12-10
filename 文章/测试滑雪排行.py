# -*- coding: utf-8 -*-
"""滑雪排行榜的排名规则单测：多人多局时名次怎么算。

用 Django 测试客户端 + 测试库，不碰真数据。
跑法：python manage.py test 测试滑雪排行 -v 2
"""
from urllib.parse import unquote

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from .models import 滑雪成绩


class 滑雪排行测试(TestCase):
    def setUp(self):
        # 每人一张票的逻辑依赖缓存，测与测之间要清干净
        cache.clear()
        self.urls = reverse("滑雪排行")

    def 造(self, 名, 分, 距离=None, 空翻=0):
        用户, _ = User.objects.get_or_create(username=名)
        滑雪成绩.objects.create(
            用户=用户, 分数=分, 距离=距离 if 距离 is not None else 分 // 2,
            贴纸=1, 最佳空翻=空翻, 页码=1)
        return 用户

    # ------------------------------------------------------------ 名次
    def test_没交过成绩名次是零(self):
        self.造("甲", 100)
        from .滑雪排行 import 我的名次

        乙 = User.objects.create_user("乙", password="x")
        名次, 分, 有过 = 我的名次(乙)
        self.assertEqual((名次, 分, 有过), (0, 0, False))

    def test_按最高分排名(self):
        from .滑雪排行 import 我的名次

        self.造("甲", 300)
        self.造("乙", 500)
        丙 = self.造("丙", 100)

        名次, 分, 有过 = 我的名次(丙)
        self.assertEqual(名次, 3)
        self.assertEqual(分, 100)
        self.assertTrue(有过)

    def test_一个人玩多局只占一个名次(self):
        """甲交了 3 局、乙交了 1 局 —— 榜首两人，丙第三，不是第四。"""
        from .滑雪排行 import 我的名次

        self.造("甲", 100)
        self.造("甲", 900)
        self.造("甲", 400)
        self.造("乙", 500)
        丙 = self.造("丙", 50)

        名次, 分, _ = 我的名次(丙)
        self.assertEqual(名次, 3, "甲/乙各占一个名次，丙该是第 3")
        self.assertEqual(分, 50)

    def test_同分并列时按先后(self):
        """两人同分：按人算名次时并列都算第 1（严格大于的人数一样）。"""
        from .滑雪排行 import 我的名次

        self.造("甲", 700)
        乙 = self.造("乙", 700)

        名次, 分, _ = 我的名次(乙)
        self.assertEqual(名次, 1, "同分不互压")
        self.assertEqual(分, 700)

    # ------------------------------------------------------------ 榜单内容
    def test_榜单每人一行且是自己的最高分(self):
        from .滑雪排行 import 榜单数据

        self.造("甲", 100)
        self.造("甲", 800)      # 同一人后来的高分，应该代表甲
        self.造("乙", 300)

        榜, 最近 = 榜单数据(None)
        姓名们 = [行["昵称"] for 行 in 榜]
        self.assertEqual(姓名们, ["甲", "乙"], "每人一行、按最高分降序")
        self.assertEqual(榜[0]["分数"], 800)
        self.assertEqual(len(最近), 3, "最近上榜按局算，三条都在")

    def test_自己那行有标记(self):
        from .滑雪排行 import 榜单数据

        甲 = self.造("甲", 100)
        self.造("乙", 300)

        榜, _ = 榜单数据(甲)
        自己行 = [行 for 行 in 榜 if 行["自己"]]
        self.assertEqual(len(自己行), 1)
        self.assertEqual(自己行[0]["昵称"], "甲")
        self.assertEqual(len([行 for 行 in 榜 if not 行["自己"]]), 1)

    # ------------------------------------------------------------ 接口
    def test_未登录取榜单是200且标未登录(self):
        应 = self.client.get(self.urls)
        self.assertEqual(应.status_code, 200)
        数据 = 应.json()
        self.assertTrue(数据["未登录"])
        # 去 是编码过的 URL，解一遍再断言（浏览器拿到就是解码后的样子）
        self.assertIn("登录", unquote(数据["去"]))
        self.assertIn("滑雪手账", unquote(数据["去"]))

    def test_交成绩要走票且票只能用一次(self):
        self.client.force_login(User.objects.create_user("测", password="x"))
        票 = self.client.get(self.urls).json()["票"]
        成绩 = {"分数": 400, "距离": 300, "贴纸": 2, "最佳空翻": 1, "页码": 3, "票": 票}

        应 = self.client.post(self.urls, data=成绩, content_type="application/json")
        self.assertEqual(应.status_code, 200)
        self.assertTrue(应.json()["ok"])

        重放 = self.client.post(self.urls, data=成绩, content_type="application/json")
        self.assertEqual(重放.status_code, 409, "同一张票不许交第二回")
        self.assertEqual(滑雪成绩.objects.count(), 1)

    def test_分数距离离谱被拒(self):
        self.client.force_login(User.objects.create_user("测", password="x"))
        票 = self.client.get(self.urls).json()["票"]
        应 = self.client.post(self.urls, data={"分数": 999999, "距离": 5, "贴纸": 1, "最佳空翻": 0, "页码": 1, "票": 票},
            content_type="application/json")
        self.assertEqual(应.status_code, 400)
        self.assertEqual(滑雪成绩.objects.count(), 0)

    def test_正常量级不会被误伤(self):
        """正常一局：分数是距离的几倍，应该收下。"""
        self.client.force_login(User.objects.create_user("测", password="x"))
        票 = self.client.get(self.urls).json()["票"]
        应 = self.client.post(self.urls, data={"分数": 5000, "距离": 600, "贴纸": 20, "最佳空翻": 8, "页码": 6, "票": 票},
            content_type="application/json")
        self.assertEqual(应.status_code, 200, 应.content[:200])