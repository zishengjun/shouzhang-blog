# -*- coding: utf-8 -*-
"""把抓下来的二次元图缩到合适尺寸，并把一张大图切成多张不同裁切。

为什么需要这一步：
    booru 的原图动辄 3000×1700、单张 16MB。直接当封面用，列表页一次要拉
    几十 MB，手机打开直接卡死。所以统一压到 1280 宽、质量 82 的 JPEG。

    另外，一张好看的图可以按不同位置裁出好几张不同的封面 ——
    比如同一幅风景，裁左边、中间、右边，出来的观感完全不同。
    这样 2 张原图就能供 6~10 篇文章，不用为了数量去抓低质量的图。

只依赖 Pillow（项目本来就装了）。

跑法（在 F:\\wwwroot\\zisheng 里）：
    python 处理配图.py
"""
import json
import os
import sys

from PIL import Image

根目录 = os.path.dirname(os.path.abspath(__file__))
原图目录 = os.path.join(根目录, "上传", "二次元")
输出目录 = os.path.join(根目录, "上传", "配图")

# 输出尺寸：16:9，1280 宽足够铺满卡片和头条（头条最多 1100px 宽）
输出宽 = 1280
输出高 = 720
质量 = 82


def 去黑边(图):
    """裁掉上下（或左右）的纯黑/纯白边。

    为什么需要：booru 上有不少「游戏截图/带黑边的作品」，
    直接裁 16:9 会把黑边留在画面里，卡片上就是上下两条黑杠（实测遇到）。
    """
    if 图.mode != "RGB":
        图 = 图.convert("RGB")

    宽, 高 = 图.size
    像素 = 图.load()

    def 是边(色):
        # 允许一点点噪点：接近纯黑/纯白都算边
        return all(v <= 18 for v in 色) or all(v >= 238 for v in 色)

    def 整行是边(y):
        for x in range(0, 宽, max(1, 宽 // 60)):
            if not 是边(像素[x, y]):
                return False
        return True

    def 整列是边(x):
        for y in range(0, 高, max(1, 高 // 60)):
            if not 是边(像素[x, y]):
                return False
        return True

    上 = 0
    while 上 < 高 // 4 and 整行是边(上):
        上 += 1
    下 = 高 - 1
    while 下 > 高 * 3 // 4 and 整行是边(下):
        下 -= 1
    左 = 0
    while 左 < 宽 // 4 and 整列是边(左):
        左 += 1
    右 = 宽 - 1
    while 右 > 宽 * 3 // 4 and 整列是边(右):
        右 -= 1

    if 右 - 左 < 宽 * 0.5 or 下 - 上 < 高 * 0.5:
        # 判断不可靠，别裁
        return 图, 0, 0

    if (左, 上, 右, 下) == (0, 0, 宽 - 1, 高 - 1):
        return 图, 0, 0
    return 图.crop((左, 上, 右 + 1, 下 + 1)), 左, 上


def 裁切保存(图, 左, 上, 宽, 高, 输出名):
    """从原图里裁一块出来，缩放后存成 JPEG。

    注意：不放大。safebooru 的 sample 版只有 850px 宽，
    强行拉到 1280 会糊成一片（实测）。所以按「不超过原裁切宽度」来定输出尺寸，
    小图就保持小图 —— 卡片上显示时本来就只有 200~1100px 宽，够用。
    """
    块 = 图.crop((左, 上, 左 + 宽, 上 + 高))

    # 输出尺寸取 min(目标宽, 裁切宽)，保持 16:9
    最终宽 = min(输出宽, 块.width)
    最终高 = int(最终宽 / (输出宽 / 输出高))
    块 = 块.resize((最终宽, 最终高), Image.LANCZOS)

    if 块.mode != "RGB":
        块 = 块.convert("RGB")

    目标 = os.path.join(输出目录, 输出名)
    块.save(目标, "JPEG", quality=质量, optimize=True, progressive=True)
    return os.path.getsize(目标), 最终宽, 最终高


def 主函数():
    os.makedirs(输出目录, exist_ok=True)

    原图们 = [
        名
        for 名 in os.listdir(原图目录)
        if 名.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
    ]
    if not 原图们:
        print("没有原图，先跑 抓二次元图.py")
        return 1

    清单 = []
    序 = 0

    for 名 in sorted(原图们):
        路径 = os.path.join(原图目录, 名)
        try:
            图 = Image.open(路径)
        except Exception as 错:
            print("打不开 %s：%s" % (名, 错))
            continue

        原宽, 原高 = 图.size
        print("%-24s %dx%d" % (名, 原宽, 原高))

        # 先去黑边（游戏截图常见），否则裁出来的封面上下会有黑杠
        图, 裁左, 裁上 = 去黑边(图)
        新宽, 新高 = 图.size
        if (裁左, 裁上) != (0, 0):
            print("   去掉黑边：%dx%d -> %dx%d" % (原宽, 原高, 新宽, 新高))
            原宽, 原高 = 新宽, 新高

        # 先按比例算出一个「最大可用裁切框」，再在里面滑动取几个位置
        比例 = 输出宽 / 输出高
        可用高 = 原高
        可用宽 = int(可用高 * 比例)
        if 可用宽 > 原宽:
            可用宽 = 原宽
            可用高 = int(可用宽 / 比例)

        # 横向能滑动的范围。取 3 个位置：左、中、右
        左们 = [0, (原宽 - 可用宽) // 2, 原宽 - 可用宽]
        左们 = list(dict.fromkeys(左们))  # 去重（原图刚好同宽时只有一个）

        上 = (原高 - 可用高) // 2

        for 左 in 左们:
            序 += 1
            输出名 = "配图-%02d.jpg" % 序
            大小, 实宽, 实高 = 裁切保存(图, 左, 上, 可用宽, 可用高, 输出名)
            清单.append(
                {
                    "文件": 输出名,
                    "来源图": 名,
                    "裁切左": 左,
                    "宽": 实宽,
                    "高": 实高,
                }
            )
            print("   -> %-14s 左%-5d %dx%d  %d KB" % (输出名, 左, 实宽, 实高, 大小 // 1024))

    清单路径 = os.path.join(输出目录, "清单.json")
    with open(清单路径, "w", encoding="utf-8") as 文件:
        json.dump(清单, 文件, ensure_ascii=False, indent=1)

    print("=" * 60)
    print("产出 %d 张配图，目录：%s" % (len(清单), 输出目录))
    return 0


if __name__ == "__main__":
    sys.exit(主函数())
