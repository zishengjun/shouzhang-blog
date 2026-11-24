# -*- coding: utf-8 -*-
"""增加桌球定向邀请记录。"""

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("文章", "0022_写作令牌"),
    ]

    operations = [
        migrations.CreateModel(
            name="桌球邀请",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("状态", models.CharField(default="待处理", max_length=8)),
                ("创建时间", models.DateTimeField(auto_now_add=True)),
                ("更新时间", models.DateTimeField(auto_now=True)),
                ("发起人", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="发起的桌球邀请", to=settings.AUTH_USER_MODEL)),
                ("接收人", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="收到的桌球邀请", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "indexes": [
                    models.Index(fields=["接收人", "状态", "创建时间"], name="桌球邀请接收状态"),
                    models.Index(fields=["发起人", "状态", "创建时间"], name="桌球邀请发起状态"),
                ],
            },
        ),
    ]
