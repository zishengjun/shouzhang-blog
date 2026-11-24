# -*- coding: utf-8 -*-
"""桌球协议及跨数据库连接的并发测试。"""
import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connections
from django.test import Client, SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import get_script_prefix, reverse, set_script_prefix
from django.utils import timezone

from .models import 桌球匹配闸, 桌球席位, 桌球房间, 桌球在线, 空间应用
from .桌球物理 import 初始球组, 模拟出杆
from .桌球联网 import 对局无操作期限, 断线宽限, 结束保留期限, 队列有效期


测试主机 = ["testserver", "localhost"]


def 动作(客户, 动作名, **资料):
    return 客户.post(reverse("桌球联网"), {"动作": 动作名, **资料}, content_type="application/json")


def 加入两人(先来, 后来):
    等待 = 动作(先来, "加入")
    后席 = 动作(后来, "加入")
    先席 = 先来.get(reverse("桌球联网"))
    return 等待.json(), 先席.json(), 后席.json()


def 建立客户(名字):
    账号 = get_user_model().objects.create_user(username=名字)
    客户 = Client()
    客户.force_login(账号)
    return 账号, 客户


@override_settings(ALLOWED_HOSTS=测试主机)
class 测试桌球协议(TestCase):
    def setUp(self):
        self.账号甲, self.甲 = 建立客户("甲")
        self.账号乙, self.乙 = 建立客户("乙")
        self.账号丙, self.丙 = 建立客户("丙")

    def test_需要登录和CSRF令牌(self):
        客户 = Client(enforce_csrf_checks=True)
        匿名 = 客户.get(reverse("桌球联网"))
        self.assertEqual(匿名.status_code, 401)
        self.assertIn("no-store", 匿名["Cache-Control"])
        登录地址 = urlsplit(匿名.json()["登录地址"])
        self.assertEqual(登录地址.path, reverse("登录"))
        self.assertEqual(parse_qs(登录地址.query)["下一步"], [reverse("桌球游戏") + "?模式=联网"])
        self.assertEqual(客户.post(reverse("桌球联网"), {"动作": "加入"}, content_type="application/json",
                                headers={"X-CSRFToken": 匿名.json()["令牌"]}).status_code, 401)
        客户.force_login(self.账号甲)
        self.assertEqual(动作(客户, "加入").status_code, 403)
        令牌 = 客户.get(reverse("桌球联网")).json()["令牌"]
        self.assertEqual(客户.get(reverse("桌球联网")).json()["在线玩家"], [])
        加入 = 客户.post(reverse("桌球联网"), {"动作": "加入"}, content_type="application/json",
                        headers={"X-CSRFToken": 令牌})
        self.assertEqual(加入.json(), {"状态": "等待"})
        玩家列表 = 客户.get(reverse("桌球联网")).json()["在线玩家"]
        self.assertEqual(玩家列表, [])

    def test_大厅仅显示其他在线玩家并允许定向邀请(self):
        自己 = self.甲.get(reverse("桌球联网")).json()
        self.assertEqual(自己["在线玩家"], [])
        self.assertEqual(桌球在线.objects.count(), 1)
        self.乙.get(reverse("桌球联网"))
        self.甲.get(reverse("桌球联网"))
        玩家列表 = self.甲.get(reverse("桌球联网")).json()["在线玩家"]
        self.assertEqual(玩家列表, [{"账号编号": self.账号乙.pk, "昵称": "乙", "自己": False, "状态": "在线"}])
        发送 = 动作(self.甲, "邀请", 对象="乙").json()
        self.assertTrue(发送["成功"])
        self.assertEqual(self.乙.get(reverse("桌球联网")).json()["收到邀请"][0]["昵称"], "甲")
        邀请编号 = self.乙.get(reverse("桌球联网")).json()["收到邀请"][0]["编号"]
        对局 = 动作(self.乙, "接受邀请", 邀请=邀请编号).json()
        self.assertEqual((对局["状态"], 对局["席位"], 对局["对手昵称"]), ("对局", 2, "甲"))
        发起方 = self.甲.get(reverse("桌球联网")).json()
        self.assertEqual((发起方["状态"], 发起方["席位"], 发起方["对手昵称"]), ("对局", 1, "乙"))

    def test_空间动态入口支持部署前缀(self):
        应用 = 空间应用.objects.get(键="桌球")
        原前缀 = get_script_prefix()
        try:
            set_script_prefix("/桌球测试/")
            self.assertEqual(应用.前台地址(), reverse("桌球游戏"))
            self.assertIn("%E6%A1%8C", 应用.前台地址())
            游戏 = self.甲.get("/空间/桌球/")
            文本 = 游戏.content.decode("utf-8")
            注入 = re.search(r'<script id="桌球联网地址" type="application/json">([^<]+)</script>', 文本)
            self.assertIsNotNone(注入)
            self.assertEqual(json.loads(注入[1]), reverse("桌球联网"))
            self.assertEqual(游戏["X-Frame-Options"], "SAMEORIGIN")
            self.assertIn(settings.CSRF_COOKIE_NAME, 游戏.cookies)
        finally:
            set_script_prefix(原前缀)

    def test_排队只匹配不同账号并不会重复配对(self):
        self.assertEqual(动作(self.甲, "加入").json()["状态"], "等待")
        self.assertEqual(动作(self.甲, "加入").json()["状态"], "等待")
        self.assertFalse(桌球房间.objects.exists())
        _, 先席, 后席 = 加入两人(self.甲, self.乙)
        self.assertEqual((先席["席位"], 后席["席位"], 后席["轮次"]), (1, 2, 1))
        self.assertEqual(先席["房间"], 后席["房间"])
        self.assertEqual(后席["球"], 初始球组())
        self.assertEqual(动作(self.乙, "加入").json(), 后席)
        self.assertEqual(动作(self.丙, "加入").json()["状态"], "等待")
        self.assertEqual(桌球房间.objects.count(), 1)

    def test_出杆验证房间轮次版本且服务端决定球位(self):
        _, 先席, 后席 = 加入两人(self.甲, self.乙)
        参数 = {"房间": 先席["房间"], "版本": 0, "角度": 0, "力度": 0.05}
        self.assertEqual(动作(self.丙, "出杆", **参数).status_code, 409)
        self.assertEqual(动作(self.乙, "出杆", **参数).status_code, 409)
        for 覆盖 in ({"角度": float("nan")}, {"力度": True}, {"力度": 1.01}, {"版本": False},
                   {"房间": "不合法"}, {"角度": math.inf}, {"角度": 10**100}):
            self.assertEqual(动作(self.甲, "出杆", **(参数 | 覆盖)).status_code, 400)
        self.assertEqual(动作(self.甲, "出杆", **(参数 | {"房间": str(uuid4())})).status_code, 409)
        结算 = 动作(self.甲, "出杆", **参数, 球=[], 分数=[999, 0]).json()
        self.assertEqual((结算["版本"], 结算["轮次"], 结算["分数"], 结算["自由球"]), (1, 2, [0, 0], True))
        self.assertEqual(结算["最近一杆"]["席位"], 1)
        self.assertGreater(结算["最近一杆"]["步数"], 0)
        self.assertEqual(结算["球"], 模拟出杆(先席["球"], 0, 0.05)[0])
        乙的错误杆 = 动作(self.乙, "出杆", 房间=先席["房间"], 版本=结算["版本"], 角度=0, 力度=0.05)
        self.assertEqual((乙的错误杆.status_code, 乙的错误杆.json().get("错误")), (409, "请先放置白球"))
        放球 = 动作(self.乙, "摆白球", 房间=先席["房间"], 版本=结算["版本"], 横=320, 纵=280).json()
        self.assertEqual((放球["自由球"], 放球["球"][0]["横"], 放球["球"][0]["纵"]), (False, 320, 280))
        self.assertGreater(放球["球"][0]["横"], 先席["球"][0]["横"])
        self.assertEqual(动作(self.甲, "出杆", **参数).status_code, 409)
        后续 = self.乙.get(reverse("桌球联网")).json()
        self.assertEqual(后续["球"], 放球["球"])
        self.assertEqual(后续["席位"], 后席["席位"])

    def test_成功进球可以续杆且打完正确结算(self):
        _, 先席, _ = 加入两人(self.甲, self.乙)
        球 = 初始球组()
        球[0].update(横=500, 纵=200)
        球[1].update(横=500, 纵=80)
        球[8]["入袋"] = True
        桌球房间.objects.update(球=球, 分数=[0, 1])
        首杆 = 动作(self.甲, "出杆", 房间=先席["房间"], 版本=0, 角度=-math.pi / 2, 力度=0.2).json()
        self.assertEqual((首杆["轮次"], 首杆["分数"]), (1, [1, 1]))
        self.assertTrue(首杆["球"][1]["入袋"])
        球 = 首杆["球"]
        for 彩球 in 球[2:-1]:
            彩球["入袋"] = True
        球[0].update(横=500, 纵=100, 入袋=False)
        黑八 = next(目标 for 目标 in 球 if 目标["编号"] == 8)
        黑八.update(横=500, 纵=80, 入袋=False)
        桌球房间.objects.update(球=球)
        末杆 = 动作(self.甲, "出杆", 房间=先席["房间"], 版本=1, 角度=-math.pi / 2, 力度=0.05).json()
        self.assertEqual((末杆["状态"], 末杆["轮次"], 末杆["胜方"], 末杆["结束原因"]), ("结束", None, 1, "打完"))

    def test_分组球未清完前打进黑八判负(self):
        _, 先席, _ = 加入两人(self.甲, self.乙)
        球 = 初始球组()
        for 目标 in 球:
            if 目标["编号"] not in (0, 1, 8):
                目标["入袋"] = True
        next(目标 for 目标 in 球 if 目标["编号"] == 1).update(横=500, 纵=185, 入袋=False)
        next(目标 for 目标 in 球 if 目标["编号"] == 8).update(横=500, 纵=135, 入袋=False)
        球[0].update(横=500, 纵=240, 入袋=False)
        房间 = 桌球房间.objects.get(pk=先席["房间"])
        房间.球 = 球
        房间.球组别 = ["全色", "花色"]
        房间字段 = ["球", "球组别"]
        房间.save(update_fields=房间字段)
        结局 = 动作(self.甲, "出杆", 房间=先席["房间"], 版本=0, 角度=-math.pi / 2, 力度=0.2).json()
        self.assertEqual((结局["胜方"], 结局["结束原因"]), (2, "提前打进黑八"))

    def test_退出保护及重新排队(self):
        _, 先席, _ = 加入两人(self.甲, self.乙)
        self.assertEqual(动作(self.甲, "退出", 房间=str(uuid4())).status_code, 409)
        self.assertEqual(动作(self.甲, "退出", 房间=先席["房间"]).json()["状态"], "空闲")
        后席 = self.乙.get(reverse("桌球联网")).json()
        self.assertEqual((后席["状态"], 后席["结束原因"], 后席["胜方"], 后席["版本"]), ("结束", "退出", 2, 1))
        self.assertEqual(动作(self.乙, "加入").json()["状态"], "等待")
        self.assertEqual(动作(self.乙, "退出").json()["状态"], "空闲")

    def test_排队断线和结束房间会过期(self):
        动作(self.甲, "加入")
        现在 = timezone.now()
        桌球席位.objects.filter(pk=self.账号甲.pk).update(在线时间=现在 - 队列有效期)
        self.assertEqual(动作(self.乙, "加入").json()["状态"], "等待")
        self.assertEqual(self.甲.get(reverse("桌球联网")).json()["状态"], "空闲")
        动作(self.甲, "加入")
        桌球席位.objects.filter(pk=self.账号甲.pk).update(在线时间=现在 - 断线宽限)
        后席 = self.乙.get(reverse("桌球联网")).json()
        self.assertEqual((后席["状态"], 后席["结束原因"], 后席["胜方"]), ("结束", "断线", 1))
        桌球房间.objects.update(最后操作=现在 - 结束保留期限)
        桌球匹配闸.objects.update(上次清理=None)
        self.assertEqual(self.乙.get(reverse("桌球联网")).json()["状态"], "空闲")
        self.assertFalse(桌球房间.objects.exists())

    def test_双方在线也会结束无限挂起的房间(self):
        加入两人(self.甲, self.乙)
        桌球房间.objects.update(最后操作=timezone.now() - 对局无操作期限)
        结局 = self.甲.get(reverse("桌球联网")).json()
        self.assertEqual((结局["状态"], 结局["结束原因"], 结局["胜方"]), ("结束", "对局超时", None))


