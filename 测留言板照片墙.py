# -*- coding: utf-8 -*-
"""验证留言板 + 照片墙：完整走一遍「投递 → 审核 → 上墙」。

测什么：
    留言板
      1. 匿名能看墙但不能写
      2. 登录用户能投，投完是「待审」，自己在墙上能看到带角标的
      3. 别人看不到待审的
      4. 站长审核通过 → 所有人可见
      5. 退回 → 从墙上消失，但记录还在
      6. 字数超限被拒
      7. 一分钟内投太多被限流
    照片墙
      8. 前台能打开，匿名也能看
      9. 非站长进后台被挡
     10. 站长上传照片 → 出现在前台
     11. 删除照片连文件一起没了
    空间入口
     12. 空间页里这两个应用不再是白纸（有地址）
"""
import io
import json
import os
import shutil
import sys
from urllib.parse import quote

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "站点.settings")

import django  # noqa: E402

django.setup()

import 配置 as 本机配置  # noqa: E402
from django.contrib.auth.models import User  # noqa: E402
from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402

from 文章.models import 用户等级, 照片, 纸条, 空间应用  # noqa: E402

基址 = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8099"

通过 = 0
失败 = 0


def 判(条件, 说明):
    global 通过, 失败
    if 条件:
        通过 += 1
        print("  ✓ " + 说明)
    else:
        失败 += 1
        print("  ✗ " + 说明)


def 登录(用户名=None, 密码=None):
    """前台登录（普通用户走这个）。

    注意用**前台**登录 /登录/，不是后台 /写/登录/ ——
    后台那个视图要求 is_staff（普通留言用户没有后台权限），
    拿它登录普通账号会静默失败（返回 200 重新渲染登录页），
    看起来像「投递被拒」，其实是根本没登上。
    """
    s = requests.Session()
    页 = 基址 + quote("/登录/")
    s.get(页, timeout=20)
    s.post(页, data={"csrfmiddlewaretoken": s.cookies.get("csrftoken"),
                   "username": 用户名 or 本机配置.管理员["用户名"],
                   "password": 密码 or 本机配置.管理员["密码"]},
           headers={"Referer": 页}, timeout=20)
    return s


def 后台登录(用户名=None, 密码=None):
    """后台登录（站长走这个）。/写/ 下所有页面都要求它自己的 session。"""
    s = requests.Session()
    页 = 基址 + quote("/写/登录/")
    s.get(页, timeout=20)
    s.post(页, data={"csrfmiddlewaretoken": s.cookies.get("csrftoken"),
                   "username": 用户名 or 本机配置.管理员["用户名"],
                   "password": 密码 or 本机配置.管理员["密码"]},
           headers={"Referer": 页}, timeout=20)
    return s


def 交纸条(会话, 内容, 署名="", 落款=""):
    址 = 基址 + quote("/空间/留言板/")
    return 会话.post(址, data={
        "csrfmiddlewaretoken": 会话.cookies.get("csrftoken"),
        "内容": 内容, "署名": 署名, "落款": 落款,
    }, headers={"Referer": 址}, timeout=20)


def 做张图():
    """造一张最小的合法 PNG（1×1 像素），用来测上传。"""
    from PIL import Image

    缓 = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 170, 120)).save(缓, format="PNG")
    缓.seek(0)
    return SimpleUploadedFile("测试照片.png", 缓.read(), content_type="image/png")


