# -*- coding: utf-8 -*-
"""账号桌球的匹配接口和带部署前缀的游戏入口。"""
import json
import math
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from sqlite3 import SQLITE_LOCKED
from time import monotonic, sleep
from urllib.parse import urlencode
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import RequestDataTooBig
from django.db import connection, transaction
from django.db.utils import OperationalError
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import get_token
from django.urls import reverse
from django.utils import timezone
from django.utils.html import json_script
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_http_methods

from .models import 桌球匹配闸, 桌球席位, 桌球房间, 桌球在线, 桌球邀请
from .桌球物理 import 初始球组, 模拟出杆


队列有效期 = timedelta(seconds=45)
大厅在线期限 = timedelta(seconds=20)
断线宽限 = timedelta(seconds=75)
对局无操作期限 = timedelta(minutes=5)
结束保留期限 = timedelta(minutes=15)
邀请有效期 = timedelta(seconds=90)
观战状态有效期 = timedelta(seconds=2.5)
在线写入间隔 = timedelta(seconds=5)
清理间隔 = timedelta(seconds=30)
最大请求字节 = 8192


@never_cache
@require_GET
@xframe_options_sameorigin
@ensure_csrf_cookie
def 桌球游戏(请求):
    页面 = (Path(settings.STATICFILES_DIRS[0]) / "空间" / "桌球.html").read_text(encoding="utf-8")
    地址 = json_script(reverse("桌球联网"), "桌球联网地址")
    # 不经过 Django 模板引擎，避免解析静态游戏脚本中的花括号。
    return HttpResponse(页面.replace("</head>", f"{地址}\n</head>", 1))


@contextmanager
def 申请数据库写锁():
    if connection.vendor != "sqlite":
        with transaction.atomic():
            yield
        return

    from django.db.models import F

    # SQLite 共享缓存的 SQLITE_LOCKED 不走驱动等待；有限时重试申请锁，不重跑业务。
    截止 = monotonic() + 2
    while True:
        已取得写锁 = False
        try:
            with transaction.atomic():
                桌球匹配闸.objects.filter(pk=1).update(上次清理=F("上次清理"))
                已取得写锁 = True
                yield
            return
        except OperationalError as 异常:
            错误号 = getattr(异常.__cause__, "sqlite_errorcode", 0)
            if 已取得写锁 or (错误号 & 255) != SQLITE_LOCKED or monotonic() >= 截止:
                raise
        sleep(0.01)


@contextmanager
def 持有匹配锁():
    """短事务：跨进程协调匹配、房间写入与清理，物理运算不持锁。"""
    with 申请数据库写锁():
        匹配闸 = 桌球匹配闸.objects.select_for_update().get(pk=1)
        现在 = timezone.now()
        if 匹配闸.上次清理 is None or 匹配闸.上次清理 <= 现在 - 清理间隔:
            清理过期数据(现在)
            匹配闸.上次清理 = 现在
            匹配闸.save(update_fields=["上次清理"])
        yield 现在


def 结束房间(房间, 现在, 原因, 胜方=None):
    房间.版本 += 1
    房间.观战状态 = {}
    房间.观战更新时间 = 现在
    房间.轮次 = None
    房间.胜方 = 胜方
    房间.结束原因 = 原因
    房间.最后操作 = 现在
    房间.save(update_fields=["版本", "观战状态", "观战更新时间", "轮次", "胜方", "结束原因", "最后操作"])


def 检查断线(房间, 现在):
    if 房间.轮次 is None:
        return
    在线席次 = list(房间.席位们.filter(在线时间__gt=现在 - 断线宽限).values_list("席次", flat=True))
    if len(在线席次) < 2:
        结束房间(房间, 现在, "断线", 在线席次[0] if 在线席次 else None)
    elif 房间.最后操作 <= 现在 - 对局无操作期限:
        结束房间(房间, 现在, "对局超时")