class 测试桌球物理(SimpleTestCase):
    def test_白球犯规并跳过有球的复位点(self):
        球 = 初始球组()
        球[0].update(横=500, 纵=80)
        球[1].update(横=260, 纵=280)
        末态, 进球数, 犯规, 步数, 结束, 入袋编号们 = 模拟出杆(球, -math.pi / 2, 0.05)
        self.assertTrue(末态[0]["入袋"])
        self.assertEqual((末态[0]["横"], 末态[0]["纵"]), (500.0, 78.883681))
        self.assertEqual((进球数, 犯规, 结束), (0, True, False))
        self.assertEqual(入袋编号们, [])
        self.assertGreater(步数, 0)
        self.assertEqual(球[0]["纵"], 80)

# 并发用例只测桌球事务，避免 SQLite 共享内存库的会话续期写入争夺数据库写锁。
@override_settings(ALLOWED_HOSTS=测试主机, SESSION_SAVE_EVERY_REQUEST=False)
class 测试桌球并发(TransactionTestCase):
    def setUp(self):
        桌球匹配闸.objects.get_or_create(pk=1)

    def 并发动作(self, 两次请求):
        同时 = Barrier(2, timeout=10)

        def 发送(客户, 动作名, 参数):
            try:
                同时.wait()
                return 动作(客户, 动作名, **参数)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as 线程池:
            结果 = [线程池.submit(发送, *参数) for 参数 in 两次请求]
            return [任务.result(timeout=15) for 任务 in 结果]

    def test_多连接竞争等待者只创建一个房间(self):
        _, 甲 = 建立客户("甲")
        _, 乙 = 建立客户("乙")
        _, 丙 = 建立客户("丙")
        动作(甲, "加入")
        结果 = self.并发动作([(乙, "加入", {}), (丙, "加入", {})])
        self.assertCountEqual([回应.json()["状态"] for 回应 in 结果], ["对局", "等待"])
        self.assertEqual(桌球房间.objects.count(), 1)
        self.assertEqual(桌球席位.objects.filter(房间__isnull=True).count(), 1)

    def test_多连接重复击球最多提交一次(self):
        账号甲, 甲 = 建立客户("甲")
        _, 乙 = 建立客户("乙")
        _, 先席, _ = 加入两人(甲, 乙)
        同账号 = Client()
        同账号.force_login(账号甲)
        参数 = {"房间": 先席["房间"], "版本": 0, "角度": 0, "力度": 0.05}
        结果 = self.并发动作([(甲, "出杆", 参数), (同账号, "出杆", 参数)])
        self.assertCountEqual([回应.status_code for 回应 in 结果], [200, 409])
        self.assertEqual(桌球房间.objects.get().版本, 1)
