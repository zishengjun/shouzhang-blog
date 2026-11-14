# -*- coding: utf-8 -*-
"""限流：挡住暴力登录、批量注册、留言轰炸。

为什么要有：这一套后台是靠密码保护的，没有失败上限的话，密码就能被慢慢穷举。
个人站不会有人盯上太久，但自动化脚本是天天扫的，撞库字典跑一晚就够了。

做法：不引第三方库，用 Django 缓存的「固定窗口计数」——
    同一个 key 在窗口内计数，超过上限就拒绝，窗口过期自动清零。
数据库缓存换个进程也有效（LocMemCache 是单进程的，这里够用；
真要多进程共享再换 Redis 或数据库缓存）。

口径：
  · 登录：同 IP 10 分钟内最多失败 8 次（成功后清零）
  · 注册：同 IP 1 小时最多 5 个账号
  · 留言：同 IP 10 分钟最多 10 条
  · 点赞：同 IP 1 分钟最多 60 次（正常点击根本到不了）
"""
from django.core.cache import cache


def _客户端IP(请求):
    """真实客户端 IP。走 frp / 反代时 REMOTE_ADDR 是 127.0.0.1，要看 X-Forwarded-For。

    注意：X-Forwarded-For 可以被伪造。这里只取第一个值当客户端，
    在「你自己控制的 frp + nginx」这种链路里是可信的；如果哪天直接暴露给公网，
    就得让最外层代理去清洗这个头。
    """
    转发 = 请求.META.get("HTTP_X_FORWARDED_FOR", "")
    if 转发:
        return 转发.split(",")[0].strip()[:45]
    return (请求.META.get("REMOTE_ADDR") or "")[:45] or "未知"


def 数一下(桶, 请求, 上限, 窗口秒):
    """在窗口内给这个 IP 记一次。返回 (还能不能继续, 还要等多少秒)。

    key 里带窗口时间片（now // 窗口），到点自动换 key，等于自然清零，
    不用定时任务去清理过期计数。

    为什么用 get + set 而不是 add + incr：
        LocMemCache 下 add(键, 0) 后再 incr(键) 行为不稳（实测计数器一直停在 1，
        限流形同虚设）。这里两个实例各自处理请求、并发量极小，
        get/+1/set 的竞态最多漏记一两次，换来的是「一定会计数」。
    """
    import time

    片 = int(time.time()) // 窗口秒
    键 = "限流:%s:%s:%d" % (桶, _客户端IP(请求), 片)

    次 = cache.get(键) or 0
    次 += 1
    cache.set(键, 次, 窗口秒 + 5)

    余下 = 窗口秒 - (int(time.time()) % 窗口秒)
    return 次 <= 上限, 余下


def 清零(桶, 请求):
    """成功之后把计数清掉（比如登录成功），免得之前的失败影响下次。"""
    import time

    # 窗口键按时间片算，得把当前片和上一片都清掉
    for 片 in (int(time.time()) // 600, int(time.time()) // 600 - 1):
        cache.delete("限流:%s:%s:%d" % (桶, _客户端IP(请求), 片))


def 还能试吗(桶, 请求, 上限, 窗口秒):
    """只读检查，不计数。用于「进去之前先看看封没封」。"""
    import time

    片 = int(time.time()) // 窗口秒
    次 = cache.get("限流:%s:%s:%d" % (桶, _客户端IP(请求), 片), 0)
    余下 = 窗口秒 - (int(time.time()) % 窗口秒)
    return 次 < 上限, 余下
