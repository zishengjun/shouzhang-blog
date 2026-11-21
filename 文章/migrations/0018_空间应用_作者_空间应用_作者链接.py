# -*- coding: utf-8 -*-
"""空间应用加「作者 / 作者链接」两栏：商店卡片上署个名、能点回原作者那儿。

为什么不做成单独一张「作者表」：一个应用只有一个作者，且姓名字符串就够
（很多人没有网址）。单表 + 外键要多一次 join、多一个后台页，换不来什么。
两栏都可空，老数据不用回填，迁移是纯加列，不锁表。
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('文章', '0017_空间应用'),
    ]

    operations = [
        migrations.AddField(
            model_name='空间应用',
            name='作者',
            field=models.CharField(blank=True, default='', help_text='这个应用是谁做的。留空就不显示这一行', max_length=60, verbose_name='作者'),
        ),
        migrations.AddField(
            model_name='空间应用',
            name='作者链接',
            field=models.URLField(blank=True, default='', help_text='点作者名跳去的地方，如原作者主页 / 仓库。留空则只显示名字不能点', max_length=300, verbose_name='作者链接'),
        ),
    ]
