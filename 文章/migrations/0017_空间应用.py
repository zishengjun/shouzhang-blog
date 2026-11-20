# -*- coding: utf-8 -*-
"""空间应用入库：把 views.py 里写死的 空间应用表 原样搬进数据库。

为什么放在迁移里：migrate 一跑数据就到位，两个实例（域名根 / IP 前缀）
共用同一个库，搬一次两边都生效，不会忘了跑第二步。
"""
from django.db import migrations, models
import django.utils.timezone


# 搬家那一刻 views.py 里的清单原样（键 / 名 / 符号 / 色 / 地址 / 说明 / 自带 / 大）。
# 「商店」那张说明纸也入库：模板现在单独画它，但库里留着这条，
# 以后想改商店的介绍文案也能在后台改。
老清单 = [
    {"键": "商店", "名": "空间商店", "符号": "店", "色": "#cf4f39",
     "地址": "", "说明": "装点小东西进来。", "自带": True},
    {"键": "贪吃蛇", "名": "贪吃蛇", "符号": "蛇", "色": "#4a7fb5",
     "地址": "空间/贪吃蛇.html", "说明": "键盘方向键玩，吃到就变长。", "自带": False},
    {"键": "几猫3A", "名": "几猫3A大作", "符号": "猫", "色": "#ffb347",
     "地址": "空间/游戏/几猫3A.html",
     "说明": "一只猫的硬核冒险。键盘 / 触屏都能玩。装进袋子时才开始下载（约 1.4 MB）。",
     "自带": False, "大": True},
    {"键": "梦夏手账", "名": "梦夏手账", "符号": "梦", "色": "#cf4f39",
     "地址": "空间/梦夏手账.html",
     "说明": "浏览器小插件。装上以后放映室的片子从 B 站直连到你电脑，1080P 不经过本站服务器。",
     "自带": False},
    {"键": "留言板", "名": "留言板", "符号": "言", "色": "#f1c96b",
     "地址": "", "说明": "想说的话写在这里。还没做完。", "自带": False},
    {"键": "照片墙", "名": "照片墙", "符号": "照", "色": "#bfe3d6",
     "地址": "", "说明": "贴一些照片。还没做完。", "自带": False},
]


def 搬进库(apps, schema_editor):
    空间应用 = apps.get_model("文章", "空间应用")
    for 序, 原 in enumerate(老清单):
        if 空间应用.objects.filter(键=原["键"]).exists():
            continue
        有地址 = bool(原["地址"])
        空间应用.objects.create(
            键=原["键"], 名=原["名"], 符号=原["符号"], 色=原["色"],
            说明=原["说明"], 自带=原.get("自带", False), 大=原.get("大", False),
            类型="静态" if 有地址 else "未做",
            来源="登记" if 有地址 else "",
            静态路径=原["地址"],
            上架=True, 排序=序,
        )


def 清空(apps, schema_editor):
    空间应用 = apps.get_model("文章", "空间应用")
    空间应用.objects.filter(键__in=[原["键"] for 原 in 老清单]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('文章', '0016_文章字数'),
    ]

    operations = [
        migrations.CreateModel(
            name='空间应用',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('键', models.CharField(help_text='唯一标识，创建后不要改：用户「已装」记录存的就是它', max_length=40, unique=True, verbose_name='应用键')),
                ('名', models.CharField(max_length=40, verbose_name='名字')),
                ('符号', models.CharField(default='纸', max_length=4, verbose_name='签上那个字')),
                ('色', models.CharField(default='#4a7fb5', max_length=9, verbose_name='签的底色')),
                ('说明', models.CharField(blank=True, default='', max_length=200, verbose_name='商店卡片介绍')),
                ('类型', models.CharField(choices=[('静态', '静态（前端文件）'), ('服务', '服务（要跑进程）'), ('未做', '还没做')], default='静态', max_length=4, verbose_name='类型')),
                ('自带', models.BooleanField(default=False, help_text='不用装、一进空间页就有（一般只有商店说明纸）', verbose_name='自带')),
                ('大', models.BooleanField(default=False, help_text='要占满屏玩的应用，给「全屏玩」档', verbose_name='体量大')),
                ('上架', models.BooleanField(default=True, help_text='下架 = 商店不显示、不能再装、已装用户的纸也收走（记录保留）', verbose_name='上架')),
                ('排序', models.IntegerField(default=0, help_text='数字小的排前面', verbose_name='排序')),
                ('来源', models.CharField(blank=True, choices=[('登记', '手动放静态目录'), ('包', '后台上传的包')], default='', max_length=4, verbose_name='文件来源')),
                ('静态路径', models.CharField(blank=True, default='', help_text='来源=登记时用，如 空间/贪吃蛇.html', max_length=200, verbose_name='静态目录下的路径')),
                ('入口文件', models.CharField(blank=True, default='', help_text='来源=包时用，如 入口.html 或 游戏/index.html', max_length=200, verbose_name='包里的入口文件')),
                ('包版本', models.IntegerField(default=0, help_text='每传一次包 +1，拼在地址 ?v= 后面让浏览器拿新的', verbose_name='包版本')),
                ('服务名', models.CharField(blank=True, default='', help_text='frp-blog 体系只认字母数字下划线短横线，如 kongjian-liuyan', max_length=30, verbose_name='站点名（ASCII）')),
                ('启动方式', models.CharField(blank=True, choices=[('入口', 'Python 入口文件'), ('命令', '任意命令')], default='', max_length=4, verbose_name='启动方式')),
                ('入口', models.CharField(blank=True, default='', help_text='如 app.py（WSGI 对象默认找 app/application）', max_length=120, verbose_name='入口文件')),
                ('命令', models.CharField(blank=True, default='', help_text='如 node server.js；端口用占位符 {port}', max_length=300, verbose_name='启动命令')),
                ('对象名', models.CharField(blank=True, default='', help_text='不叫 app 时才填', max_length=40, verbose_name='WSGI 对象名')),
                ('解释器', models.CharField(blank=True, default='', help_text='留空用站点同款 Python 3.15', max_length=200, verbose_name='解释器路径')),
                ('本机端口', models.IntegerField(default=0, verbose_name='本机端口')),
                ('云端端口', models.IntegerField(default=0, verbose_name='云端端口')),
                ('要运行', models.BooleanField(default=False, help_text='后台「启动/停止」改的就是它；守护脚本按它决定拉不拉起', verbose_name='要运行')),
                ('建时间', models.DateTimeField(auto_now_add=True, verbose_name='上架时间')),
            ],
            options={
                'verbose_name': '空间应用',
                'verbose_name_plural': '空间应用',
                'ordering': ['排序', 'id'],
            },
        ),
        migrations.RunPython(搬进库, 清空),
    ]