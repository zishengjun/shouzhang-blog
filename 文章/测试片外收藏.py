# -*- coding: utf-8 -*-
"""片外收藏分类、页面筛选与原页面跳转的回归测试。"""
from pathlib import Path

from django.test import SimpleTestCase, override_settings


项目目录 = Path(__file__).resolve().parent.parent


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class 测试片外收藏(SimpleTestCase):
    def test_前台数据将片外收藏和播放器清单分开(self):
        视图 = (项目目录 / "文章" / "views.py").read_text(encoding="utf-8")
        起点 = 视图.index("    清单 = [")
        终点 = 视图.index("    # 排片表上每一场的厅号", 起点)
        播放清单代码 = 视图[起点:终点]
        self.assertIn("片外收藏.objects", 视图)
        self.assertNotIn("片外收藏", 播放清单代码)

    def test_卡片模板要求原页新窗口与分类筛选标记(self):
        模板 = (项目目录 / "模板" / "视频.html").read_text(encoding="utf-8")
        self.assertIn('href="{{ 项.原页面地址 }}" target="_blank" rel="noopener noreferrer"', 模板)
        self.assertIn('data-片外分类值="{{ 项.分类_id|default:\'\' }}"', 模板)
        self.assertIn("片外收藏区", 模板)
        self.assertIn("data-片外入口", 模板)

    def test_片外接口使用独立模型并接受分类和原页字段(self):
        接口 = (项目目录 / "文章" / "写作接口.py").read_text(encoding="utf-8")
        起点 = 接口.index("def 片外收藏接口(请求):")
        终点 = 接口.index("def 片外分类接口(请求):", 起点)
        接口代码 = 接口[起点:终点]
        self.assertIn("片外收藏.objects", 接口代码)
        self.assertIn("片外分类.objects", 接口代码)
        self.assertIn("原页面地址", 接口代码)