def 清理过期数据(现在):
    桌球席位.objects.filter(房间__isnull=True, 在线时间__lte=现在 - 队列有效期).delete()
    桌球房间.objects.filter(轮次__isnull=True, 最后操作__lte=现在 - 结束保留期限).delete()
    过期房号们 = 桌球房间.objects.filter(轮次__isnull=False).exclude(
        pk__in=桌球席位.objects.filter(房间__isnull=False, 在线时间__gt=现在 - 断线宽限)
        .values("房间")
    )
    # 两个账号均已不在线，无需继续保留可击球的活跃房间。
    for 房间 in 过期房号们.iterator():
        结束房间(房间, 现在, "断线")
    for 房间 in 桌球房间.objects.filter(轮次__isnull=False,
                                      最后操作__lte=现在 - 对局无操作期限).iterator():
        检查断线(房间, 现在)


def 当前席位(账号编号, 现在):
    席位 = 桌球席位.objects.select_related("房间").filter(pk=账号编号).first()
    if 席位 is None:
        return None
    if 席位.房间 is None:
        if 席位.在线时间 <= 现在 - 队列有效期:
            席位.delete()
            return None
    else:
        检查断线(席位.房间, 现在)
    return 席位


def 刷新在线(席位, 现在):
    if 席位 is not None and 席位.在线时间 <= 现在 - 在线写入间隔:
        席位.在线时间 = 现在
        席位.save(update_fields=["在线时间"])


def 刷新大厅在线(账号, 现在):
    在线记录 = 桌球在线.objects.filter(pk=账号.pk).first()
    if 在线记录 is None:
        桌球在线.objects.create(账号=账号, 在线时间=现在)
    elif 在线记录.在线时间 <= 现在 - 在线写入间隔:
        在线记录.在线时间 = 现在
        在线记录.save(update_fields=["在线时间"])


def 席位状态(席位):
    if 席位 is None:
        return {"状态": "空闲"}
    房间 = 席位.房间
    if 房间 is None:
        return {"状态": "等待"}
    对手 = 房间.席位们.exclude(账号_id=席位.账号_id).select_related("账号").first()
    对手在线时间 = 对手.在线时间 if 对手 else None
    现在 = timezone.now()
    对手状态 = "在线" if 对手在线时间 and 对手在线时间 > 现在 - 断线宽限 else "断线中" if 对手 else "等待中"
    return {"状态": "对局" if 房间.轮次 is not None else "结束", "房间": str(房间.pk),
            "版本": 房间.版本, "席位": 席位.席次, "轮次": 房间.轮次, "球": 房间.球,
            "分数": 房间.分数, "球组别": 房间.球组别, "自由球": 房间.自由球,
            "胜方": 房间.胜方, "结束原因": 房间.结束原因,
            "最近一杆": 房间.最近一杆,
            "对手观战": 房间.观战状态 if 房间.观战状态.get("席位") and 房间.观战更新时间 and 房间.观战更新时间 > 现在 - 观战状态有效期 and 房间.观战状态.get("席位") != 席位.席次 else None,
             "自己昵称": 席位.账号.username,
            "对手昵称": 对手.账号.username if 对手 else "等待对手",
            "对手状态": 对手状态,
            "对手最后在线": 对手在线时间.isoformat() if 对手在线时间 else None}


def 邀请列表(账号, 现在):
    桌球邀请.objects.filter(状态="待处理", 创建时间__lte=现在 - 邀请有效期).update(状态="已过期", 更新时间=现在)
    收到 = 桌球邀请.objects.filter(接收人=账号, 状态="待处理").select_related("发起人").order_by("-创建时间")[:20]
    发出 = 桌球邀请.objects.filter(发起人=账号, 状态="待处理").select_related("接收人").order_by("-创建时间")[:20]
    return {
        "收到邀请": [{"编号": 邀请.pk, "昵称": 邀请.发起人.username, "剩余秒": max(0, int((邀请.创建时间 + 邀请有效期 - 现在).total_seconds()))} for 邀请 in 收到],
        "发出邀请": [{"编号": 邀请.pk, "昵称": 邀请.接收人.username, "剩余秒": max(0, int((邀请.创建时间 + 邀请有效期 - 现在).total_seconds()))} for 邀请 in 发出],
    }


