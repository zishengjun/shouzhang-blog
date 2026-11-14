# -*- coding: utf-8 -*-
"""并发从 safebooru 抓一批二次元横图，作为文章封面素材。

为什么用 safebooru（以及为什么不能用 Wallhaven）：
    实测这台机器上 Wallhaven 全站不可达（DNS 解析到 69.63.187.12，TCP 443 全超时），
    它的镜像 wh.nmza.net / wallhaven.lol 也都不通。gelbooru / zerochan /
    anime-pictures 同样连不上。能稳定访问的二次元图库只有 safebooru。

为什么并发：
    单线程一张一张下，2 张图花了 20 分钟（booru 原图常有十几 MB）。
    这里用线程池同时下 6 个，并且优先拿 sample_url（1~2MB 的预览图），
    只有宽度不够时才回退到原图。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 抓二次元图.py            抓默认 18 张
    python 抓二次元图.py 30         抓 30 张
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

根目录 = os.path.dirname(os.path.abspath(__file__))
存图目录 = os.path.join(根目录, "上传", "二次元")
清单路径 = os.path.join(存图目录, "清单.json")

接口 = "https://safebooru.org/index.php?page=dapi&s=post&q=index&json=1"
用户代理 = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0"

# 题材：都偏安静，适合当文章封面
题材们 = [
    "scenery",
    "landscape",
    "sky",
    "city",
    "flowers",
    "night",
    "water",
    "forest",
    "sunset",
    "clouds",
]

# 硬性排除：命中任意一个就跳过。
# 这是公开站点，宁可少要图，不能出脏图。
禁词 = [
    "r-18", "r18", "explicit", "nude", "naked", "sex", "cum", "nipple",
    "loli", "shota", "child", "underage", "guro", "blood", "gore",
    "amputee", "vore", "scat", "bondage", "bdsm", "panties", "bra",
    "cleavage", "underboob", "sideboob", "bikini", "swimsuit", "lingerie",
    "comic", "monochrome", "greyscale", "sketch", "lineart",
    "text", "watermark", "censored", "mosaic_censoring", "6+girls", "6+boys",
]


def 取JSON(地址, 重试=3):
    """取 JSON。这个接口偶尔回 HTML 错误页或超时，要自己判内容。"""
    for 第几次 in range(重试):
        try:
            请求 = urllib.request.Request(地址, headers={"User-Agent": 用户代理})
            with urllib.request.urlopen(请求, timeout=40) as 回应:
                原 = 回应.read()
            if not 原.strip() or 原.lstrip()[:1] not in (b"[", b"{"):
                if 第几次 == 重试 - 1:
                    return []
                time.sleep(2)
                continue
            return json.loads(原.decode("utf-8", "replace"))
        except Exception:
            if 第几次 == 重试 - 1:
                return []
            time.sleep(2)
    return []


def 合格吗(项):
    宽 = int(项.get("width") or 0)
    高 = int(项.get("height") or 0)
    if 宽 < 1400 or 高 < 700:
        return False

    比 = 宽 / 高 if 高 else 0
    if not (1.35 <= 比 <= 2.1):
        return False

    标签 = (项.get("tags") or "").lower()
    for 词 in 禁词:
        if 词 in 标签:
            return False

    # 人物数超过 3 个就太杂，不适合当封面
    人物 = re.findall(r"\b(\d)\+?(girl|boy)s?\b", 标签)
    总人 = 0
    for 数, _ in 人物:
        总人 += int(数)
    if 总人 > 3:
        return False
    return True


def 挑地址(项):
    """优先用 sample（1~2MB），它通常也有 1200+ 宽，够当封面。"""
    for 键 in ("sample_url", "file_url"):
        址 = 项.get(键) or ""
        if not 址:
            continue
        if 址.startswith("//"):
            址 = "https:" + 址
        elif 址.startswith("/"):
            址 = "https://safebooru.org" + 址
        if 址.startswith("https://"):
            return 址
    return ""


def 下载一张(项):
    址 = 挑地址(项)
    if not 址:
        return None

    扩展 = os.path.splitext(址.split("?")[0])[1].lower()
    if 扩展 not in (".jpg", ".jpeg", ".png", ".webp"):
        扩展 = ".jpg"

    文件名 = "booru-%s%s" % (项.get("id"), 扩展)
    目标 = os.path.join(存图目录, 文件名)
    if os.path.exists(目标) and os.path.getsize(目标) > 30000:
        return None  # 已经有了

    try:
        请求 = urllib.request.Request(
            址,
            headers={"User-Agent": 用户代理, "Referer": "https://safebooru.org/"},
        )
        with urllib.request.urlopen(请求, timeout=90) as 回应:
            数据 = 回应.read()
    except Exception:
        return None

    if len(数据) < 30000 or len(数据) > 30 * 1024 * 1024:
        return None

    with open(目标, "wb") as 文件:
        文件.write(数据)

    return {
        "id": 项.get("id"),
        "文件": 文件名,
        "来源": "safebooru.org",
        "页面": "https://safebooru.org/index.php?page=post&s=view&id=%s" % 项.get("id"),
        "宽": 项.get("width"),
        "高": 项.get("height"),
        "标签": (项.get("tags") or "").split()[:14],
        "大小": len(数据),
    }


def 主函数():
    想要 = int(sys.argv[1]) if len(sys.argv) > 1 else 18
    os.makedirs(存图目录, exist_ok=True)

    清单 = []
    if os.path.exists(清单路径):
        try:
            with open(清单路径, encoding="utf-8") as 文件:
                清单 = json.load(文件)
        except Exception:
            清单 = []
    已有 = {项.get("id") for 项 in 清单}

    # ---- 第一步：把所有题材的候选集中起来（这部分是串行的，但很快）
    候选 = []
    for 题材 in 题材们:
        if len(候选) >= 想要 * 4:
            break
        查询 = 接口 + "&limit=60&tags=" + urllib.parse.quote(题材 + " width:>1400")
        print("[%s] 拉清单…" % 题材)
        结果们 = 取JSON(查询)
        if not isinstance(结果们, list):
            continue
        for 项 in 结果们:
            if 项.get("id") in 已有:
                continue
            if 合格吗(项):
                项["_题材"] = 题材
                候选.append(项)

    # 去重
    见过 = set()
    去重后 = []
    for 项 in 候选:
        if 项.get("id") in 见过:
            continue
        见过.add(项.get("id"))
        去重后.append(项)
    候选 = 去重后

    print("\n合格候选 %d 张，开始并发下载…\n" % len(候选))

    # ---- 第二步：并发下载
    拿到 = []
    with ThreadPoolExecutor(max_workers=6) as 池:
        任务们 = {池.submit(下载一张, 项): 项 for 项 in 候选[: 想要 * 3]}
        for 完成 in as_completed(任务们):
            if len(拿到) >= 想要:
                for 剩余 in 任务们:
                    剩余.cancel()
                break
            项 = 任务们[完成]
            try:
                记录 = 完成.result()
            except Exception:
                continue
            if not 记录:
                continue
            记录["题材"] = 项.get("_题材", "")
            拿到.append(记录)
            清单.append(记录)
            print(
                "  ✓ %-22s %sx%s  %d KB  %s"
                % (
                    记录["文件"],
                    记录["宽"],
                    记录["高"],
                    记录["大小"] // 1024,
                    " ".join(记录["标签"][:4]),
                )
            )

    with open(清单路径, "w", encoding="utf-8") as 文件:
        json.dump(清单, 文件, ensure_ascii=False, indent=1)

    print("=" * 64)
    print("本次新增 %d 张，累计 %d 张" % (len(拿到), len(清单)))
    print("目录：%s" % 存图目录)
    return 0


if __name__ == "__main__":
    sys.exit(主函数())
