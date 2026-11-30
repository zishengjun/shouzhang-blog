# -*- coding: utf-8 -*-
"""临时脚本：截一张高视口的页面，方便看右栏全貌。

跑法：
    python _截高栏.py http://127.0.0.1:8090/zisheng/文章/ 高栏 1920 2400
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import 截图


def 主函数():
    地址 = sys.argv[1]
    名字 = sys.argv[2] if len(sys.argv) > 2 else "高栏"
    宽 = int(sys.argv[3]) if len(sys.argv) > 3 else 1920
    高 = int(sys.argv[4]) if len(sys.argv) > 4 else 2400
    输出 = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "_截图_%s.png" % 名字
    )
    print("截 %s (%dx%d) -> %s" % (地址, 宽, 高, 输出))
    return 0 if 截图.截(地址, 名字, 宽, 高, 输出) else 1


if __name__ == "__main__":
    sys.exit(主函数())