def 在线玩家列表(账号, 现在):
    桌球在线.objects.filter(在线时间__lte=现在 - 大厅在线期限).delete()
    在线记录 = 桌球在线.objects.filter(pk=账号.pk).first()
    if 在线记录 is None:
        桌球在线.objects.create(账号=账号, 在线时间=现在)
    elif 在线记录.在线时间 <= 现在 - 在线写入间隔:
        在线记录.在线时间 = 现在
        在线记录.save(update_fields=["在线时间"])
    在线账号 = 桌球在线.objects.filter(在线时间__gt=现在 - 大厅在线期限).select_related("账号")
    席位们 = {席位.账号_id: 席位 for 席位 in 桌球席位.objects.filter(
        账号_id__in=在线账号.values("账号_id")
    ).select_related("房间")}
    return [{"账号编号": 在线.账号_id, "昵称": 在线.账号.username,
             "自己": 在线.账号_id == 账号.pk,
             "状态": "匹配中" if 在线.账号_id in 席位们 and 席位们[在线.账号_id].房间 is None else
             "对局中" if 在线.账号_id in 席位们 and 席位们[在线.账号_id].房间.轮次 is not None else
             "已结束" if 在线.账号_id in 席位们 and 席位们[在线.账号_id].房间.轮次 is None else "在线"}
            for 在线 in 在线账号.exclude(pk=账号.pk).order_by("-在线时间")[:50]]


def 加入匹配(账号编号, 席位, 现在):
    if 席位 is not None:
        if 席位.房间 is None or 席位.房间.轮次 is not None:
            刷新在线(席位, 现在)
            return 席位
        席位.delete()
    对手 = 桌球席位.objects.filter(房间__isnull=True, 在线时间__gt=现在 - 队列有效期
                                 ).exclude(账号_id=账号编号).order_by("加入时间", "账号_id").first()
    if 对手 is None:
        return 桌球席位.objects.create(账号_id=账号编号, 加入时间=现在, 在线时间=现在)
    房间 = 桌球房间.objects.create(房号=uuid4(), 球=初始球组(), 分数=[0, 0],
                                  球组别=[None, None], 自由球=False, 最后操作=现在)
    对手.房间 = 房间
    对手.席次 = 1
    对手.save(update_fields=["房间", "席次"])
    return 桌球席位.objects.create(账号_id=账号编号, 房间=房间, 席次=2, 加入时间=现在, 在线时间=现在)


def 建立邀请房间(发起人编号, 接收人编号, 现在):
    if 发起人编号 == 接收人编号:
        return None, "不能邀请自己"
    if 桌球席位.objects.filter(pk__in=[发起人编号, 接收人编号]).exists():
        return None, "你或对方已经在匹配或对局中"
    房间 = 桌球房间.objects.create(房号=uuid4(), 球=初始球组(), 分数=[0, 0],
                                   球组别=[None, None], 自由球=False, 最后操作=现在)
    桌球席位.objects.create(账号_id=发起人编号, 房间=房间, 席次=1, 加入时间=现在, 在线时间=现在)
    席位 = 桌球席位.objects.create(账号_id=接收人编号, 房间=房间, 席次=2, 加入时间=现在, 在线时间=现在)
    return 席位, ""


def 退出房间(席位, 现在):
    if 席位 is None:
        return
    if 席位.房间 is not None and 席位.房间.轮次 is not None:
        结束房间(席位.房间, 现在, "退出", 3 - 席位.席次)
    席位.delete()


