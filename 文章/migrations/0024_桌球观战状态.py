# -*- coding: utf-8 -*-
"""增加桌球对手实时观战状态字段。"""
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("文章", "0023_桌球邀请")]

    operations = [
        migrations.AddField(
            model_name="桌球房间",
            name="观战状态",
            field=models.JSONField(default=dict),
        ),
        migrations.AddField(
            model_name="桌球房间",
            name="观战更新时间",
            field=models.DateTimeField(null=True),
        ),
    ]
