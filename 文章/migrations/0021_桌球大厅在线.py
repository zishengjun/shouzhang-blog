# -*- coding: utf-8 -*-
"""记录最近打开桌球大厅的账号。"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("文章", "0020_桌球联网"),
    ]

    operations = [
        migrations.AddField(
            model_name="桌球房间",
            name="球组别",
            field=models.JSONField(default=list),
        ),
        migrations.AddField(
            model_name="桌球房间",
            name="自由球",
            field=models.BooleanField(default=False),
        ),
        migrations.CreateModel(
            name="桌球在线",
            fields=[
                ("账号", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,
                                              primary_key=True, serialize=False,
                                              to=settings.AUTH_USER_MODEL)),
                ("在线时间", models.DateTimeField(db_index=True)),
            ],
        ),
    ]