def 校验观战状态(数据):
    角度 = 数据.get("角度")
    if type(角度) not in (int, float) or not -math.tau <= 角度 <= math.tau:
        raise ValueError("观战角度无效")
    距离 = 数据.get("蓄力距离")
    if type(距离) not in (int, float) or not 0 <= 距离 <= 420:
        raise ValueError("观战蓄力无效")
    for 字段 in ("角度已固定", "球杆拖动"):
        if type(数据.get(字段)) is not bool:
            raise ValueError("观战状态无效")
    起点 = 数据.get("瞄准起点")
    if 起点 is not None:
        if not isinstance(起点, dict) or type(起点.get("横")) not in (int, float) or type(起点.get("纵")) not in (int, float):
            raise ValueError("瞄准起点无效")
        if not 0 <= 起点["横"] <= 1000 or not 0 <= 起点["纵"] <= 560:
            raise ValueError("瞄准起点超出范围")
    return {
        "角度": float(角度), "角度已固定": 数据["角度已固定"], "蓄力距离": float(距离),
        "球杆拖动": 数据["球杆拖动"], "瞄准起点": 起点,
        "瞄准线": 数据.get("瞄准线", []), "序号": 数据.get("序号", 0),
        "席位": None,
    }


def 读取动作(请求):
    if 请求.content_type != "application/json":
        raise ValueError("请发送 JSON 请求")
    长度 = 请求.META.get("CONTENT_LENGTH")
    if 长度 and (not 长度.isascii() or not 长度.isdecimal() or len(长度) > 10 or int(长度) > 最大请求字节):
        raise ValueError("请求内容过长")
    try:
        文本 = 请求.read(最大请求字节 + 1)
        if len(文本) > 最大请求字节:
            raise ValueError
        数据 = json.loads(文本)
    except (ValueError, RecursionError, RequestDataTooBig) as 异常:
        raise ValueError("无效的 JSON 请求") from 异常
    if not isinstance(数据, dict) or 数据.get("动作") not in ("加入", "出杆", "摆白球", "退出", "邀请", "接受邀请", "拒绝邀请", "瞄准同步", "瞄准结束"):
        raise ValueError("无效的桌球动作")
    if 数据["动作"] in ("瞄准同步", "瞄准结束"):
        if not isinstance(数据.get("房间"), str):
            raise ValueError("房间编号无效")
        try:
            数据["房间"] = UUID(数据["房间"])
        except ValueError as 异常:
            raise ValueError("房间编号无效") from 异常
        if type(数据.get("版本")) is not int or not 0 <= 数据["版本"] < 2**31:
            raise ValueError("版本无效")
        if 数据["动作"] == "瞄准同步": 校验观战状态(数据)
    if 数据["动作"] == "邀请":
        if not isinstance(数据.get("对象"), str) or not 数据["对象"].strip() or len(数据["对象"]) > 150:
            raise ValueError("邀请对象无效")
    if 数据["动作"] in ("接受邀请", "拒绝邀请"):
        if type(数据.get("邀请")) is not int or 数据["邀请"] <= 0:
            raise ValueError("邀请编号无效")
    if 数据["动作"] in ("出杆", "摆白球") or (数据["动作"] == "退出" and "房间" in 数据):
        try:
            if not isinstance(数据.get("房间"), str):
                raise ValueError
            数据["房间"] = UUID(数据["房间"])
        except ValueError as 异常:
            raise ValueError("房间编号无效") from 异常
    if 数据["动作"] == "摆白球":
        横, 纵 = 数据.get("横"), 数据.get("纵")
        版本 = 数据.get("版本")
        if type(版本) is not int or not 0 <= 版本 < 2**31:
            raise ValueError("版本无效")
        if type(横) not in (int, float) or type(纵) not in (int, float):
            raise ValueError("白球位置无效")
        if not 62 <= 横 <= 938 or not 62 <= 纵 <= 498:
            raise ValueError("白球必须放在球台范围内")
    if 数据["动作"] == "出杆":
        版本, 角度, 力度 = (数据.get(字段) for 字段 in ("版本", "角度", "力度"))
        if type(版本) is not int or not 0 <= 版本 < 2**31:
            raise ValueError("版本无效")
        if type(角度) not in (int, float) or not -math.tau <= 角度 <= math.tau:
            raise ValueError("角度无效")
        if type(力度) not in (int, float) or not 0.05 <= 力度 <= 1:
            raise ValueError("力度应在 0.05 至 1 之间")
    return 数据


