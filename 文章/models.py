# -*- coding: utf-8 -*-
"""博客的数据模型：文章、分类、标签、友链、站点设置。"""
import os
import re
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone


def 统计正文字数(正文):
    """按本站口径统计正文，去掉空白后再数字符。"""
    return len(re.sub(r"\s", "", 正文 or ""))


class 分类(models.Model):
    """文章分类，支持父子层级（自己指向自己）。

    为什么要层级：旧站有「考研英语学习 / 考研单词」这种二级目录，
    一层分类表达不了。个人博客不需要无限深，但两级是刚需（学科 / 子科目）。

    实现用的是「邻接表」（上级指向上级），不是嵌套集合：
        · 加/改一个分类只写一行，不用重算整棵树的左右值
        · 查某个分类的所有子孙要递归，但分类总数就十几个，代价可忽略

    别名全局唯一，父子之间也不能重名 —— 网址用的是别名，撞了会打架。
    """

    名字 = models.CharField("名字", max_length=40, unique=True)
    别名 = models.SlugField("网址别名", max_length=40, unique=True, allow_unicode=True)
    上级 = models.ForeignKey(
        "self", verbose_name="上级分类", on_delete=models.CASCADE,
        null=True, blank=True, related_name="子分类",
        help_text="留空就是顶级分类。比如「考研单词」可以挂到「考研英语学习」下面。",
    )
    描述 = models.CharField("描述", max_length=200, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")

    class Meta:
        verbose_name = verbose_name_plural = "分类"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.路径()

    def 路径(self, 分隔=" / "):
        """带上级的名字：考研英语学习 / 考研单词。后台和下拉框里用这个，免得重名混淆。"""
        名们 = [self.名字]
        上 = self.上级
        层数 = 0
        while 上 is not None and 层数 < 10:      # 上限是防数据出错时死循环
            名们.insert(0, 上.名字)
            上 = 上.上级
            层数 += 1
        return 分隔.join(名们)

    def 深度(self):
        """0 = 顶级，1 = 二级。模板里拿来缩进。"""
        层 = 0
        上 = self.上级
        while 上 is not None and 层 < 10:
            层 += 1
            上 = 上.上级
        return 层

    def 子孙们(self):
        """我自己 + 所有下级（递归）。点父分类时把子分类的文章也带上。"""
        结果 = [self]
        for 子 in self.子分类.all():
            结果.extend(子.子孙们())
        return 结果

    def 换上级会成环吗(self, 候选):
        """把 候选 设成我的上级，会不会形成环？"""
        if 候选 is None:
            return False
        if 候选.pk == self.pk:
            return True
        上 = 候选
        层 = 0
        while 上 is not None and 层 < 10:
            if 上.pk == self.pk:
                return True
            上 = 上.上级
            层 += 1
        return False

    def 文章数(self, 含下级=False):
        """已发布文章数。含下级时把子分类的文章也算上。"""
        if not 含下级:
            return self.文章集.filter(已发布=True).count()
        编号们 = [类.pk for 类 in self.子孙们()]
        return 文章.objects.filter(已发布=True, 分类__in=编号们).count()

    def 网址(self):
        return reverse("分类页", args=[self.别名])


class 标签(models.Model):
    名字 = models.CharField("名字", max_length=40, unique=True)
    别名 = models.SlugField("网址别名", max_length=40, unique=True, allow_unicode=True)

    class Meta:
        verbose_name = verbose_name_plural = "标签"
        ordering = ["名字"]

    def __str__(self):
        return self.名字

    def 文章数(self):
        return self.文章集.filter(已发布=True).count()

    def 网址(self):
        return reverse("标签页", args=[self.别名])


class 文章(models.Model):
    """一篇文章。Markdown 存原文，渲染在后台做（带缓存）。"""

    标题 = models.CharField("标题", max_length=200)
    别名 = models.SlugField(
        "网址别名",
        max_length=200,
        unique=True,
        allow_unicode=True,
        help_text="浏览器地址栏里那一截。留空会自动用标题生成。",
    )
    正文 = models.TextField("正文（Markdown）", blank=True, default="")
    字数 = models.PositiveIntegerField("字数", default=0, editable=False)
    摘要 = models.CharField(
        "摘要",
        max_length=300,
        blank=True,
        default="",
        help_text="列表页显示的一句话。留空自动从正文里抠。",
    )
    封面 = models.ImageField("封面图", upload_to="封面/", blank=True, null=True)

    分类 = models.ForeignKey(
        分类,
        verbose_name="分类",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="文章集",
    )
    标签 = models.ManyToManyField(标签, verbose_name="标签", blank=True, related_name="文章集")
    作者 = models.ForeignKey(
        User, verbose_name="作者", on_delete=models.SET_NULL, null=True, blank=True
    )

    已发布 = models.BooleanField("已发布", default=False, help_text="不勾选就是草稿，只有你能看见")

    # 可见范围（2026-11-25 新增）：
    #   原来只有「已发布」一个开关，能表达的就两档 —— 公开 / 草稿。
    #   用户要的是三档：仅自己可看、站长和一级用户可看、下架。
    # 为什么不复用 已发布、也不删它：
    #   已发布 被 50 多处读着（列表、分类计数、sitemap、写作接口、账号页…），
    #   动它等于同时改 50 处，风险太大。这里加一个新维度，
    #   让 可见范围 只在「已发布=True」的前提下细分权限：
    #     公开      → 谁都能看（和以前完全一样）
    #     一级可看  → 站长 + 一级用户 + 作者本人
    #     仅自己    → 只有作者本人（和站长，站长本来就能进后台看草稿）
    #   已发布=False（草稿）与它并存不冲突：草稿永远只有作者和站长能看，
    #   这一栏只在发布之后才起作用。
    可见范围 = models.CharField(
        "可见范围", max_length=10, default="公开",
        choices=[
            ("公开", "公开 —— 所有人都能看"),
            ("一级", "只给站长和一级用户看"),
            ("仅自己", "仅自己可看"),
        ],
        help_text="先勾「已发布」，这一栏才有意义。仅自己 / 一级用户 的文章不会出现在列表、分类和 sitemap 里",
    )

    置顶 = models.BooleanField("置顶", default=False)
    发布时间 = models.DateTimeField("发布时间", default=timezone.now)
    修改时间 = models.DateTimeField("修改时间", auto_now=True)
    创建时间 = models.DateTimeField("创建时间", auto_now_add=True)

    浏览量 = models.IntegerField("浏览量", default=0, editable=False)

    class Meta:
        verbose_name = verbose_name_plural = "文章"
        ordering = ["-置顶", "-发布时间"]
        indexes = [
            models.Index(fields=["-发布时间"]),
            models.Index(fields=["已发布", "-发布时间"]),
        ]

    def __str__(self):
        return self.标题

    # ---------------------------------------------------------------- 可见性
    # 为什么把「谁能看」集中成方法、而不是散在各视图里写 if：
    #   前台有二十来处要判断「这篇文章该不该对这个人显示」
    #   （列表、分类、标签、动态、详情、上一篇、下一篇、留言、sitemap、写作接口…）。
    #   每处各写一遍的话，加一档新的可见范围就要改二十遍，必然漏。
    #   统一走这两个入口：
    #     能看吗(用户)      —— 单个对象能不能看
    #     给人看的(查询集, 用户) —— 从查询集里筛掉不该看的
    def 能看吗(self, 用户=None):
        """这个用户能不能看这篇。

        规则（自上而下，先撞上哪条算哪条）：
          1. 站长（is_staff）永远能看 —— 后台本来就要看见一切
          2. 草稿（已发布=False）：只有作者本人能看
          3. 已发布的：
               公开     → 谁都能看
               一级     → 一级用户（用户等级 ≤ 1）和作者本人能看
               仅自己   → 只有作者本人能看
        没登录（匿名）：只有「公开」能看。
        """
        if 用户 is not None and 用户.is_authenticated:
            if 用户.is_staff:
                return True
            # 作者本人：自己的文章自己总能看到
            if self.作者_id and self.作者_id == 用户.pk:
                return True

        if not self.已发布:
            return False

        范围 = self.可见范围 or "公开"
        if 范围 == "公开":
            return True
        if 用户 is None or not 用户.is_authenticated:
            return False
        if 范围 == "一级":
            # 一级用户：用户等级表里 ≤ 1（站长在上面已经放行了）
            from .models import 取用户等级

            try:
                return 取用户等级(用户) <= 1
            except Exception:
                return False
        return False   # 仅自己

    @classmethod
    def 给人看的(cls, 查询集, 用户=None):
        """从查询集里筛出这个人能看的文章。

        为什么要这个方法而不是到处 filter(可见范围="公开")：
            只筛「公开」会把作者自己那篇「仅自己」也筛掉 ——
            作者回到前台找不到自己刚写的文章，会以为丢了。
            规则和 能看吗 保持一致，只是翻译成一条 SQL。

        四段并起来（OR），对应 能看吗 里的四种放行：
          1. 已发布 + 公开（含历史数据里可见范围为空串的）
          2. 已发布 + 一级      → 一级用户和站长
          3. 自己写的           → 含草稿、含「仅自己」
          4. 站长               → 已发布的全看（草稿仍只在后台看，前台列表不带）
        """
        from django.db.models import Q

        公开段 = Q(已发布=True) & (Q(可见范围="公开") | Q(可见范围=""))

        if 用户 is None or not 用户.is_authenticated:
            return 查询集.filter(公开段)

        if 用户.is_staff:
            # 站长：凡是已发布的都看得到。草稿不进前台列表 ——
            # 那不是权限问题，是「草稿不该混在文章流里」的产品选择，
            # 要看草稿去后台，那里有独立的「草稿」筛选。
            return 查询集.filter(已发布=True)

        条件 = 公开段 | Q(作者=用户)

        # 一级用户额外能看「一级」那一档
        from .models import 取用户等级

        try:
            是_一级 = 取用户等级(用户) <= 1
        except Exception:
            是_一级 = False
        if 是_一级:
            条件 = 条件 | (Q(已发布=True) & Q(可见范围="一级"))

        return 查询集.filter(条件)

    def 谁能看说明(self):
        """给后台列表 / 详情页用的一句人话。"""
        if not self.已发布:
            return "草稿（只有你和站长能看）"
        return {
            "公开": "公开",
            "一级": "站长 + 一级用户",
            "仅自己": "仅自己",
        }.get(self.可见范围 or "公开", "公开")

    @classmethod
    def 公开的(cls, 查询集=None):
        """只留「谁都能看」的那些（已发布 + 公开）。

        为什么单独一个方法：全站统计（文章数、字数、建站时间、sitemap）不该把
        「仅自己」「一级」那几篇算进去 —— 那些是没公开的内容，
        算进「全站有 300 篇文章」会让人对不上数。
        历史数据里 可见范围 可能是空串（迁移前建的），也当公开处理。
        """
        from django.db.models import Q

        if 查询集 is None:
            查询集 = cls.objects.all()
        return 查询集.filter(已发布=True).filter(Q(可见范围="公开") | Q(可见范围=""))

    def save(self, *args, **kwargs):
        更新字段 = kwargs.get("update_fields")

        # 正文变化时同步字数。只改发布状态、封面等字段时保留旧值，
        # 避免把一篇长文重新扫描一遍。
        if 更新字段 is None or "正文" in 更新字段:
            self.字数 = 统计正文字数(self.正文)
            if 更新字段 is not None:
                kwargs["update_fields"] = list(set(更新字段) | {"字数"})

        # 别名留空就按标题生成；重名就加序号，别让保存失败
        if not self.别名:
            候选 = self.标题.strip().replace(" ", "-")[:180] or "文章"
            现有 = 文章.objects.exclude(pk=self.pk).filter(别名=候选).exists()
            if 现有:
                序号 = 2
                while 文章.objects.exclude(pk=self.pk).filter(别名=f"{候选}-{序号}").exists():
                    序号 += 1
                候选 = f"{候选}-{序号}"
            self.别名 = 候选
        # 摘要留空就自动抠
        if not self.摘要:
            from 站点.工具 import 做摘要

            self.摘要 = 做摘要(self.正文)
        super().save(*args, **kwargs)

    def 网址(self):
        return reverse("文章页", args=[self.别名])

    def 正文网页(self):
        from 站点.工具 import 渲染

        return 渲染(self.正文)

    def 读时(self):
        if not self.字数:
            return 1
        return max(1, round(self.字数 / 400))

    def 上一篇(self, 用户=None):
        """时间上更早的一篇。

        为什么要传 用户（2026-11-25）：不传的话，「下一篇」会指到一篇
        这个访客根本看不到的文章（比如别人的「仅自己」），点过去被弹回来 ——
        看着像链接坏了。
        """
        return (
            文章.给人看的(文章.objects.filter(发布时间__lt=self.发布时间), 用户)
            .order_by("-发布时间")
            .first()
        )

    def 下一篇(self, 用户=None):
        """时间上更晚的一篇。理由同 上一篇。"""
        return (
            文章.给人看的(文章.objects.filter(发布时间__gt=self.发布时间), 用户)
            .order_by("发布时间")
            .first()
        )


class 安利分类(models.Model):
    """收藏网站的分类抽屉：工具、学习、素材……后台能自己建、改名、排序。

    和 心情分组 / 片单分组 是同一套做法（一张小表 + 外键 + 文本同步），
    服务的表是 友链（种类=收藏 的那一半）。

    为什么从自由文本改成表：
        原来 友链.分组 是随手填的文本，「工具」和「工具类」会被前台当成
        两个抽屉。改成表以后下拉里选，名字统一，后台也能改名、排序、删。
        老的文本分组由迁移脚本自动搬进来（见 0014 迁移），不丢数据。
    """

    名字 = models.CharField("分类名", max_length=20, unique=True)
    说明 = models.CharField("一句话说明", max_length=120, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    建组时间 = models.DateTimeField("建组时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "安利分类（收藏网站）"
        ordering = ["排序", "名字"]

    def __str__(self):
        return self.名字

    def 站数(self):
        return self.站们.filter(已上架=True).count()


class 友链(models.Model):
    """侧栏「安利」页里的一条：我收藏的网站，或者小伙伴的友链。

    两种放同一张表（原来的「友链」表加了一个「种类」）：字段几乎一样，
    后台一套增删改查就够，前台按种类分成上下两块。

    可见性（这次新加）：
        隐藏=True 的收藏只有站长和一级用户能看到（一级用户由站长在
        后台「用户等级」页授权，见 用户等级 表）。普通访客和未登录的人
        在安利页上完全看不到这一条 —— 不是前台藏起来，是视图里就不查出来。
    """

    种类选项 = [("收藏", "我收藏的网站"), ("友链", "小伙伴的友链")]

    种类 = models.CharField("放在哪一块", max_length=4, choices=种类选项, default="收藏")
    名字 = models.CharField("站点名", max_length=60)
    地址 = models.URLField("网址", help_text="完整地址，带 https://")
    描述 = models.CharField(
        "一句话安利", max_length=120, blank=True, default="",
        help_text="为什么推荐 / 这位小伙伴是谁。卡片上就显示这一句。",
    )
    分类夹 = models.ForeignKey(
        "安利分类", verbose_name="分类", blank=True, null=True,
        on_delete=models.SET_NULL, related_name="站们",
        help_text="工具、学习、素材……后台「安利分类」页能自己建。不选就是「没归类」",
    )
    分组 = models.CharField(
        "分组（旧文本，自动同步）", max_length=20, blank=True, default="",
        help_text="由上面的「分类」自动同步，一般不用手改",
    )
    隐藏 = models.BooleanField(
        "只给站长和一级用户看", default=False,
        help_text="打开后，普通访客和没登录的人在安利页看不到这一条",
    )
    封面 = models.ImageField(
        "图标 / 头像", upload_to="安利/", blank=True, null=True,
        help_text="网站图标或小伙伴的头像，方图最好。不传就用名字的第一个字。",
    )
    已上架 = models.BooleanField("放在安利页上", default=True)
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    添加时间 = models.DateTimeField("添加时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "安利（收藏 / 友链）"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名字

    def save(self, *args, **kwargs):
        """把外键 分类夹 的名字同步回 分组 这一列。理由同 歌曲.save()：
        前台和老代码读的是文本列，外键改名后不同步就会两边打架。"""
        字段们 = kwargs.get("update_fields")
        if 字段们 is None or "分类夹" in 字段们:
            新值 = self.分类夹.名字 if self.分类夹_id else ""
            if self.分组 != 新值:
                self.分组 = 新值
                if 字段们 is not None:
                    kwargs["update_fields"] = list(字段们) + ["分组"]
        super().save(*args, **kwargs)

    def 来源(self):
        """后台列表里那一列：放在哪一块。和歌单 / 片单的「来源」列共用一个位置。"""
        return self.种类

    def 域名(self):
        """卡片角上的小字：去掉协议和末尾斜杠，只留 example.com/路径。"""
        from urllib.parse import urlparse

        解析 = urlparse(self.地址 or "")
        return (解析.netloc + 解析.path).rstrip("/") or self.地址

    def 首字(self):
        """没传图标时，用名字的第一个字（英文转大写）。"""
        return (self.名字.strip()[:1] or "✦").upper()


class 友链申请(models.Model):
    """访客在安利页递上来的一张「换友链」名片，等站长审核。

    为什么单独一张表、不复用 友链 表：
        友链 是「已经挂上去的」，这条是「还没决定要不要挂的」。混在一起的话，
        前台查友链时每一处都得记得加一个「已上架 且 已审核」的条件，
        漏一处就会把没审的申请直接露出去。分表之后，友链 表里永远只有真友链。

    审核三档（和 纸条 那套一致，站长用起来不用重新学）：
        待审 —— 刚递上来，只有站长在后台看得到
        通过 —— 同时自动在 友链 表里建一条（种类=友链），前台立刻出现
        退回 —— 不显示、**不删**。万一是误判能改回来，也留个记录防重复递

    「自动建友链」这件事记在 已建友链 上：
        站长通过以后还想改名字、换图标、调顺序，就去「安利管理」里改那条真友链；
        这里只留一根线，万一要撤销（比如后来发现是垃圾站），知道该删哪一条。
    """

    状态选项 = [
        ("待审", "待审核"),
        ("通过", "已通过"),
        ("退回", "已退回"),
    ]

    站点名 = models.CharField("站点名", max_length=60)
    地址 = models.URLField("网址", help_text="对方站点的完整地址，带 https:// 或 http://")
    简介 = models.CharField(
        "一句话简介", max_length=120, blank=True, default="",
        help_text="名片下面那行小字。留空就用「一位很好的小伙伴」",
    )
    昵称 = models.CharField(
        "怎么称呼你", max_length=40, blank=True, default="",
        help_text="站长回复时用得上。留空就是「匿名访客」",
    )
    邮箱 = models.EmailField(
        "联系邮箱", max_length=80, blank=True, default="",
        help_text="退了或过了想通知一声。只有站长在后台能看到",
    )
    状态 = models.CharField("状态", max_length=4, choices=状态选项, default="待审")

    投递时间 = models.DateTimeField("投递时间", auto_now_add=True)
    审核时间 = models.DateTimeField("审核时间", null=True, blank=True)
    审核人 = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="审核过的友链申请", verbose_name="审核人",
    )
    退回理由 = models.CharField("退回理由", max_length=100, blank=True, default="")

    # 通过时自动建的那条真友链。撤销通过 / 删申请时靠它找到要清的记录
    已建友链 = models.ForeignKey(
        "友链", verbose_name="通过后建的友链", blank=True, null=True,
        on_delete=models.SET_NULL, related_name="来源申请",
    )

    来源IP = models.GenericIPAddressField("来源 IP", null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "友链申请"
        ordering = ["-投递时间"]
        indexes = [
            models.Index(fields=("状态", "-投递时间"), name="友链申请_状态_时间"),
        ]

    def __str__(self):
        return "%s（%s）" % (self.站点名, self.状态)

    def 显示称呼(self):
        """后台列表里那个人叫什么。昵称留空就写「匿名访客」。"""
        return (self.昵称 or "").strip() or "匿名访客"

    def 域名(self):
        """列表里那列小字：去掉协议和末尾斜杠，一眼能看出是哪家。"""
        from urllib.parse import urlparse

        解析 = urlparse(self.地址 or "")
        return (解析.netloc + 解析.path).rstrip("/") or self.地址


# ================================================================ 用户等级
# 站长之外把用户分成两级：
#   二级（默认）：普通注册用户，能留言、点赞、签到 —— 和以前一样
#   一级（站长授权）：能看安利页里「隐藏」的收藏，能进安利管理的后台页
# 站长本人（is_staff）不受这张表限制，永远全都能看。
#
# 为什么单独一张表而不是给 User 加字段 / 用 Django 的 Group：
#   · 不动 auth_user 表结构，Django 升级、换认证后端都不受影响
#   · 授权要记「谁授的、什么时候」，Group 表达不了
#   · 没建记录的用户一律按二级处理，老用户零迁移
用户等级选项 = [(1, "一级用户（站长授权）"), (2, "二级用户（普通）")]


class 用户等级(models.Model):
    """一个用户的等级记录。只有站长在后台点「授权」才会建这张表的行。"""

    用户 = models.OneToOneField(
        User, verbose_name="账号", on_delete=models.CASCADE, related_name="等级记录",
    )
    等级 = models.PositiveSmallIntegerField("等级", choices=用户等级选项, default=2)
    授权人 = models.ForeignKey(
        User, verbose_name="谁授的权", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="授权记录集",
    )
    备注 = models.CharField("备注", max_length=120, blank=True, default="",
                            help_text="只给站长自己看，比如：现实里的朋友")
    授权时间 = models.DateTimeField("授权时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "用户等级"
        ordering = ["等级", "-授权时间"]

    def __str__(self):
        return "%s（%s级）" % (self.用户.username, self.等级)


def 取用户等级(用户):
    """这个人算几级。站长永远按 0（最高）算；没登录 / 没记录都是 2。

    返回 0 / 1 / 2，数字越小权限越大 —— 判断「能不能看隐藏收藏」
    就写成 取用户等级(人) <= 1，以后要加三级四级也不用改判断式。
    """
    if not 用户 or not 用户.is_authenticated:
        return 2
    if 用户.is_staff:
        return 0
    记录 = getattr(用户, "等级记录", None)
    if 记录 is None:
        try:
            记录 = 用户等级.objects.filter(用户=用户).first()
        except Exception:
            return 2
    return 记录.等级 if 记录 else 2


def 能看隐藏收藏(用户):
    return 取用户等级(用户) <= 1


class 留言(models.Model):
    """文章底下的留言。默认要审核：个人站点不做反垃圾会被灌爆。

    登录后再留言，会把账号记在「作者」上：站点主人（staff）留的言直接算通过，
    不用自己审自己；昵称也默认取账号名，省得每次手打。
    """

    文章 = models.ForeignKey(
        文章, verbose_name="文章", on_delete=models.CASCADE, related_name="留言集"
    )
    作者 = models.ForeignKey(
        User, verbose_name="账号", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="留言集", help_text="登录后留言才有；匿名留言为空",
    )
    昵称 = models.CharField("昵称", max_length=40)
    邮箱 = models.EmailField("邮箱", blank=True, default="")
    内容 = models.TextField("内容", max_length=2000)
    已通过 = models.BooleanField("已通过审核", default=False)
    创建时间 = models.DateTimeField("时间", auto_now_add=True)
    来源IP = models.GenericIPAddressField("来源IP", null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "留言"
        ordering = ["创建时间"]

    def __str__(self):
        return "%s 在《%s》" % (self.昵称, self.文章.标题)


class 点赞(models.Model):
    """一个人对一篇文章只能赞一次；再点就是取消（直接删掉这行）。

    为什么按账号而不是按 IP / cookie：数字要可信。这个站是个人博客，
    登录过的朋友点一下赞就够了，刷出来的数字没意义。
    """

    文章 = models.ForeignKey(
        文章, verbose_name="文章", on_delete=models.CASCADE, related_name="点赞集"
    )
    用户 = models.ForeignKey(User, verbose_name="账号", on_delete=models.CASCADE, related_name="点赞集")
    时间 = models.DateTimeField("时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "点赞"
        ordering = ["-时间"]
        # 数据库层面挡住重复：并发连点也只会有这一行
        constraints = [
            models.UniqueConstraint(fields=["文章", "用户"], name="一人一篇只赞一次"),
        ]

    def __str__(self):
        return "%s 赞了《%s》" % (self.用户.username, self.文章.标题)


# ================================================================ 附件权限 / 签到
# 附件本来是「谁猜到地址谁就能下」。有些文件确实是要给人下的（壁纸、工具、文档），
# 有些是自己的东西（笔记、备份、私人照片）。所以每个文件单独定一个门槛，
# 而不是把整个目录锁死。
附件公开级别 = [
    ("公开", "谁都能下（公开分享）"),
    ("登录", "登录后才能下"),
    ("签到", "累计签到满 N 天才能下"),
    ("仅自己", "只有站长能下"),
]


class 附件权限(models.Model):
    """一个上传文件的门槛。没建记录的文件按「公开」处理（老文件不受影响）。

    为什么按「路径」认而不是外键到某个上传记录：
        附件是直接落盘的文件，本来没有数据库记录。用相对路径当主键，
        既对得上磁盘，又不用为每个文件多存一份元数据。
        代价是文件改名后要同步改这里 —— 但目前没有改名入口，先不做。
    """

    路径 = models.CharField(
        "相对路径", max_length=300, unique=True,
        help_text="相对 上传/ 的路径，例如 附件/工具.zip",
    )
    级别 = models.CharField("门槛", max_length=10, choices=附件公开级别, default="公开")
    需要签到天数 = models.PositiveIntegerField(
        "需要签到几天", default=7,
        help_text="只有门槛选「签到」时才算。累计签到，断签不清零。",
    )
    说明 = models.CharField(
        "免费说明", max_length=200, blank=True, default="",
        help_text="显示在下载页上的一句话，比如：这是我自己写的工具，随便用。",
    )
    创建时间 = models.DateTimeField("时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "附件权限"
        ordering = ["-创建时间"]

    def __str__(self):
        return "%s（%s）" % (self.路径, self.级别)

    def 能下吗(self, 用户, 签到天数=0):
        """这个用户能不能下。返回 (行不行, 为什么不行)。"""
        if self.级别 == "公开":
            return True, ""
        if not 用户 or not 用户.is_authenticated:
            return False, "这个文件要登录后才能下载。"
        if 用户.is_staff:
            return True, ""      # 站长不受限
        if self.级别 == "登录":
            return True, ""
        if self.级别 == "仅自己":
            return False, "这个文件只有站长能下。"
        if 签到天数 >= self.需要签到天数:
            return True, ""
        还差 = self.需要签到天数 - 签到天数
        return False, "还要再签到 %d 天才能下载（已签 %d 天）。" % (还差, 签到天数)


class 签到(models.Model):
    """一个人一天记一次。同一天重复签到只算一次（靠唯一约束）。

    为什么不记「连续签到」：服务器重启、某天忘了点，连续天数就归零，
    对下载门槛来说太苛刻也太容易出错。累计天数够用，而且好解释。
    """

    用户 = models.ForeignKey(User, verbose_name="账号", on_delete=models.CASCADE, related_name="签到集")
    日期 = models.DateField("日期", default=date.today)

    class Meta:
        verbose_name = verbose_name_plural = "签到"
        ordering = ["-日期"]
        constraints = [
            models.UniqueConstraint(fields=["用户", "日期"], name="一人一天只签一次"),
        ]

    def __str__(self):
        return "%s %s" % (self.用户.username, self.日期)


def 签到天数(用户):
    """这个人累计签到多少天。没登录就是 0。"""
    if not 用户 or not 用户.is_authenticated:
        return 0
    return 签到.objects.filter(用户=用户).count()


# ================================================================ 滑雪手账排行榜
class 滑雪成绩(models.Model):
    """「折折的滑雪手账」的一局成绩。一个人可以有很多局。

    为什么要逐局记、而不是只在 用户 表上存一个最高分：
        排行榜要做「我的第几名 / 比上次快了没有 / 最近谁又超过了谁」，
        只留一个最高分的话，这些全算不出来；旧纪录被谁哪天破的也无从追。
        局数在个人站这个量级（几百人、几天几百分）完全放得下。

    按 最高分 排就算「排名」，同一局分数并列时先到先得（用时更短）。

    为什么 成绩 存一份「分数 = 距离 + 奖励」而不是分开存：
        游戏里的 分数() 就是这两项相加（见 静态 里那份 HTML），
        拆两栏只在想统计「空翻贡献了多少分」时才有用，现在用不上。
    """

    用户 = models.ForeignKey(User, verbose_name="账号", on_delete=models.CASCADE,
                             related_name="滑雪成绩集")
    分数 = models.PositiveIntegerField("得分", db_index=True)
    距离 = models.PositiveIntegerField("距离（米）", default=0)
    贴纸 = models.PositiveIntegerField("贴纸张数", default=0)
    最佳空翻 = models.PositiveSmallIntegerField("最佳空翻", default=0)
    页码 = models.PositiveSmallIntegerField("滑到第几页", default=1)
    提交时间 = models.DateTimeField("提交时间", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = verbose_name_plural = "滑雪成绩"
        ordering = ["-分数", "提交时间"]
        # 排行榜就是「按分数倒序取前 N」，这条索引让查询直接走索引，不用排序整个表
        indexes = [models.Index(fields=["-分数", "提交时间"], name="滑雪排行_分数时间")]

    def __str__(self):
        return "%s %d 分" % (self.用户.username, self.分数)


# ================================================================ 音乐台 / 放映室
# 只允许这些后缀：别让 .svg/.html 之类能执行脚本的东西混进来（和正文媒体内嵌同一套白名单）
音频后缀 = {".mp3", ".ogg", ".wav", ".m4a", ".flac", ".aac"}
视频后缀 = {".mp4", ".webm", ".ogv", ".mov", ".m4v"}


def _后缀(文件):
    import os

    return os.path.splitext(getattr(文件, "name", "") or "")[1].lower()


# 心情和片单原来是自由文本框，后台列表没法按它归类 —— 419 首歌全是「—」，
# 想「只听深夜的」只能在输入框里手打，打错一个字就归错类。
# 改成固定几个选项：后台可以一键筛，新建时也不用凭空想词。
#
# 为什么用 choices 而数据库列不变：
#   choices 只是给表单和后台一个下拉，底层仍是 CharField，**不需要改表结构**，
#   只是 makemigrations 会记一条 AlterField。老数据里不在选项中的值不会被删，
#   后台列表另有「没归类」一栏把它们捞出来，方便手动改。
心情选项 = [
    ("", "— 没归类 —"),
    ("深夜", "深夜"),
    ("下雨天", "下雨天"),
    ("想哭", "想哭"),
    ("开心", "开心"),
    ("安静", "安静"),
    ("睡前", "睡前"),
    ("发呆", "发呆"),
    ("热血", "热血"),
    ("想你", "想你"),
]

片单选项 = [
    ("", "— 没归类 —"),
    ("番剧", "番剧"),
    ("电影", "电影"),
    ("MV", "MV"),
    ("学习", "学习"),
    ("闭眼聆听", "闭眼聆听"),
    ("纪录片", "纪录片"),
    ("杂谈", "杂谈"),
]


class 歌曲(models.Model):
    """「emo时间」音乐台里的一首歌。网易云 ID 和本地音频二选一（都填时优先放本地的）。"""

    歌名 = models.CharField("歌名", max_length=120)
    歌手 = models.CharField("歌手", max_length=120, blank=True, default="")
    网易云编号 = models.CharField(
        "网易云歌曲 ID", max_length=20, blank=True, default="",
        help_text="网易云网页版歌曲地址里 id= 后面那串数字，比如 2136278792",
    )
    音频 = models.FileField(
        "本地音频", upload_to="音乐/", blank=True, null=True,
        help_text="mp3 / ogg / m4a / flac / wav / aac",
    )
    封面 = models.ImageField("唱片封面", upload_to="音乐封面/", blank=True, null=True)
    封面外链 = models.URLField(
        "封面外链", max_length=400, blank=True, default="",
        help_text="官方封面直链（网易云 picUrl）。填了它就不用下载图片到本地；本地封面优先于外链。",
    )
    # 心情从「写死的 choices」换成外键指向 心情分组。
    # 为什么保留原来的 心情 文本列不删：
    #   前台（views / 模板 / JS）现在读的是 歌.心情 这个**字符串**，
    #   一下子全改成读外键要动十几处，风险大。所以做成「外键是主，字符串跟着同步」：
    #   save() 时自动把 心情夹.名字 写回 心情，老代码一行不用改，
    #   后台和新建时用外键（能自建分组）。见 save() 的说明。
    心情夹 = models.ForeignKey(
        "心情分组", verbose_name="心情", blank=True, null=True,
        on_delete=models.SET_NULL, related_name="歌曲们",
        help_text="后台可以自己建、改名。不选就是「没归类」",
    )
    心情 = models.CharField(
        "心情（旧文本，自动同步）", max_length=20, blank=True, default="", choices=心情选项,
        help_text="由上面的「心情」自动同步，一般不用手改",
    )
    想说的话 = models.TextField("那天想说的话", blank=True, default="")
    已上架 = models.BooleanField("放在歌单里", default=True)
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    添加时间 = models.DateTimeField("添加时间", default=timezone.now)
    时长 = models.PositiveIntegerField("时长（秒）", default=0, help_text="本地音频导入时自动填，用于列表显示和进度条")
    # 歌词原样存 LRC 文本（带 [mm:ss.xx] 时间轴）。空 = 没歌词，前台显示「纯音乐，请欣赏」
    歌词 = models.TextField("歌词（LRC）", blank=True, default="")
    歌词翻译 = models.TextField(
        "歌词翻译（LRC）", blank=True, default="",
        help_text="网易云 tlyric，时间轴和原词对齐。前台歌词卡的「对照 / 译」两档认这一栏。",
    )
    # 为什么单独一栏而不是每次请求接口现取：
    #   歌词是「一首歌一份、基本不变」的数据，现取等于每个访客每次听歌都往网易云打一次，
    #   既慢又容易被限流（实测并发十来次就 503）。导一次存下来，前台零延迟。
    歌单们 = models.ManyToManyField(
        "歌单", blank=True, related_name="歌曲们", verbose_name="属于哪些歌单",
    )

    class Meta:
        verbose_name = verbose_name_plural = "歌曲（emo时间）"
        ordering = ["排序", "-添加时间"]

    def __str__(self):
        return "%s - %s" % (self.歌名, self.歌手) if self.歌手 else self.歌名

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.网易云编号 and not self.网易云编号.isdigit():
            raise ValidationError({"网易云编号": "只填数字 ID。"})
        if self.音频 and _后缀(self.音频) not in 音频后缀:
            raise ValidationError({"音频": "只支持 " + " / ".join(sorted(音频后缀))})
        if not self.网易云编号 and not self.音频:
            raise ValidationError("网易云 ID 和本地音频至少填一个，不然唱片机没东西放。")

    def 来源(self):
        return "本地" if self.音频 else "网易云"

    def save(self, *args, **kwargs):
        """把外键 心情夹 的名字同步回 心情 这一列。

        为什么要有这一步（而不是把 心情 整个删掉）：
            心情 这一列被前台一堆地方读着（views 的筛选、emo 的队列、模板、播放器 JS）。
            改成外键以后如果不同步，前台就看不到任何心情，等于把功能弄坏了。
            同步放在 save() 里，是为了「不管从哪儿改的（后台、脚本、接口）都不会漏」。
        只更新 心情 时（update_fields 里没有 心情）就不覆盖，
        免得批量改 排序 这种操作把心情冲成空。
        """
        字段们 = kwargs.get("update_fields")
        if 字段们 is None or "心情夹" in 字段们:
            新值 = self.心情夹.名字 if self.心情夹_id else ""
            if self.心情 != 新值:
                self.心情 = 新值
                if 字段们 is not None:
                    kwargs["update_fields"] = list(字段们) + ["心情"]
        super().save(*args, **kwargs)

    def 时长显示(self):
        """4:32 这种。没时长（老数据 / 外链）就给空串，列表上不显示那条斜杠。"""
        if not self.时长:
            return ""
        return "%d:%02d" % (self.时长 // 60, self.时长 % 60)

    def 能放(self):
        """有本地音频就一定能放；只有网易云 ID 的，前台得靠外链，付费歌放不出来。

        为什么不在模板里写 `if 歌.音频`：这个判断到处要用（列表灰掉、队列跳过、
        播放器换源），写成方法省得每处重复，也免得哪天规则变了漏改。
        """
        return bool(self.音频)

    def 封面地址(self):
        """给 <img> / background-image 用的封面 URL。

        优先本地图（自己传的 / 以前提取的），没有就用官方外链。
        实测网易云 p*.music.126.net 和 B 站 i*.hdslb.com 的图片
        在浏览器里不带 Referer 也能直连（2026-11 验证过），
        所以外链可以直接给访客用，不必先下载到本地。
        外链统一 https，并给网易云图加尺寸参数省流量。
        """
        if self.封面:
            return self.封面.url
        链 = (self.封面外链 or "").strip()
        if not 链:
            return ""
        链 = 链.replace("http://", "https://", 1)
        if "music.126.net" in 链 and "?" not in 链:
            链 += "?param=600y600"
        return 链


class 歌单(models.Model):
    """一个歌单。emo时间左边那一列，点哪个切哪个。

    为什么用多对多而不是外键：一首歌本来就该能同时在「深夜」和「单曲循环」里，
    这是歌单系统的基本常识，外键会逼着用户二选一。
    """

    名字 = models.CharField("歌单名", max_length=60, unique=True)
    说明 = models.CharField("一句话说明", max_length=160, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    建单时间 = models.DateTimeField("建单时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "歌单（emo时间）"
        ordering = ["排序", "建单时间"]
        indexes = [models.Index(fields=["排序", "建单时间"])]

    def __str__(self):
        return self.名字

    def 首数(self):
        return self.歌曲们.filter(已上架=True).count()


class 心情分组(models.Model):
    """一个「心情」。emo时间的歌曲按它归类，后台能自己建、改名、排序。

    为什么从写死的 choices 改成一张表：
        原来心情是 9 个写死在 models.py 里的选项，想加「下班路上」只能改代码。
        用户要的是「像歌单一样自己建」。改成表以后，新建歌曲时下拉里就能选，
        后台也有地方增删改。

    和歌单的区别：歌单是一首歌能进好几个（多对多）；
        心情是一首歌**只归一类**，所以歌曲上用外键指过来（见 歌曲.心情夹）。
    """

    名字 = models.CharField("心情名", max_length=20, unique=True)
    说明 = models.CharField("一句话说明", max_length=120, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    建组时间 = models.DateTimeField("建组时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "心情分组（emo时间）"
        ordering = ["排序", "名字"]

    def __str__(self):
        return self.名字

    别名 = property(lambda self: self.名字)


class 片单分组(models.Model):
    """一个「片单」。视频推荐里的片子按它归类，后台能自己建。

    和 心情分组 是同一套做法，只是服务的表不同。为什么不共用一个抽象模型：
        两个表将来长歪的方向完全不一样（片单可能会加封面、加「看完打星」），
        硬抽一个父类反而互相牵制，各自写清楚更好改。
    """

    名字 = models.CharField("片单名", max_length=20, unique=True)
    说明 = models.CharField("一句话说明", max_length=120, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    建组时间 = models.DateTimeField("建组时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "片单分组（视频推荐）"
        ordering = ["排序", "名字"]

    def __str__(self):
        return self.名字

    def 部数(self):
        return self.片们.filter(已上架=True).count()


class 推荐视频(models.Model):
    """「视频推荐」放映室里的一部片子。B站 BV 号和本地视频二选一（都填时优先放本地的）。"""

    推荐指数选项 = [(数, "★" * 数) for 数 in range(1, 6)]

    标题 = models.CharField("标题", max_length=150)
    B站号 = models.CharField(
        "B站 BV 号", max_length=12, blank=True, default="",
        help_text="视频地址里 BV 开头那 12 位，比如 BV1GJ411x7h7",
    )
    视频文件 = models.FileField(
        "本地视频", upload_to="视频/", blank=True, null=True,
        help_text="mp4 / webm / ogv / mov / m4v",
    )

    # ---------------------------------------------------------------- 外站播放（2026-11-25）
    # 用户要「跟 B 站用法一样用它的平台播放，不用我们的宽带」。
    # 做法来源一路是 csxndz 这类资源的 m3u8 直链：
    #   · 直链交给浏览器直接拉（本站只发一个 <video src>，一个字节的视频都不经我们）
    #   · 直链不通就回落到嵌对方播放页（iframe），同样零流量
    # 所以这两栏是「资源站」的两个入口，和 B站号 / 本地视频 并列，
    # 优先级见 放哪()：本地 > 外站直链 > 外站嵌页 > B站。
    外站直链 = models.URLField(
        "外站播放直链", max_length=600, blank=True, default="",
        help_text="m3u8 / mp4 直链。填了它，前台用 <video> 直接播这个地址，"
                 "视频流量全走资源站，不经我们",
    )
    外站嵌页 = models.URLField(
        "外站播放页（回落用）", max_length=600, blank=True, default="",
        help_text="直链放不了时改嵌这一页（iframe）。也是零流量",
    )
    集号 = models.CharField(
        "集号", max_length=20, blank=True, default="",
        help_text="比如「S01E02」「第02集」。同一部剧的各集用这个区分，排序时按它排",
    )
    # 可见性（2026-11-25）：和文章那套一致，但这张表只有「谁能看」的诉求，
    # 不需要草稿态 —— 已上架 就是发布开关。
    可见范围 = models.CharField(
        "谁能看", max_length=10, default="公开",
        choices=[
            ("公开", "公开 —— 所有人都能看"),
            ("一级", "只给站长和一级用户看"),
            ("仅自己", "仅自己可看"),
        ],
        help_text="选「只给站长和一级用户」时，前台列表和详情都只对这两类身份显示",
    )

    封面 = models.ImageField("封面", upload_to="视频封面/", blank=True, null=True)
    封面外链 = models.URLField(
        "封面外链", max_length=400, blank=True, default="",
        help_text="官方封面直链（B 站 pic）。填了它就不用下载图片到本地；本地封面优先于外链。",
    )
    # 出处：B 站的片子要写清是谁做的、原页在哪。
    # 为什么单独两栏而不是从 BV 号临时拼：作者名得显示出来（BV 号人看不懂），
    # 而「点一下去原页」需要一个能点的链接；以后换平台（比如搬运自 YouTube）
    # 也只改这两栏，不用动模板。
    作者 = models.CharField(
        "作者 / UP 主", max_length=60, blank=True, default="",
        help_text="片子的作者。B 站的填 UP 主名字，比如：阿猪的人生公式",
    )
    原页 = models.URLField(
        "原页面地址", max_length=300, blank=True, default="",
        help_text="点出处跳到的地方。B 站填 https://www.bilibili.com/video/BVxxxx，留空会按 BV 号自动补",
    )
    片单夹 = models.ForeignKey(
        "片单分组", verbose_name="片单", blank=True, null=True,
        on_delete=models.SET_NULL, related_name="片们",
        help_text="后台可以自己建、改名。不选就是「没归类」",
    )
    片单 = models.CharField(
        "片单（旧文本，自动同步）", max_length=20, blank=True, default="", choices=片单选项,
        help_text="由上面的「片单」自动同步，一般不用手改",
    )
    一句话 = models.CharField(
        "一句话推荐", max_length=120, blank=True, default="",
        help_text="卡片和电影票上显示的那一句，短一点。比如：看完第一集就知道，这是今年最温柔的番。",
    )
    推荐语 = models.TextField(
        "我的感慨 / 推荐理由", blank=True, default="",
        help_text="长一点的想法：为什么推荐、看到哪句被戳到了、适合什么时候看。可以分几段。",
    )
    推荐指数 = models.PositiveSmallIntegerField("推荐指数", choices=推荐指数选项, default=4)
    片长 = models.CharField("片长", max_length=20, blank=True, default="", help_text="随便写，比如 1 小时 32 分")
    # 精确时长（秒）。为什么单独一栏、不解析上面的「片长」文本：
    #   「随机播放」要像看电视那样从片子的任意位置开始，得知道总秒数才能抽点；
    #   而 片长 是人写的自由文本（「1 小时 32 分」「约 90 分钟」「S1E3」），
    #   硬去正则解析，遇到写得不规范的就抽到片子外面去了。
    #   所以单独存一个准数：本地视频上传时自动读，B 站片子在后台手填。
    # 0 = 不知道，随机播放时那种片子就从开头放（不瞎猜）。
    时长秒 = models.PositiveIntegerField(
        "精确时长（秒）", default=0,
        help_text="整数秒。本地视频上传时自动读取；B 站片子可手填。0 = 不知道，随机播放时从头开始",
    )
    已上架 = models.BooleanField("放在片单里", default=True)
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    添加时间 = models.DateTimeField("添加时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "推荐视频"
        ordering = ["排序", "-添加时间"]

    def __str__(self):
        return self.标题

    def clean(self):
        import re

        from django.core.exceptions import ValidationError

        if self.B站号 and not re.fullmatch(r"BV[0-9A-Za-z]{10}", self.B站号):
            raise ValidationError({"B站号": "BV 号是 BV 开头的 12 位，比如 BV1GJ411x7h7。"})
        if self.视频文件 and _后缀(self.视频文件) not in 视频后缀:
            raise ValidationError({"视频文件": "只支持 " + " / ".join(sorted(视频后缀))})
        # 四种来源有一个就行（2026-11-25 加了外站两栏）
        if not (self.B站号 or self.视频文件 or self.外站直链 or self.外站嵌页):
            raise ValidationError(
                "四个里至少填一个：B站 BV 号、本地视频、外站播放直链、外站播放页。"
            )

    def 来源(self):
        """给人看的来源名，顺带决定前台用哪条播放路径。"""
        if self.视频文件:
            return "本地"
        if self.外站直链 or self.外站嵌页:
            return "外站"
        return "B站"

    def 放哪(self):
        """前台该用哪种方式放。返回 (方式, 地址)。

        方式是下面四个之一，优先级从高到低：
            本地   —— 我们自己的文件（<video src=本站地址>）
            直链   —— 外站 m3u8/mp4，浏览器直接拉（<video src=外站地址>）
            嵌页   —— 外站播放页塞进 iframe
            B站    —— B 站那套（高清代理 / 官方 iframe）
        为什么本地优先：自己传的片最可靠，不会因为外站失效而黑屏。
        为什么直链优先于嵌页：直链能控制播放器外观、能配合「随机从第 N 秒开始」，
        嵌页做不到这两点。所以两个都填时先试直链，由前端在失败时回落。
        """
        if self.视频文件:
            return "本地", self.视频文件.url
        if self.外站直链:
            return "直链", self.外站直链
        if self.外站嵌页:
            return "嵌页", self.外站嵌页
        return "B站", self.B站号

    def 外站兜底(self):
        """直链放不出来时改用的那个地址（没有就空串）。"""
        return "" if self.视频文件 else (self.外站嵌页 or "")

    def 能看吗(self, 用户=None):
        """这个用户能不能看这部。规则和 文章.能看吗 一致，少了草稿那一档
        （这张表的「发布」就是 已上架）。"""
        if 用户 is not None and 用户.is_authenticated and 用户.is_staff:
            return True
        范围 = self.可见范围 or "公开"
        if 范围 == "公开":
            return True
        if 用户 is None or not 用户.is_authenticated:
            return False
        if 范围 == "一级":
            from .models import 取用户等级

            try:
                return 取用户等级(用户) <= 1
            except Exception:
                return False
        return False   # 仅自己：这张表没有作者概念，只有站长（上面已放行）

    @classmethod
    def 给人看的(cls, 查询集=None, 用户=None):
        """筛出这个人能看的片子。口径和 能看吗 保持一致。"""
        from django.db.models import Q

        if 查询集 is None:
            查询集 = cls.objects.all()
        公开段 = Q(可见范围="公开") | Q(可见范围="")

        if 用户 is not None and 用户.is_authenticated and 用户.is_staff:
            return 查询集   # 站长全看
        if 用户 is None or not 用户.is_authenticated:
            return 查询集.filter(公开段)

        from .models import 取用户等级

        try:
            是_一级 = 取用户等级(用户) <= 1
        except Exception:
            是_一级 = False
        if 是_一级:
            return 查询集.filter(公开段 | Q(可见范围="一级"))
        return 查询集.filter(公开段)

    def 封面地址(self):
        """给 <img> / background-image 用的封面 URL。本地优先，其次官方外链。
        理由同 歌曲.封面地址()：B 站 i*.hdslb.com 的图不带 Referer 也能直连。"""
        if self.封面:
            return self.封面.url
        链 = (self.封面外链 or "").strip()
        return 链.replace("http://", "https://", 1) if 链 else ""

    def save(self, *args, **kwargs):
        """把外键 片单夹 的名字同步回 片单 这一列。理由同 歌曲.save()。"""
        字段们 = kwargs.get("update_fields")
        if 字段们 is None or "片单夹" in 字段们:
            新值 = self.片单夹.名字 if self.片单夹_id else ""
            if self.片单 != 新值:
                self.片单 = 新值
                if 字段们 is not None:
                    kwargs["update_fields"] = list(字段们) + ["片单"]
        super().save(*args, **kwargs)

    def 原页址(self):
        """点「出处」跳去的地方。

        优先用填好的 原页；没填又知道 BV 号，就按 B 站的地址规则补一个 ——
        这样导入的片子不用一条条手填也能点。本地片没有原页，返回空串。
        """
        if self.原页:
            return self.原页
        if self.B站号:
            return "https://www.bilibili.com/video/" + self.B站号
        return ""

    def 作者显示(self):
        """展示用的作者名。没填就按来源给个说法，别让页面上出现空的一块。"""
        if self.作者:
            return self.作者
        return "" if self.视频文件 else "B站原片"

    def 出处说明(self):
        """一行能读懂的出处，比如「B站 · 阿猪的人生公式」。"""
        谁 = self.作者显示()
        站 = "本地上传" if self.视频文件 else "B站"
        return (站 + " · " + 谁) if 谁 else 站

    def 短推荐(self):
        """卡片和电影票上用的那一句：优先「一句话」，没填就从感慨里抠开头。"""
        if self.一句话:
            return self.一句话
        if not self.推荐语:
            return ""
        一段 = self.推荐语.strip().split("\n")[0]
        return 一段 if len(一段) <= 120 else 一段[:118] + "…"

    def 感慨段落们(self):
        """「我的感慨」按空行拆成段落，模板里好排。"""
        import re

        if not self.推荐语:
            return []
        return [段.strip() for 段 in re.split(r"\n\s*\n", self.推荐语.strip()) if 段.strip()]


class 片外分类(models.Model):
    """片外收藏的独立分类，不与站内视频片单混用。"""

    名字 = models.CharField("分类名", max_length=40, unique=True)
    说明 = models.CharField("一句话说明", max_length=160, blank=True, default="")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    添加时间 = models.DateTimeField("添加时间", default=timezone.now)

    class Meta:
        verbose_name = verbose_name_plural = "片外收藏分类"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名字

    def 收藏数(self):
        return self.收藏们.filter(已上架=True).count()


class 片外收藏(models.Model):
    """只链接到原页面观看的推荐；不进入本站视频播放器和排片。"""

    标题 = models.CharField("标题", max_length=200)
    简介 = models.TextField("推荐语", blank=True, default="")
    原页面地址 = models.URLField("原页面地址", max_length=500)
    封面 = models.ImageField("封面", upload_to="片外收藏/", blank=True, null=True)
    封面外链 = models.URLField("封面外链", max_length=500, blank=True, default="")
    分类 = models.ForeignKey(
        片外分类, verbose_name="分类", blank=True, null=True,
        on_delete=models.SET_NULL, related_name="收藏们",
    )
    已上架 = models.BooleanField("放在片外收藏里", default=True)
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    添加时间 = models.DateTimeField("添加时间", default=timezone.now)
    修改时间 = models.DateTimeField("修改时间", auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "片外收藏"
        ordering = ["排序", "-添加时间"]
        indexes = [models.Index(fields=["已上架", "排序"], name="片外收藏_上架_排序_idx")]

    def __str__(self):
        return self.标题

    def 封面地址(self):
        if self.封面:
            return self.封面.url
        链 = (self.封面外链 or "").strip()
        return 链.replace("http://", "https://", 1) if 链 else ""


# ================================================================ 网站空间：装进袋子的记录
class 空间安装(models.Model):
    """谁把哪个应用装进了自己的袋子。

    为什么要存数据库，而不是像以前只丢在 localStorage 里：
        localStorage 只认「这台设备的这个浏览器」—— 清一次缓存、换个浏览器、
        换台电脑，装过的东西就全没了。用户点是「装进袋子」，心里想的是「我装了这个」，
        换台机器还在，才和这个词相称。

    为什么同时保留 localStorage：
        没登录的访客也能玩。登录了就把本地的合并进来（前端在登录后的第一次
        GET 里比对，把本地多出来的 POST 上来）。所以这里只存「登录用户」的。

    存的是「应用键」而不是外键：
        应用定义在 空间应用 表里，但这里只存键字符串 —— 下架、删应用
        都不牵连安装记录，重新上架时老用户装过的自动回来。
    """

    用户 = models.ForeignKey(User, verbose_name="账号", on_delete=models.CASCADE,
                             related_name="空间安装集")
    应用键 = models.CharField("应用键", max_length=40)
    时间 = models.DateTimeField("装上的时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "空间安装"
        ordering = ["时间"]
        # 同一个人同一个应用只记一行：并发连点也只会有这一条
        constraints = [
            models.UniqueConstraint(fields=["用户", "应用键"], name="一人装一个应用一次"),
        ]

    def __str__(self):
        return "%s 装了 %s" % (self.用户.username, self.应用键)


# ================================================================ 网站空间：应用本身（商店货架）
class 空间应用(models.Model):
    """商店里的一个应用。以前是 views.py 里写死的 空间应用表（Python 列表），
    现在搬进数据库 —— 后台就能上架 / 下架 / 改说明，不用改代码不用重启。

    「空间安装」存的还是 应用键 字符串，跟这张表松耦合：
        键创建后不许改（改了老用户装过的记录就对不上了）；
        下架不删安装记录 —— 重新上架，装过的人袋里那张纸自动回来。

    三种类型：
        静态   —— 纯前端。文件要么在 静态/ 下（老应用，路径=登记），
                  要么后台传 zip/HTML 解压进 上传/空间应用/<键>/（路径=包）。
                  浏览器 iframe 里直接跑，不需要任何进程。
        服务   —— 要跑后端进程的（Flask/Node/...）。文件解压进 空间应用目录/<键>/，
                  由站点体系目录里的守护脚本启动，走独立端口 + 反向代理，
                  iframe 地址是公网入口 <配置.py 里的 站点公网入口>/<站名>/。
        未做   —— 占位（留言板、照片墙这种「还没做」的白纸）。
    """

    类型选项 = [("静态", "静态（前端文件）"), ("服务", "服务（要跑进程）"), ("未做", "还没做")]

    # 内置应用（2026-11-30 从 前台地址() 里那本局部字典提上来）：
    # 留言板 / 照片墙 / 聊天 不是第三方文件，是站内的真页面 —— 要读写数据库、
    # 要认人、要按 30 天清，纯前端包做不到。
    # 字典是「键 → 路由名」，两个名字目前碰巧一样，但含义不同，还是分两栏。
    # 为什么提到类上：#后台要认它们（只能下架不能删），前台要认它们（指向站内页面），
    # 两处各写一份迟早对不上。
    内置路由 = {"留言板": "留言板", "照片墙": "照片墙", "聊天": "聊天"}

    键 = models.CharField("应用键", max_length=40, unique=True,
                          help_text="唯一标识，创建后不要改：用户「已装」记录存的就是它")
    名 = models.CharField("名字", max_length=40)
    符号 = models.CharField("签上那个字", max_length=4, default="纸")
    色 = models.CharField("签的底色", max_length=9, default="#4a7fb5")
    说明 = models.CharField("商店卡片介绍", max_length=200, blank=True, default="")
    # 出处：和 推荐视频 的 作者 / 原页 同一套思路。商店里不少东西是别人的
    # （贪吃蛇之类），写清是谁做的、能点回他那儿，是版权底线。
    # 为什么两栏而不是一栏「作者（附链接）」：作者名要能显示成文字，
    # 链接要能点，一栏里塞两种东西模板里还得拆。
    作者 = models.CharField(
        "作者", max_length=60, blank=True, default="",
        help_text="这个应用是谁做的。留空就不显示这一行",
    )
    作者链接 = models.URLField(
        "作者链接", max_length=300, blank=True, default="",
        help_text="点作者名跳去的地方，如原作者主页 / 仓库。留空则只显示名字不能点",
    )
    类型 = models.CharField("类型", max_length=4, choices=类型选项, default="静态")
    自带 = models.BooleanField("自带", default=False,
                               help_text="不用装、一进空间页就有（一般只有商店说明纸）")
    大 = models.BooleanField("体量大", default=False,
                             help_text="要占满屏玩的应用，给「全屏玩」档")
    上架 = models.BooleanField("上架", default=True,
                               help_text="下架 = 商店不显示、不能再装、已装用户的纸也收走（记录保留）")
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")

    # ---- 静态：文件在哪
    来源 = models.CharField("文件来源", max_length=4, blank=True, default="",
                            choices=[("登记", "手动放静态目录"), ("包", "后台上传的包")])
    静态路径 = models.CharField("静态目录下的路径", max_length=200, blank=True, default="",
                                help_text="来源=登记时用，如 空间/贪吃蛇.html")
    入口文件 = models.CharField("包里的入口文件", max_length=200, blank=True, default="",
                                help_text="来源=包时用，如 入口.html 或 游戏/index.html")
    包版本 = models.IntegerField("包版本", default=0,
                                 help_text="每传一次包 +1，拼在地址 ?v= 后面让浏览器拿新的")

    # ---- 服务：怎么跑（交给 配置.py 的 站点体系目录 里那套守护脚本）
    服务名 = models.CharField("站点名（ASCII）", max_length=30, blank=True, default="",
                              help_text="只认字母、数字、下划线、短横线，如 my-app")
    启动方式 = models.CharField("启动方式", max_length=4, blank=True, default="",
                                choices=[("入口", "Python 入口文件"), ("命令", "任意命令")])
    入口 = models.CharField("入口文件", max_length=120, blank=True, default="",
                            help_text="如 app.py（WSGI 对象默认找 app/application）")
    命令 = models.CharField("启动命令", max_length=300, blank=True, default="",
                            help_text='如 node server.js；端口用占位符 {port}')
    对象名 = models.CharField("WSGI 对象名", max_length=40, blank=True, default="",
                              help_text="不叫 app 时才填")
    解释器 = models.CharField("解释器路径", max_length=200, blank=True, default="",
                              help_text="留空用站点同款 Python 3.15")
    本机端口 = models.IntegerField("本机端口", default=0)
    云端端口 = models.IntegerField("云端端口", default=0)
    要运行 = models.BooleanField("要运行", default=False,
                                 help_text="后台「启动/停止」改的就是它；守护脚本按它决定拉不拉起")

    建时间 = models.DateTimeField("上架时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "空间应用"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名

    def 包目录(self):
        """上传包解压后的落点（相对 MEDIA_ROOT）。"""
        from django.conf import settings

        return os.path.join(str(settings.MEDIA_ROOT), "空间应用", self.键)

    def 服务目录(self):
        """服务类应用的项目目录。"""
        from django.conf import settings

        # 服务类应用的代码目录由 配置.py 的 空间应用目录 指定
        return os.path.join(settings.空间应用目录, self.键)

    def 是内置(self):
        """站内真页面撑起来的应用（见 内置路由）。

        这类应用后台只许下架、不许删：删掉的是数据里这一行，而撑着它的
        路由、模板都还在代码里，键一没，前台 内置路由 就对不上，
        装过的人袋里那张纸也全断。下架已经能把商店里那张纸收走，
        效果对外人看是一样的，所以没必要留一个只添乱的「删」。
        """
        return self.键 in self.内置路由

    def 前台地址(self):
        """iframe 该指向哪。空串 = 还没做（前台画白纸）。

        子路径部署（/zisheng）不用在这里补前缀：settings.py 已经在进程启动时
        把前缀拼进了 MEDIA_URL / STATIC_URL（见那里的 _脚本前缀），
        这里再加一次就变成 /zisheng/zisheng/上传/…，nginx 那边 404。
        """
        from django.conf import settings
        from django.templatetags.static import static

        if not self.上架:
            return ""

        # 内置应用：指向站内页面，不走静态文件/服务那两条路。
        # 名单在类属性 内置路由 里，后台也读同一份（见 是内置）。
        if self.是内置():
            return reverse(self.内置路由[self.键])

        if self.类型 == "静态":
            if self.来源 == "包" and self.入口文件:
                return "%s空间应用/%s/%s?v=%d" % (
                    settings.MEDIA_URL, self.键, self.入口文件, self.包版本)
            if self.来源 == "登记" and self.静态路径:
                if self.键 == "桌球" and self.静态路径 == "空间/桌球.html":
                    return reverse("桌球游戏")
                return static(self.静态路径)
            return ""
        if self.类型 == "服务" and self.服务名:
            # 服务走独立站点入口（IP 域名 + 站名前缀），必须 https：
            # 博客页面是 https，iframe 里嵌 http 会被浏览器当混合内容拦掉。
            _入口 = (getattr(settings, "站点公网入口", "") or "").rstrip("/")
            if not _入口:
                return ""
            return "%s/%s/" % (_入口, self.服务名)
        return ""

    def 给前台(self):
        """视图传给模板 / 空间.js 的那份字典（字段名和老的 空间应用表 一致，
        前端不用改就能吃）。"""
        return {
            "键": self.键, "名": self.名, "符号": self.符号, "色": self.色,
            "说明": self.说明, "自带": self.自带, "大": self.大,
            "作者": self.作者显示(), "作者链接": self.作者址(),
            "地址": self.前台地址(),
        }

    def 作者显示(self):
        """卡片上那行署名。没填就空串 —— 模板里据此整行不画。"""
        return (self.作者 or "").strip()

    def 作者址(self):
        """作者链接，只放 http/https 出去。

        为什么要在这里过一遍：这栏是站长手填的，万一写成 javascript: 或者
        别的 scheme，模板里直接 href= 就把它执行了（XSS）。
        前台每张卡片都会渲染它，所以在模型这一处收口，比在模板里到处判断可靠。
        """
        from urllib.parse import urlparse

        链 = (self.作者链接 or "").strip()
        if not 链:
            return ""
        if urlparse(链).scheme not in ("http", "https"):
            return ""
        return 链


class 写作令牌(models.Model):
    """给 AI / 外部程序用的限时令牌。站长在后台点一下领一个。

    为什么不继续用 配置.py 里那个静态令牌：
        那是永不过期的钥匙。一旦泄漏出去，对方能一直以站长身份写内容，
        除非你想起来去改配置文件再重启。限时令牌把这个窗口压到可接受的长度。

    **库里只存哈希，不存令牌本身。**
        数据库备份泄漏、Django admin 被人看了一眼，都不等于令牌泄漏。
        和存密码是同一个道理（这里用 Django 自己的密码哈希器，带上盐的慢哈希）。
        代价：明文只在领取的那一刻显示一次，关掉页面就再也看不到，只能重领。

    过期时间怎么算：
        领取时定死「到期时间 = 此刻 + 站长选的时长」，之后不会因为使用而延长。
        这就是站长要的「从领的时间开始记起，时间一到作废」——
        没有续命这回事，想继续用就重新领一张。
    """

    令牌哈希 = models.CharField("令牌哈希", max_length=128, unique=True)
    领取人 = models.ForeignKey(
        User, verbose_name="领取人", on_delete=models.CASCADE,
        related_name="写作令牌们", null=True, blank=True,
    )
    时长小时 = models.PositiveSmallIntegerField("有效期（小时）", default=1)
    领取时间 = models.DateTimeField("领取时间", default=timezone.now)
    到期时间 = models.DateTimeField("到期时间", db_index=True)
    作废时间 = models.DateTimeField("作废时间", null=True, blank=True)
    备注 = models.CharField(
        "备注", max_length=200, blank=True, default="",
        help_text="留给站长自己认的，比如「那台笔记本上的 AI」。不填也行。",
    )

    class Meta:
        verbose_name = verbose_name_plural = "写作令牌"
        ordering = ["-领取时间"]
        indexes = [models.Index(fields=("到期时间",), name="写作令牌到期")]

    def __str__(self):
        return "%s（%s 小时）" % (self.领取时间.strftime("%m-%d %H:%M"), self.时长小时)

    # ------------------------------------------------------------ 状态
    def 过期了吗(self):
        return timezone.now() >= self.到期时间

    def 还有效吗(self):
        """没作废、没到期才算有效。"""
        if self.作废时间:
            return False
        return not self.过期了吗()

    def 剩余秒数(self):
        """还能用多久。已经过期就是 0（不返回负数，别让调用方减出奇怪的值）。"""
        return max(0, int((self.到期时间 - timezone.now()).total_seconds()))

    def 剩余说明(self):
        """给人看的一句话：「还剩 43 分钟」。"""
        if self.作废时间:
            return "已作废"
        if self.过期了吗():
            return "已过期"
        秒 = self.剩余秒数()
        if 秒 >= 3600:
            时 = 秒 // 3600
            分 = (秒 % 3600) // 60
            return "还剩 %d 小时 %d 分" % (时, 分) if 分 else "还剩 %d 小时" % 时
        # 秒数向上取整：刚领的 1 小时令牌显示「还剩 60 分钟」，
        # 而不是「59 分钟」—— 差一秒就显示少一分钟，看着像少给了。
        分 = (秒 + 59) // 60
        return "还剩 %d 分钟" % max(1, 分)

    # ------------------------------------------------------------ 造 / 验
    @staticmethod
    def 造一个(领取人=None, 时长小时=1, 备注=""):
        """生成一张新令牌。返回 (记录, 明文令牌)。

        明文只有这一次机会拿到 —— 之后就只剩哈希了。
        """
        import secrets

        from django.contrib.auth.hashers import make_password

        # 前缀方便肉眼认出来（和原来的 ZSMX- 一脉相承，日志/截图里一眼能看出是令牌）。
        # 后面的随机段 32 字节 ≈ 43 个 base64 字符，够硬。
        明文 = "ZSMX-" + secrets.token_urlsafe(32)

        现在 = timezone.now()
        记录 = 写作令牌.objects.create(
            令牌哈希=make_password(明文),
            领取人=领取人 if (领取人 and 领取人.is_authenticated) else None,
            时长小时=时长小时,
            领取时间=现在,
            到期时间=现在 + timedelta(hours=时长小时),
            备注=(备注 or "")[:200],
        )
        return 记录, 明文

    @staticmethod
    def 清理过期():
        """把已经到期但还没标作废的记录标上作废时间。返回改了几条。

        为什么要有这一步：过期是「时间走到那儿」算出来的，库里的 作废时间
        一直是空的。列表页要区分「过期」和「手动作废」，这里顺手把过期的
        标清楚，页面上就不用每次现算两遍。
        """
        现在 = timezone.now()
        return 写作令牌.objects.filter(
            作废时间__isnull=True, 到期时间__lte=现在
        ).update(作废时间=现在)

    @staticmethod
    def 按明文找(明文):
        """用明文令牌找出对应记录（找不到 / 不唯一都算没有）。

        为什么要遍历：Django 的密码哈希每次带的盐不同，没法用哈希值直接查。
        但有效的令牌最多几张（站长手动领的），遍历成本可以忽略。
        先按「未作废且未到期」筛，减少要算哈希的条数。
        """
        from django.contrib.auth.hashers import check_password

        明文 = (明文 or "").strip()
        if not 明文:
            return None
        现在 = timezone.now()
        候选 = 写作令牌.objects.filter(作废时间__isnull=True, 到期时间__gt=现在)
        for 记录 in 候选:
            try:
                if check_password(明文, 记录.令牌哈希):
                    return 记录
            except Exception:
                continue
        return None


class 桌球匹配闸(models.Model):
    """固定的数据库锁记录，协调所有站点进程的排队及房间操作。"""

    上次清理 = models.DateTimeField(null=True)


class 桌球房间(models.Model):
    房号 = models.UUIDField(primary_key=True, editable=False)
    版本 = models.PositiveIntegerField(default=0)
    轮次 = models.PositiveSmallIntegerField(default=1, null=True)
    球 = models.JSONField()
    分数 = models.JSONField()
    球组别 = models.JSONField(default=list)
    自由球 = models.BooleanField(default=False)
    最近一杆 = models.JSONField(null=True)
    观战状态 = models.JSONField(default=dict)
    观战更新时间 = models.DateTimeField(null=True)
    胜方 = models.PositiveSmallIntegerField(null=True)
    结束原因 = models.CharField(max_length=16, default="", blank=True)
    最后操作 = models.DateTimeField(db_index=True)


class 桌球席位(models.Model):
    账号 = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)
    房间 = models.ForeignKey(桌球房间, on_delete=models.CASCADE, null=True, related_name="席位们")
    席次 = models.PositiveSmallIntegerField(null=True)
    加入时间 = models.DateTimeField()
    在线时间 = models.DateTimeField(db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("房间", "席次"), name="桌球房间席次唯一")]
        indexes = [models.Index(fields=("房间", "加入时间"), name="桌球排队次序")]


class 桌球在线(models.Model):
    """最近进入桌球大厅的账号心跳。"""

    账号 = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True)
    在线时间 = models.DateTimeField(db_index=True)


class 桌球邀请(models.Model):
    """桌球玩家之间的定向对局邀请。"""

    发起人 = models.ForeignKey(User, on_delete=models.CASCADE, related_name="发起的桌球邀请")
    接收人 = models.ForeignKey(User, on_delete=models.CASCADE, related_name="收到的桌球邀请")
    状态 = models.CharField(max_length=8, default="待处理")
    创建时间 = models.DateTimeField(auto_now_add=True)
    更新时间 = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=("接收人", "状态", "创建时间"), name="桌球邀请接收状态"),
            models.Index(fields=("发起人", "状态", "创建时间"), name="桌球邀请发起状态"),
        ]


# ================================================================ 网站空间：留言板
class 纸条(models.Model):
    """空间「留言板」里的一张便签。

    为什么做成内置页面而不是 iframe 里塞个第三方应用：
        留言要**审核**，还得知道「谁写的」。这两件事都必须发生在服务端 ——
        纯前端应用没法可靠地做（改一改 JS 就能绕过审核直接显示）。
        所以它是站内的一页真页面，撑在空间的纸里。

    审核状态只有三档：
        待审  —— 刚提交，除了作者自己和站长谁都看不到
        通过  —— 挂在墙上，所有人都能看
        退回  —— 不显示，但**不删**。为什么不删：
                 万一是误判，站长能改回来；删了就没法申诉了。

    颜色：每张纸条固定一种纸色（暖黄 / 米白 / 浅粉 / 浅蓝 / 浅绿 …），
        在提交时随机定下来，之后不变 —— 每次刷新就换色会晃眼。
    """

    状态选项 = [
        ("待审", "待审核"),
        ("通过", "已通过"),
        ("退回", "已退回"),
    ]

    作者 = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="纸条们",
        verbose_name="作者",
    )
    # 昵称：默认用账号名，允许这次留言换个署名（不想每次都露账号）
    署名 = models.CharField("署名", max_length=20, blank=True, default="")
    内容 = models.TextField("内容", max_length=300)
    纸色 = models.CharField("纸色", max_length=16, default="暖黄")
    # 落款：像参考图那样右下角能写一句（「——某某，2024」）
    # ⚠️ 2026-11-27 起前台不再收这个字段（改成收「邮箱」了），
    #    这里留着只为保住老数据 —— 老纸条的落款还在库里，删字段会把它们一起丢掉。
    落款 = models.CharField("落款", max_length=40, blank=True, default="")
    # 邮箱（2026-11-27 加）：替掉原来的「落款」。
    #   为什么不换成「自定义时间」：用户明确说「时间不由自己定，而是提交的时间定」，
    #   所以卡片上的日期永远取 投递时间，谁也没法改。
    #   邮箱是留给站长联系留言的人用的（站长在后台审核页能看到）。
    邮箱 = models.EmailField("邮箱", max_length=80, blank=True, default="")
    状态 = models.CharField("状态", max_length=4, choices=状态选项, default="待审")

    投递时间 = models.DateTimeField("投递时间", auto_now_add=True)
    审核时间 = models.DateTimeField("审核时间", null=True, blank=True)
    审核人 = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="审核过的纸条", verbose_name="审核人",
    )
    退回理由 = models.CharField("退回理由", max_length=100, blank=True, default="")

    # 站长把一个用户设成「不让留言」时用这个（不用删账号，也不封全站）
    已隐藏 = models.BooleanField(
        "站长隐藏", default=False,
        help_text="勾上 = 这纸条不出现在墙上（不用改状态，也不删）",
    )

    class Meta:
        verbose_name = verbose_name_plural = "留言板纸条"
        ordering = ["-投递时间"]
        indexes = [
            models.Index(fields=("状态", "-投递时间"), name="纸条_状态_时间"),
            models.Index(fields=("作者", "-投递时间"), name="纸条_作者_时间"),
        ]

    def __str__(self):
        return "%s：%s" % (self.显示署名(), self.内容[:20])

    def 显示署名(self):
        """墙上显示的名字。署名留空就用账号名。"""
        return (self.署名 or "").strip() or self.作者.username

    def 能看见吗(self, 用户):
        """这张纸条该不该出现在墙上（给这次请求的用户）。"""
        if self.已隐藏:
            return False
        if self.状态 == "通过":
            return True
        # 待审 / 退回：只有作者自己和站长能看到（作者得知道自己交上去了）
        if not 用户 or not 用户.is_authenticated:
            return False
        return 用户.is_staff or self.作者_id == 用户.pk

    @classmethod
    def 墙上的(cls, 用户=None):
        """墙上该显示的那些，按时间倒序。"""
        from django.db.models import Q

        查询 = cls.objects.select_related("作者").filter(已隐藏=False)
        if 用户 and 用户.is_authenticated and (用户.is_staff or 用户.is_superuser):
            # 站长看全部（方便他直接在墙上审核），但退回的除外 ——
            # 退回到墙上是错的，那等于又挂出来了。
            return 查询.exclude(状态="退回")
        if 用户 and 用户.is_authenticated:
            return 查询.filter(Q(状态="通过") | Q(作者=用户))
        return 查询.filter(状态="通过")


# ================================================================ 网站空间：照片墙
class 照片(models.Model):
    """空间「照片墙」里的一张照片（只有站长能发）。

    为什么只有站长能发：
        照片墙是「店主自己的橱窗」，不是公用的 —— 用户明确说了「只能站长用」。
        访客能看，站长在后台能传。

    拍立得那套视觉需要三样东西，所以字段分得比较细：
        图片    —— 照片本体
        白色边框 —— 靠 CSS 画，不用存
        胶带    —— 靠 CSS 画，每张随机一个角度和颜色（存下来，别每次刷新都变）
        一句话  —— 照片下面那行手写体小字
    """

    图片 = models.ImageField("照片", upload_to="照片墙/%Y/")
    一句话 = models.CharField(
        "照片下面那行字", max_length=60, blank=True, default="",
        help_text="比如「春日午后」「旧书店一角」。留空就只显示照片",
    )
    # 分类签：生活 / 旅行 / 音乐 / 瞬间……空着就是「未分类」
    分类 = models.CharField("分类签", max_length=20, blank=True, default="")

    # ---- 贴上去的质感：提交时随机定，之后不变（每次刷新都换会很晃）
    倾斜角度 = models.FloatField("倾斜角度", default=0.0,
                              help_text="度。左右 ±4 度之间，看起来像随手贴的")
    胶带色 = models.CharField("胶带色", max_length=16, default="薄荷")

    # ---- 排版：站长想让某张照片占大格就给它加星
    拍立得 = models.BooleanField(
        "拍立得边框", default=True,
        help_text="勾上 = 白边拍立得；不勾 = 无边框直接贴",
    )
    # 框样式：用户要求「我上传图片不能选择图片框的吗，不是有超多个图片框吗」。
    # 留空 = 按上面的「拍立得」勾选自动决定（老数据都是空，行为不变）；
    # 选了具体框名（和 手账元素.框选项 同一套名字）就以它为准，
    # 「导入默认排版」时会把这张照片套进这个框。
    框 = models.CharField("框样式", max_length=12, blank=True, default="",
                        help_text="留空按「拍立得」勾选自动")
    大格 = models.BooleanField("占大格", default=False,
                             help_text="在墙上占两格宽，用来做视觉重点")
    # 站长可以手动调顺序；不填就按时间倒序
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    上传时间 = models.DateTimeField("上传时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "照片墙照片"
        ordering = ["排序", "-上传时间"]
        indexes = [models.Index(fields=("排序", "-上传时间"), name="照片_排序_时间")]

    def __str__(self):
        return self.一句话 or ("照片 %d" % self.pk)

    def 图址(self):
        return self.图片.url if self.图片 else ""


# ================================================================ 网站空间：聊天（2026-11-29）
#
# 两样东西：谁此刻在线（心跳表），和所有说过的话（消息表）。
#
# 为什么只做一张消息表、用「接收者」区分大厅和私聊：
#   大厅 = 接收者为空；私聊 = 接收者是某个人。一张表既能查大厅
#   （接收者__isnull=True），也能查两个人之间的往来
#   （(发送者=甲,接收者=乙) 或 (发送者=乙,接收者=甲)），
#   不用再建「房间」表，也不会出现「房间还在、消息没了」的半截状态。
#
# 为什么只留 30 天（用户定的：聊天信息不是永久的）：
#   聊天是即时的，旧消息留着只占地方。真正动手删的地方在视图里 ——
#   每次来拉消息顺手清一次（用缓存节流，不会每条都删）；
#   查询那一侧再按时间兜一层，就算清理没轮到，前台也看不到过期的。
聊天保留天数 = 30


class 聊天在线(models.Model):
    """谁此刻在聊天里。

    只有一行一个人：每拉一次消息就把心跳往前推，不追加记录。
    「在线」的判定是「心跳在最近几分钟内」，不写死在表里 —— 人走了
    不用谁去注销，时间一过自然就不算在线了。
    """

    账号 = models.OneToOneField(
        User, on_delete=models.CASCADE, primary_key=True, verbose_name="账号")
    心跳 = models.DateTimeField("最后活动", db_index=True)

    class Meta:
        verbose_name = verbose_name_plural = "聊天在线"

    def __str__(self):
        return self.账号.username


class 聊天消息(models.Model):
    """聊天里的一句话（可以带一张图）。

    接收者为空 = 公共大厅，登录的人都能看见；
    有接收者 = 只在这两个人之间，别人既看不到也搜不到。
    """

    发送者 = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="发出的聊天",
        verbose_name="发送者")
    接收者 = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True,
        related_name="收到的聊天", verbose_name="接收者",
        help_text="留空 = 公共大厅；选了人 = 只给他一个人看的私聊")
    内容 = models.TextField("内容", max_length=500, blank=True, default="")
    # 加急（用户 2026-11-29 定的）：发的时候勾一下，这句话就在会话里**置顶**
    # 显示，一直挂在消息流最上面，直到它自己过期或被取消。
    加急 = models.BooleanField(
        "加急", default=False,
        help_text="勾上 = 这句话在会话里置顶（用户说的「加急发送就是置顶」）")
    图片 = models.ImageField(
        "图片", upload_to="聊天/%Y%m/", blank=True, null=True,
        help_text="一条消息最多带一张图。只发图不写字也行")
    时间 = models.DateTimeField("时间", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = verbose_name_plural = "聊天消息"
        ordering = ["时间"]
        indexes = [
            models.Index(fields=("接收者", "时间"), name="聊天_接收_时间"),
            models.Index(fields=("发送者", "时间"), name="聊天_发送_时间"),
        ]

    def __str__(self):
        return "%s：%s" % (self.发送者.username, (self.内容 or "（图片）")[:20])

    def 摘要(self):
        """列表里那一行预览文字。只有图没写字时给一句「[图片]」。"""
        if self.内容:
            return self.内容
        return "[图片]" if self.图片 else ""

    def 给前台(self, 观看者):
        """这条消息交给前端的样子。

        时间由后端按站点时区算好再发：浏览器时区五花八门，
        交给前端自己格式化的话，同一个消息在不同电脑上会显示成不同钟点。
        """
        return {
            "id": self.pk,
            "谁": self.发送者.username,
            "谁id": self.发送者_id,
            "是我": bool(观看者 and 观看者.is_authenticated
                       and self.发送者_id == 观看者.pk),
            "内容": self.内容 or "",
            "图": self.图片.url if self.图片 else "",
            "加急": bool(self.加急),
            "时": self.时间.strftime("%H:%M"),
            "日": self.时间.strftime("%Y-%m-%d"),
            "摘要": self.摘要(),
        }


class 聊天存根(models.Model):
    """我把某一句收藏起来了（用户说的「存根就是收藏这句话」）。

    为什么直接指向消息、而不是存一份文字快照：
        用户要求「存根也是 30 天内消失」—— 跟消息同一条命。
        指向消息，消息被清掉时存根跟着级联删除，正好对上；
        存快照反而会让它比消息活得久。

    为什么一个人同一条只能存一次：
        按钮是「存入 / 已存」两种状态来回切的，重复插会冒出重复的存根。
    """

    用户 = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name="聊天存根", verbose_name="收藏的人")
    消息 = models.ForeignKey(聊天消息, on_delete=models.CASCADE,
                             related_name="存根们", verbose_name="被收藏的话")
    时间 = models.DateTimeField("收藏时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "聊天存根"
        ordering = ["-时间"]
        constraints = [
            models.UniqueConstraint(fields=["用户", "消息"], name="一人一条只存一次"),
        ]

    def __str__(self):
        return "%s 存了 %d" % (self.用户.username, self.消息_id)


class 聊天好友(models.Model):
    """手动加进左栏的人（「加好友」那个 ＋ 按钮）。

    为什么要有这张表：
        「大厅」和「站长」是白给的；跟我单独说过话的人会自动冒出来。
        剩下那些**还没聊过、但我想留着**的人（比如以后想找的某个账号），
        没有这张表就只能等他先开口，等于加不了好友。

    这里的「好友」不做双向确认 —— 个人站就几个人，能做到「我把他放进我的列表」
    已经够用；对方那边不用知道我加了他（跟私聊一样，他收到消息自然看见）。
    """

    用户 = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name="聊天好友们", verbose_name="我")
    对方 = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name="被加为聊天好友", verbose_name="好友")
    时间 = models.DateTimeField("加好友的时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "聊天好友"
        ordering = ["时间"]
        constraints = [
            models.UniqueConstraint(fields=["用户", "对方"], name="一人只加一次好友"),
        ]

    def __str__(self):
        return "%s ↔ %s" % (self.用户.username, self.对方.username)


class 聊天好友申请(models.Model):
    """加好友要对方点「同意」才算数（用户 2026-11-29 要求）。

    流程：
        甲点「加好友」→ 生成一条「待处理」申请
        乙在「好友」面板顶部看到它 → 点「同意」→ 双方列表里都出现对方
                                       点「拒绝」→ 状态标成拒绝，双方都不出现

    为什么保留拒绝的记录而不是直接删：
        乙拒绝之后甲要能看出「被拒了」，否则他再点一次又生成一条，来回刷。
        有记录就能提示「对方还没同意」，不会重复打扰。

    为什么要 unique(申请人, 接收人)：
        同一个人对同一个人只能有一条申请，同意/拒绝之后也可以用
        update_or_create 复用这一条，不会越攒越多。
    """

    状态选项 = [
        ("待处理", "待处理"),
        ("同意", "已同意"),
        ("拒绝", "已拒绝"),
    ]

    申请人 = models.ForeignKey(User, on_delete=models.CASCADE,
                              related_name="发出的聊天好友申请", verbose_name="申请人")
    接收人 = models.ForeignKey(User, on_delete=models.CASCADE,
                              related_name="收到的聊天好友申请", verbose_name="接收人")
    状态 = models.CharField("状态", max_length=4, choices=状态选项, default="待处理")
    时间 = models.DateTimeField("申请时间", auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "聊天好友申请"
        ordering = ["-时间"]
        constraints = [
            models.UniqueConstraint(fields=["申请人", "接收人"],
                                    name="一对人只留一条申请"),
        ]

    def __str__(self):
        return "%s 申请加 %s（%s）" % (self.申请人.username, self.接收人.username, self.状态)


class 聊天已读(models.Model):
    """每个会话我读到哪一条了（左栏「未打印」靠它算）。

    为什么记「读到第几条 id」而不是「读过的时间」：
        消息 id 是自增的，比时间稳 —— 两个人同一秒发消息、或者服务器时间
        往回跳一下，用时间判断未读就会算错，用 id 不会。

    房间：大厅写 "public"，私聊写 "u<对方账号 id>"，和前端会话键一一对应。
    """

    用户 = models.ForeignKey(User, on_delete=models.CASCADE,
                             related_name="聊天已读", verbose_name="我")
    房间 = models.CharField("会话", max_length=16)
    最后读到 = models.BigIntegerField("读到的消息 id", default=0)
    时间 = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "聊天已读"
        constraints = [
            models.UniqueConstraint(fields=["用户", "房间"], name="一人一个会话一条已读"),
        ]

    def __str__(self):
        return "%s @ %s → %d" % (self.用户.username, self.房间, self.最后读到)


# ================================================================ 手账自由排版
class 手账元素(models.Model):
    """照片墙跨页上**自己摆**的一个东西：图片、文字、胶带、便签、贴纸。

    为什么要有这张表：
        用户要求「每个图片框写字框都变成可以自己添加自己移动。
        我可以选择这个写字用什么框或者自己写下去，图片也是一样，
        还有一些装饰物比如说胶布之类的，就像一个真正的手账一样，
        可以自己在后台调整位置」。

        原来是模板里写死的 8 个照片位 + 一堆固定便签，
        位置全在 HTML 的 style 里，站长改不了。
        现在改成：跨页上的每个东西都是一条记录，位置存在库里，
        后台拖到哪儿就是哪儿。

    坐标为什么用百分比：
        跨页画布是固定 1500x900，但整张会被等比缩放到各种窗口。
        存百分比（0~100）就跟缩放无关了，换尺寸也不会跑偏。
        x/y 是左上角，宽/高是相对画布宽/高的百分比。

    一条记录 = 一个元素。缺省的 (册, 页) 上如果一条记录都没有，
    前台就继续按老的固定排版渲染 —— 这样老页面不会突然变空。
    """

    类型选项 = [
        ("图片", "图片"),
        ("文字", "文字"),
        ("胶带", "胶带"),
        ("便签", "便签"),
        ("贴纸", "贴纸"),
        ("色块", "色块（纯色方块）"),
    ]
    框选项 = [
        ("拍立得", "拍立得（白边下宽）"),
        ("拍立得窄", "拍立得（四周细白边）"),
        ("无框", "无框（直接贴）"),
        ("撕边", "撕边纸片"),
        ("圆角", "圆角照片"),
        ("圆形", "圆形照片"),
        ("双线", "细双线框"),
        ("胶卷", "胶卷（上下齿孔）"),
        ("木框", "木相框"),
        ("黑框", "黑相框（白卡纸）"),
        ("卡其衬", "牛皮纸衬底（垫在照片下）"),
        ("卡其贴", "牛皮纸衬底 + 小方贴压边"),
        ("角贴", "四角方贴（旧相册相角）"),
        ("白衬", "白底纸衬底（垫在照片下）"),
        ("邮票", "邮票（齿孔边）"),
        ("便签", "便签"),
        ("卡片", "小卡片"),
        ("手写纸", "手写纸条"),
        ("竖排", "竖排纸签"),
        ("素字", "不套框（只有字）"),
    ]

    册 = models.CharField("哪一本相册", max_length=20, blank=True, default="",
                          db_index=True,
                          help_text="留空 = 不属于任何分类的那一本")
    页 = models.IntegerField("第几页", default=1, db_index=True)

    类型 = models.CharField("类型", max_length=10, choices=类型选项, default="图片")
    图 = models.ImageField("图片", upload_to="手账/%Y/", blank=True,
                           help_text="类型是图片/贴纸时用")
    文字 = models.TextField("文字", blank=True, default="",
                            help_text="类型是文字/便签时用；支持换行")
    框 = models.CharField("框样式", max_length=16, choices=框选项, default="拍立得",
                          blank=True)
    色 = models.CharField("底色/胶带色", max_length=16, blank=True, default="",
                          help_text="留空就用默认色；胶带可写 薄荷/樱粉/杏橙/牛皮/柠檬")

    # ---- 位置与外观（百分比）
    x = models.FloatField("左", default=10.0, help_text="相对画布宽的百分比，0 是最左")
    y = models.FloatField("上", default=10.0, help_text="相对画布高的百分比，0 是最上")
    宽 = models.FloatField("宽", default=20.0, help_text="相对画布宽的百分比")
    高 = models.FloatField("高", default=25.0, help_text="相对画布高的百分比")
    旋转 = models.FloatField("旋转", default=0.0, help_text="度，正数向右倒")
    层级 = models.IntegerField("层级", default=10, help_text="数字大的盖在上面")
    # 字号 0 = 用框样式自带的字号（照片框没有字，便签/手写纸有默认字号）。
    # 之所以要能自己定：老排版里那几张纸条是 10.5px 的小字，
    # 塞进同样的框里；不单独存字号的话，一导入就撑破框。
    字号 = models.FloatField("字号", default=0.0,
                           help_text="0 = 用框的默认字号")

    排序 = models.IntegerField("排序", default=0)
    更新 = models.DateTimeField("最后改动", auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "手账元素"
        ordering = ["册", "页", "层级", "排序", "id"]
        indexes = [models.Index(fields=("册", "页"), name="手账元素_册页")]

    def __str__(self):
        return "%s 第%s页 · %s" % (self.册 or "无分类", self.页, self.类型)

    def 图址(self):
        return self.图.url if self.图 else ""


# ================================================================ 照片墙相册（分类）
class 照片相册(models.Model):
    """照片墙上的一本相册 = 一个分类名。

    为什么需要单独一张表：
        在这之前，「有哪些相册」是从 照片.分类 里去重算出来的。
        于是**空相册根本不存在** —— 你新建一个分类，只要还没往里传照片，
        前台就看不到它，编辑器里也没法切过去摆东西。
        用户原话：「还有分类呢，我不能创建分类」。
        所以单独存一张表：分类可以先生成，照片以后再往里放。

    和 照片.分类 的关系：
        照片的「分类签」还是自由文本（后台传照片时填）。
        前台列相册时把「这张表的名字」和「照片里出现过的分类」合起来去重，
        这样老的分类不会丢，新加的空分类也能立刻出现。
    """

    名 = models.CharField("相册名", max_length=20, unique=True)
    排序 = models.IntegerField("排序", default=0, help_text="数字小的排前面")
    说明 = models.CharField("一句话", max_length=60, blank=True, default="")
    创建时间 = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "照片墙相册"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名


class 排版模板(models.Model):
    """站长自己摆好的一页，存下来当模板反复用。

    用户要求（2026-11-28）：「可以把自己摆的某一页可以存储为模板」。

    为什么整页存成一段 JSON、而不是拆成一堆关联行：
        模板是一整套坐标，它和任何具体的照片、任何一页都无关 ——
        套用的时候把当前页的照片按顺序填进「图片位」就行。
        存一个 TextField，读出来直接就是前端要的结构，
        不用联表拼装；以后想给模板多存点东西（比如封面、标签）也不用改表。

    内容的结构故意和 后台视图.排版本式们 对齐，
    这样内置版式和「我自己的模板」能共用同一套套用逻辑：
        {"槽":   [ {x, y, 宽, 高, 旋转, 框} ... ],        ← 图片位，按顺序填照片
         "装饰": [ {类型, 文字, 框, 色, x, y, ...} ... ]}  ← 便签/胶带/贴纸，原样复刻
    """

    名 = models.CharField("模板名", max_length=30)
    说明 = models.CharField("说明", max_length=80, blank=True, default="")
    来源 = models.CharField("存自", max_length=40, blank=True, default="",
                          help_text="比如「生活 第 1 页」，方便认出来是哪一套")
    内容 = models.TextField("内容", default="{}")
    图片位 = models.IntegerField("图片位数", default=0,
                             help_text="这套模板有几个照片位，套用时照片不超过这个数")
    排序 = models.IntegerField("排序", default=0)
    创建时间 = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = verbose_name_plural = "手账排版模板"
        ordering = ["排序", "id"]

    def __str__(self):
        return self.名


def 照片册名们():
    """照片墙上要显示的相册名，按顺序返回。

    先放「相册表里登记过的」（这样空分类也在），
    再补上「照片里出现过、但没登记的」（老数据不会丢）。
    """
    名们 = []
    for 册 in 照片相册.objects.all():
        if 册.名 and 册.名 not in 名们:
            名们.append(册.名)
    for 名 in (照片.objects.exclude(分类="")
               .values_list("分类", flat=True).distinct()):
        if 名 and 名 not in 名们:
            名们.append(名)
    return 名们
