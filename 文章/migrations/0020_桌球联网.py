# -*- coding: utf-8 -*-
"""建立桌球房间、账号席位及跨进程互斥记录。"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def 建立匹配闸(apps, schema_editor):
    匹配闸 = apps.get_model("文章", "桌球匹配闸")
    匹配闸.objects.using(schema_editor.connection.alias).get_or_create(pk=1)


class Migration(migrations.Migration):

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('文章', '0019_上架桌球'),
    ]

    operations = [
        migrations.CreateModel(
            name='桌球匹配闸',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('上次清理', models.DateTimeField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name='桌球房间',
            fields=[
                ('房号', models.UUIDField(editable=False, primary_key=True, serialize=False)),
                ('版本', models.PositiveIntegerField(default=0)),
                ('轮次', models.PositiveSmallIntegerField(default=1, null=True)),
                ('球', models.JSONField()),
                ('分数', models.JSONField()),
                ('最近一杆', models.JSONField(null=True)),
                ('胜方', models.PositiveSmallIntegerField(null=True)),
                ('结束原因', models.CharField(blank=True, default='', max_length=16)),
                ('最后操作', models.DateTimeField(db_index=True)),
            ],
        ),
        migrations.CreateModel(
            name='桌球席位',
            fields=[
                ('账号', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True, serialize=False, to=settings.AUTH_USER_MODEL)),
                ('席次', models.PositiveSmallIntegerField(null=True)),
                ('加入时间', models.DateTimeField()),
                ('在线时间', models.DateTimeField(db_index=True)),
                ('房间', models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='席位们', to='文章.桌球房间')),
            ],
            options={
                'indexes': [models.Index(fields=['房间', '加入时间'], name='桌球排队次序')],
                'constraints': [models.UniqueConstraint(fields=('房间', '席次'), name='桌球房间席次唯一')],
            },
        ),
        migrations.RunPython(建立匹配闸, migrations.RunPython.noop),
    ]