def 出杆错误(席位, 数据):
    if 席位 is None or 席位.房间_id != 数据["房间"]:
        return "房间已失效"
    房间 = 席位.房间
    if 房间.轮次 is None:
        return "对局已结束"
    if 房间.版本 != 数据["版本"]:
        return "桌球状态已更新"
    if 房间.轮次 != 席位.席次:
        return "还没轮到你出杆"
    if 房间.自由球:
        return "请先放置白球"
    return ""


def 出杆冲突(席位, 错误):
    return JsonResponse({**席位状态(席位), "错误": 错误}, status=409)


def 出杆(账号编号, 数据):
    with 持有匹配锁() as 现在:
        席位 = 当前席位(账号编号, 现在)
        错误 = 出杆错误(席位, 数据)
        if 错误:
            return 出杆冲突(席位, 错误)
        起始球 = 席位.房间.球
        刷新在线(席位, 现在)

    球, 彩球入袋数, 白球犯规, 步数, 黑八入袋, 入袋编号们, 首碰编号 = 模拟出杆(
        起始球, 数据["角度"], 数据["力度"], 返回首碰=True)

    with 持有匹配锁() as 现在:
        席位 = 当前席位(账号编号, 现在)
        错误 = 出杆错误(席位, 数据)
        if 错误:
            return 出杆冲突(席位, 错误)
        房间 = 席位.房间
        房间.观战状态 = {}
        房间.观战更新时间 = 现在
        球组别 = list(房间.球组别 or [None, None])
        球组别 = (球组别 + [None, None])[:2]
        当前组别 = 球组别[席位.席次 - 1]
        合法首碰编号们 = {目标["编号"] for 目标 in 起始球 if not 目标["入袋"] and
                         ((当前组别 is None and 目标["编号"] not in (0, 8)) or
                          (当前组别 and ("全色" if 目标["编号"] < 8 else "花色") == 当前组别))}
        if 当前组别 and not any(目标["编号"] not in (0, 8) and not 目标["入袋"] and
                               ("全色" if 目标["编号"] < 8 else "花色") == 当前组别 for 目标 in 起始球):
            合法首碰编号们 = {8}
        先碰错误 = 首碰编号 is None or 首碰编号 not in 合法首碰编号们
        犯规 = 白球犯规 or 先碰错误
        个人剩余球 = [目标 for 目标 in 球 if 目标["编号"] not in (0, 8) and not 目标["入袋"] and
                      (当前组别 is None or
                       ("全色" if 目标["编号"] < 8 else "花色") == 当前组别)]
        黑八提前入袋 = 黑八入袋 and bool(个人剩余球)
        本杆进目标球 = any(编号 != 8 and
                       (当前组别 is None or
                        ("全色" if 编号 < 8 else "花色") == 当前组别)
                       for 编号 in 入袋编号们)
        if not any(球组别) and not 犯规:
            首颗目标 = next((编号 for 编号 in 入袋编号们 if 编号 != 8), None)
            if 首颗目标 is not None:
                球组别[席位.席次 - 1] = "全色" if 首颗目标 < 8 else "花色"
                球组别[1 - (席位.席次 - 1)] = "花色" if 首颗目标 < 8 else "全色"
                本杆进目标球 = True
        得分组别 = 球组别[席位.席次 - 1]
        房间.版本 += 1
        房间.球 = 球
        房间.球组别 = 球组别
        房间.自由球 = 犯规 and not 黑八入袋
        房间.分数[席位.席次 - 1] += sum(not 犯规 and 编号 != 8 and
            得分组别 is not None and ("全色" if 编号 < 8 else "花色") == 得分组别
            for 编号 in 入袋编号们)
        房间.最近一杆 = {"版本": 房间.版本, "席位": 席位.席次, "角度": 数据["角度"],
                     "力度": 数据["力度"], "起始球": 起始球, "步数": 步数,
                     "彩球入袋数": 彩球入袋数, "入袋编号们": 入袋编号们,
                     "犯规": 犯规, "黑八入袋": 黑八入袋}
        房间.最后操作 = 现在
        if 黑八入袋:
            房间.轮次 = None
            房间.胜方 = 3 - 席位.席次 if 犯规 or 黑八提前入袋 else 席位.席次
            房间.结束原因 = "黑八犯规" if 犯规 else "提前打进黑八" if 黑八提前入袋 else "打完"
        elif 犯规:
            房间.轮次 = 3 - 席位.席次
        elif not 本杆进目标球:
            房间.轮次 = 3 - 席位.席次
        房间.save()
        return JsonResponse(席位状态(席位))