def 主函数():
    # 先清掉上次跑测试留下的
    纸条.objects.filter(内容__startswith="【测试】").delete()
    照片.objects.filter(一句话__startswith="【测试】").delete()

    测试用户 = User.objects.filter(username="测试留言员").first()
    if not 测试用户:
        测试用户 = User.objects.create_user("测试留言员", password="测试用密码123")

    print("【1】匿名访客")
    墙 = requests.get(基址 + quote("/空间/留言板/"), timeout=20)
    判(墙.status_code == 200, "留言板能打开（%s）" % 墙.status_code)
    判("去登录" in 墙.text, "匿名看到「去登录」而不是空表单")
    判("写表单" not in 墙.text, "匿名没有留言表单")

    print("【2】登录用户投一张")
    用 = 登录("测试留言员", "测试用密码123")
    回 = 交纸条(用, "【测试】今天也有好好记录", 署名="小的", 落款="2026")
    判(回.status_code == 200, "投递请求成功")
    张 = 纸条.objects.filter(内容__startswith="【测试】今天也有好好记录").first()
    判(张 is not None, "纸条入库了")
    判(张 is not None and 张.状态 == "待审", "状态是待审（%s）" % (张.状态 if 张 else "?"))

    我的墙 = 用.get(基址 + quote("/空间/留言板/"), timeout=20).text
    判("【测试】今天也有好好记录" in 我的墙, "作者自己在墙上能看到这张")
    判("等站长看" in 我的墙, "待审的有角标提示")

    print("【3】别人看不到待审的")
    匿名墙 = requests.get(基址 + quote("/空间/留言板/"), timeout=20).text
    判("【测试】今天也有好好记录" not in 匿名墙, "匿名看不到待审的")

    print("【4】站长审核通过")
    站 = 后台登录()
    审页 = 站.get(基址 + quote("/写/留言审核/"), timeout=20)
    判(审页.status_code == 200, "审核台能打开（%s）" % 审页.status_code)
    判("【测试】今天也有好好记录" in 审页.text, "审核台里能看到待审的那张")

    址 = 基址 + quote("/写/留言审核/")
    站.post(址, data={"csrfmiddlewaretoken": 站.cookies.get("csrftoken"),
                     "动作": "通过", "编号": 张.pk},
            headers={"Referer": 址}, timeout=20)
    张.refresh_from_db()
    判(张.状态 == "通过", "状态改成通过了（%s）" % 张.状态)

    匿名墙2 = requests.get(基址 + quote("/空间/留言板/"), timeout=20).text
    判("【测试】今天也有好好记录" in 匿名墙2, "通过后匿名也能看到")

    print("【5】退回")
    回2 = 交纸条(用, "【测试】这张要被退回")
    张2 = 纸条.objects.filter(内容__startswith="【测试】这张要被退回").first()
    站.post(址, data={"csrfmiddlewaretoken": 站.cookies.get("csrftoken"),
                     "动作": "退回", "编号": 张2.pk, "理由": "测试退回"},
            headers={"Referer": 址}, timeout=20)
    张2.refresh_from_db()
    判(张2.状态 == "退回", "状态是退回（%s）" % 张2.状态)
    判(纸条.objects.filter(pk=张2.pk).exists(), "记录还在（没删）")
    判("【测试】这张要被退回" not in requests.get(基址 + quote("/空间/留言板/"), timeout=20).text,
       "退回后不在墙上")

    print("【6】字数超限被拒")
    长文 = "【测试】" + "字" * 400
    回3 = 交纸条(用, 长文)
    判(not 纸条.objects.filter(内容__startswith="【测试】字字字").exists(), "超长的没入库")

    print("【7】一分钟内投太多被限流")
    for i in range(4):
        交纸条(用, "【测试】连投 %d" % i)
    连投数 = 纸条.objects.filter(内容__startswith="【测试】连投").count()
    判(连投数 <= 3, "连投 4 次只进了 %d 张（限流生效）" % 连投数)

    print("【8】照片墙前台")
    图墙 = requests.get(基址 + quote("/空间/照片墙/"), timeout=20)
    判(图墙.status_code == 200, "照片墙匿名能打开（%s）" % 图墙.status_code)

    print("【9】非站长进不了照片墙后台")
    回4 = 用.get(基址 + quote("/写/照片墙/"), timeout=20, allow_redirects=False)
    判(回4.status_code in (302, 403), "普通用户被挡（%s）" % 回4.status_code)

    print("【10】站长上传照片")
    上传页 = 站.get(基址 + quote("/写/照片墙/"), timeout=20)
    判(上传页.status_code == 200, "照片墙后台能打开（%s）" % 上传页.status_code)

    后址 = 基址 + quote("/写/照片墙/")
    站.post(后址, data={
        "csrfmiddlewaretoken": 站.cookies.get("csrftoken"),
        "动作": "上传",
        "一句话": "【测试】春日午后",
        "分类": "生活",
        "排序": "0",
        "拍立得": "1",
    }, files={"图片": 做张图()}, headers={"Referer": 后址}, timeout=30)

    片 = 照片.objects.filter(一句话="【测试】春日午后").first()
    判(片 is not None, "照片入库了")
    if 片:
        判(os.path.isfile(片.图片.path), "文件真的存到磁盘了")
        判(片.胶带色 in ["薄荷", "樱粉", "杏橙", "牛皮", "柠檬"],
           "随机配了胶带色（%s）" % 片.胶带色)
        判(abs(片.倾斜角度) <= 2.6, "随机配了倾斜角（%.2f 度）" % 片.倾斜角度)

    墙页 = requests.get(基址 + quote("/空间/照片墙/"), timeout=20).text
    判("【测试】春日午后" in 墙页, "照片出现在前台墙上")

    print("【11】删照片连文件一起删")
    如果路径 = 片.图片.path if 片 else ""
    站.post(后址, data={"csrfmiddlewaretoken": 站.cookies.get("csrftoken"),
                      "动作": "删除", "编号": 片.pk},
            headers={"Referer": 后址}, timeout=20)
    判(not 照片.objects.filter(pk=片.pk).exists(), "记录删掉了")
    判(not os.path.isfile(如果路径), "文件也删掉了")

    print("【12】空间页里的入口")
    for 键 in ["留言板", "照片墙"]:
        应 = 空间应用.objects.filter(键=键).first()
        址 = 应.前台地址() if 应 else ""
        判(bool(址), "「%s」有地址了（%s）" % (键, 址))

    # 清理
    纸条.objects.filter(内容__startswith="【测试】").delete()
    照片.objects.filter(一句话__startswith="【测试】").delete()

    print()
    print("=" * 50)
    print("通过 %d 项，失败 %d 项" % (通过, 失败))
    print("=" * 50)
    return 0 if 失败 == 0 else 1


if __name__ == "__main__":
    sys.exit(主函数())