def 摆放白球(账号编号, 数据):
    with 持有匹配锁() as 现在:
        席位 = 当前席位(账号编号, 现在)
        if 席位 is None or 席位.房间_id != 数据["房间"]:
            return JsonResponse({"错误": "房间已失效"}, status=409)
        房间 = 席位.房间
        if not 房间.自由球:
            return JsonResponse({**席位状态(席位), "错误": "当前没有自由球"}, status=409)
        if 房间.轮次 != 席位.席次:
            return JsonResponse({**席位状态(席位), "错误": "还没轮到你放置白球"}, status=409)
        if 房间.版本 != 数据["版本"]:
            return JsonResponse({**席位状态(席位), "错误": "桌球状态已更新"}, status=409)
        袋口 = [(48, 48), (500, 48), (952, 48), (48, 512), (500, 512), (952, 512)]
        if any(math.hypot(横 - 数据["横"], 纵 - 数据["纵"]) < 48 for 横, 纵 in 袋口):
            return JsonResponse({**席位状态(席位), "错误": "白球不能放在袋口附近"}, status=409)
        if any(not 球["入袋"] and 球["编号"] != 0 and
               math.hypot(球["横"] - 数据["横"], 球["纵"] - 数据["纵"]) < 29
               for 球 in 房间.球):
            return JsonResponse({**席位状态(席位), "错误": "白球不能与其他球重叠"}, status=409)
        房间.球[0].update(横=float(数据["横"]), 纵=float(数据["纵"]), 入袋=False)
        房间.自由球 = False
        房间.版本 += 1
        房间.最后操作 = 现在
        房间.save(update_fields=["球", "自由球", "版本", "最后操作"])
        return JsonResponse(席位状态(席位))


@never_cache
@require_http_methods(["GET", "POST"])
@csrf_protect
def 桌球联网(请求):
    if not 请求.user.is_authenticated:
        登录地址 = reverse("登录") + "?" + urlencode(
            {"下一步": reverse("桌球游戏") + "?模式=联网"})
        return JsonResponse({"错误": "请先登录", "登录地址": 登录地址, "令牌": get_token(请求)}, status=401)
    账号编号 = 请求.user.pk
    if 请求.method == "GET":
        with 持有匹配锁() as 现在:
            席位 = 当前席位(账号编号, 现在)
            刷新在线(席位, 现在)
            状态 = 席位状态(席位)
            玩家们 = 在线玩家列表(请求.user, 现在)
            邀请们 = 邀请列表(请求.user, 现在)
        return JsonResponse({**状态, "在线玩家": 玩家们, **邀请们, "令牌": get_token(请求)})

    try:
        with 持有匹配锁() as 现在:
            刷新大厅在线(请求.user, 现在)
        数据 = 读取动作(请求)
    except ValueError as 异常:
        return JsonResponse({"错误": str(异常)}, status=400)
    if 数据["动作"] == "出杆":
        return 出杆(账号编号, 数据)
    if 数据["动作"] == "摆白球":
        return 摆放白球(账号编号, 数据)
    if 数据["动作"] in ("瞄准同步", "瞄准结束"):
        with 持有匹配锁() as 现在:
            席位 = 当前席位(账号编号, 现在)
            if 席位 is None or 席位.房间_id != 数据["房间"]:
                return JsonResponse({"错误": "房间已失效"}, status=409)
            房间 = 席位.房间
            if 房间.轮次 != 席位.席次 or 房间.版本 != 数据["版本"]:
                return JsonResponse({**席位状态(席位), "错误": "桌球状态已更新"}, status=409)
            if 数据["动作"] == "瞄准结束":
                房间.观战状态 = {}
            else:
                状态 = 校验观战状态(数据)
                状态["席位"] = 席位.席次
                房间.观战状态 = 状态
            房间.观战更新时间 = 现在
            房间.save(update_fields=["观战状态", "观战更新时间"])
            return JsonResponse(席位状态(席位))
    if 数据["动作"] == "邀请":
        对手 = get_user_model().objects.filter(username=数据["对象"].strip()).first()
        if 对手 is None:
            return JsonResponse({"错误": "找不到这个账号"}, status=404)
        if 对手.pk == 账号编号:
            return JsonResponse({"错误": "不能邀请自己"}, status=400)
        with 持有匹配锁() as 现在:
            当前席位记录 = 当前席位(账号编号, 现在)
            if 当前席位记录 is not None:
                return JsonResponse({**席位状态(当前席位记录), "错误": "你已经在匹配或对局中"}, status=409)
            对手席位 = 当前席位(对手.pk, 现在)
            if 对手席位 is not None and 对手席位.房间 is not None and 对手席位.房间.轮次 is None:
                对手席位.delete()
                对手席位 = None
            if 对手席位 is not None:
                return JsonResponse({"错误": "对方已经在匹配或对局中"}, status=409)
            桌球邀请.objects.filter(发起人=请求.user, 接收人=对手, 状态="待处理").update(状态="已撤回", 更新时间=现在)
            邀请 = 桌球邀请.objects.create(发起人=请求.user, 接收人=对手)
            return JsonResponse({"成功": True, "邀请编号": 邀请.pk, "对方昵称": 对手.username})
    if 数据["动作"] in ("接受邀请", "拒绝邀请"):
        with 持有匹配锁() as 现在:
            邀请 = 桌球邀请.objects.select_for_update().select_related("发起人", "接收人").filter(pk=数据["邀请"]).first()
            if 邀请 is None or 邀请.接收人_id != 账号编号 or 邀请.状态 != "待处理":
                return JsonResponse({"错误": "邀请不存在或已处理"}, status=409)
            if 邀请.创建时间 <= 现在 - 邀请有效期:
                邀请.状态 = "已过期"
                邀请.更新时间 = 现在
                邀请.save(update_fields=["状态", "更新时间"])
                return JsonResponse({"错误": "邀请已过期"}, status=409)
            if 数据["动作"] == "拒绝邀请":
                邀请.状态 = "已拒绝"
                邀请.更新时间 = 现在
                邀请.save(update_fields=["状态", "更新时间"])
                return JsonResponse({"成功": True, "状态": "已拒绝"})
            席位 = 当前席位(账号编号, 现在)
            发起席位 = 当前席位(邀请.发起人_id, 现在)
            if 席位 is not None or 发起席位 is not None:
                return JsonResponse({"错误": "你或邀请人已经在匹配或对局中"}, status=409)
            _, 错误 = 建立邀请房间(邀请.发起人_id, 邀请.接收人_id, 现在)
            if 错误:
                return JsonResponse({"错误": 错误}, status=409)
            邀请.状态 = "已接受"
            邀请.更新时间 = 现在
            邀请.save(update_fields=["状态", "更新时间"])
            return JsonResponse(席位状态(桌球席位.objects.select_related("房间").get(pk=账号编号)))
    with 持有匹配锁() as 现在:
        席位 = 当前席位(账号编号, 现在)
        if 数据["动作"] == "加入":
            席位 = 加入匹配(账号编号, 席位, 现在)
        else:
            if 席位 is not None and "房间" in 数据 and 席位.房间_id != 数据["房间"]:
                return 出杆冲突(席位, "房间已失效")
            退出房间(席位, 现在)
            席位 = None
        return JsonResponse(席位状态(席位))
