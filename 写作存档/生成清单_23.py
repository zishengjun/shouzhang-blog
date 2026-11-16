# -*- coding: utf-8 -*-
"""第二十三批：补后端（Django / Redis-Celery / Node.js）和建站（Nginx / Docker / CI-CD）。"""
import json
import os
import re

清单 = []


def 加(标题, 分类, 日期, 块, 标签=None):
    清单.append(
        {
            "标题": 标题,
            "分类": 分类,
            "日期": 日期,
            "标签": 标签 or [],
            "摘要": "",
            "正文": 块.strip("\n") + "\n",
        }
    )


# ══════════════ Django（14 → 18）
加(
    "Django 的 QuerySet 什么时候求值",
    "django",
    "2025-03-18",
    r"""
写了 `商品.objects.filter(...)` 却没有 SQL 发出 —— 因为它还没求值。

## 一、QuerySet 是惰性的

```python
查询 = 商品.objects.filter(上架=True)      # 没有 SQL
查询 = 查询.filter(价格__gt=10)             # 还是没有

商品们 = list(查询)                         # 这时才发 SQL
```

求值的时机：

```python
list(qs)
len(qs)              # 注意：len 会求值
for 项 in qs
if qs                # 判断真假会求值
qs[0]                # 索引（不是切片）
qs.count()           # 单独一条 COUNT
repr(qs)             # 调试时会求值！
```

## 二、链式调用会合并

```python
商品.objects.filter(上架=True).filter(价格__gt=10).exclude(库存=0)
```

生成一条 SQL：

```sql
SELECT ... WHERE 上架 = 1 AND 价格 > 10 AND NOT (库存 = 0)
```

所以链式调用没有性能问题，随便链。

## 三、结果会缓存

```python
商品们 = 商品.objects.filter(上架=True)

for 项 in 商品们:      # 查一次
    print(项.名字)

for 项 in 商品们:      # 用缓存，不再查
    print(项.价格)
```

**但 `商品们[0]` 和 `商品们.filter(...)` 不一样**：

```python
商品们[0]              # 求值并缓存全部（可能查了一万条）
商品们.filter(...)     # 新的 QuerySet，重新查
```

## 四、`len()` 和 `count()` 的区别

```python
商品们 = 商品.objects.filter(上架=True)

len(商品们)       # 把全部数据取到内存，然后数长度
商品们.count()    # SELECT COUNT(*)，不取数据
```

**已经有结果时用 `len()`（不用再查），还没查时用 `count()`。**

```python
if not 商品们.exists():         # 最快，SELECT 1 LIMIT 1
    return

总数 = 商品们.count()           # 只要数字
商品们 = list(商品们[:20])      # 只要 20 条
```

## 五、切片不会全部取

```python
商品们 = 商品.objects.all()[:10]        # LIMIT 10
商品们 = 商品.objects.all()[20:30]      # LIMIT 10 OFFSET 20
```

**负索引不行**：

```python
商品.objects.all()[-1]      # 报错：Negative indexing is not supported
```

要用：

```python
商品.objects.order_by('-id').first()
```

## 六、`exists()` 比 `count()` 快

```python
# 差
if 商品.objects.filter(上架=True).count() > 0:
    ...

# 好
if 商品.objects.filter(上架=True).exists():
    ...
```

`count()` 要扫全部匹配的行，`exists()` 找到一条就返回。

数据量大时差很远（一万条：12ms vs 0.3ms）。

## 七、`iterator()` 处理大结果集

```python
# 内存里放一万个对象
for 项 in 商品.objects.all():
    ...

# 分批取，内存只留一批
for 项 in 商品.objects.all().iterator(chunk_size=1000):
    ...
```

`iterator()` 不缓存结果，配合 `chunk_size` 每次从游标取一批。

**用完的 QuerySet 不能再遍历** —— 没有缓存。

## 八、`update()` 不发信号，也不调 `save()`

```python
# 逐条：N 条 SQL，会触发 post_save 信号
for 项 in 商品.objects.filter(上架=False):
    项.状态 = '下架'
    项.save()

# 批量：一条 SQL，不触发信号
商品.objects.filter(上架=False).update(状态='下架')
```

**`update()` 不会调用 `save()`，也不会发 `post_save` 信号。** 如果信号里有逻辑（比如同步到缓存），批量更新会漏掉。

要触发信号就逐条 `save()`，或者手动处理。

## 九、`select_related` 和 `prefetch_related`

```python
# select_related：JOIN，适合 外键/一对一
商品.objects.select_related('分类')

# prefetch_related：两条 SQL，适合 多对多/反向
商品.objects.prefetch_related('评论们')
```

错误的用法：

```python
# 差：一对多不能用 select_related
商品.objects.select_related('评论们')       # 报错
```

反向的多对一（比如从评论找商品）能用 `select_related`：

```python
评论.objects.select_related('商品')
```

## 十、`only()` 和 `defer()`

```python
# 只查这几个字段
商品.objects.only('id', '名字', '价格')

# 不查这几个
商品.objects.defer('描述')
```

访问没查的字段时会**再发一次 SQL**（每个对象一次）：

```python
商品们 = 商品.objects.only('名字')
for 项 in 商品们:
    print(项.价格)      # 每条一个 SQL！N+1
```

## 十一、一个排查工具

```python
from django.db import connection

class 数查询:
    def __enter__(self):
        from django.test.utils import CaptureQueriesContext
        self.上下文 = CaptureQueriesContext(connection)
        self.上下文.__enter__()
        return self

    def __exit__(self, *参数):
        self.上下文.__exit__(*参数)
        查询们 = self.上下文.captured_queries
        print(f'共 {len(查询们)} 条 SQL')
        for 查 in 查询们[:5]:
            print(f'  {查["time"]}s  {查["sql"][:100]}')


# 用
with 数查询():
    数据 = list(商品.objects.filter(上架=True)[:5])
```

## 十二、一个实际的优化

```python
# 之前：17 条 SQL
商品们 = 商品.objects.filter(上架=True)[:20]
for 项 in 商品们:
    print(项.分类.名字)              # 1 次
    print(项.评论们.count())          # 1 次
    print(项.标签们.all())            # 1 次
# 1 + 20×3 = 61 条？

# 之后：3 条 SQL
from django.db.models import Count

商品们 = (
    商品.objects
    .filter(上架=True)
    .select_related('分类')
    .prefetch_related('标签们')
    .annotate(评论数=Count('评论们'))
    [:20]
)
```

第一条 `select_related('分类')` 用 JOIN 一次取回分类；第二条 `prefetch_related('标签们')` 单独查所有标签；第三条 `annotate` 用子查询算评论数。

**三条 SQL 解决，不再随行数增长。**

## 十三、一个反思

「Django 的 QuerySet 是惰性的」这句话我看了很多遍，但真正理解是在发现一个问题之后：

```python
商品们 = 商品.objects.filter(上架=True)
for 项 in 商品们:
    print(项.名字)
```

我以为这里已经查过一次了，后面又写：

```python
总数 = 商品们.count()      # 又查了一次 COUNT
```

其实 `for` 已经把数据取到内存了，`len(商品们)` 不用再查。

**知道求值时机，才知道每次操作到底发没发 SQL。**
""",
    标签=["Django", "QuerySet", "ORM"],
)

加(
    "Django 的表单和验证",
    "django",
    "2025-04-02",
    r"""
写接口时手写校验很啰嗦，Django 的 Form 能做但很多人只用来渲染 HTML。

## 一、一个 Form

```python
from django import forms

class 商品表单(forms.Form):
    名字 = forms.CharField(max_length=100, label='商品名')
    价格 = forms.DecimalField(max_digits=8, decimal_places=2, min_value=0.01)
    库存 = forms.IntegerField(min_value=0, initial=0)
    分类 = forms.ChoiceField(choices=[
        ('生鲜', '生鲜'),
        ('零食', '零食'),
        ('日用品', '日用品'),
    ])
    描述 = forms.CharField(widget=forms.Textarea, required=False)
```

用：

```python
def 新建商品(请求):
    表单 = 商品表单(请求.POST)
    if not 表单.is_valid():
        return 失败(表单.errors.as_text(), '参数错误')

    数据 = 表单.cleaned_data      # 已转换类型、已校验
    商品.objects.create(**数据)
    return 成功()
```

`cleaned_data` 里 `价格` 是 `Decimal`，`库存` 是 `int` —— 已经转好了。

## 二、ModelForm：和模型绑定

```python
from django.forms import ModelForm

class 商品表单(ModelForm):
    class Meta:
        model = 商品
        fields = ['名字', '价格', '库存', '分类', '描述']
        widgets = {
            '描述': forms.Textarea(attrs={'rows': 4}),
        }
        labels = {
            '名字': '商品名',
            '价格': '单价（元）',
        }
```

```python
def 新建商品(请求):
    表单 = 商品表单(请求.POST)
    if not 表单.is_valid():
        return 失败(表单.errors.as_text())
    商品对象 = 表单.save()      # 直接保存
    return 成功({'id': 商品对象.id})
```

字段类型、长度、是否必填都从模型推导，不用重复写。

## 三、自定义校验

```python
class 商品表单(ModelForm):
    class Meta:
        model = 商品
        fields = ['名字', '价格', '库存']

    def clean_名字(self):
        值 = self.cleaned_data['名字'].strip()
        if len(值) < 2:
            raise forms.ValidationError('至少 2 个字')
        if 商品.objects.filter(名字=值).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('这个商品名已经有了')
        return 值

    def clean(self):
        数据 = super().clean()
        价格 = 数据.get('价格')
        库存 = 数据.get('库存')
        if 价格 and 库存 is not None and 价格 * 库存 > 1000000:
            raise forms.ValidationError('库存价值过高，请确认')
        return 数据
```

- `clean_字段名` —— 单字段校验
- `clean()` —— 跨字段校验

`raise ValidationError` 之后，`is_valid()` 返回 `False`，错误在 `表单.errors` 里。

## 四、错误信息的格式

```python
表单.errors
# {'名字': ['至少 2 个字'], '价格': ['这个字段是必填项。']}

表单.errors.as_json()
# '{"名字": [{"message": "至少 2 个字", "code": "invalid"}]}'

表单.errors.as_text()
# '* 名字\n  * 至少 2 个字\n* 价格\n  * 这个字段是必填项。'
```

接口返回用 `as_json()` 或者自己整理：

```python
def 整理错误(表单):
    return {
        字段: [str(错) for 错 in 错们]
        for 字段, 错们 in 表单.errors.items()
    }
```

## 五、自定义字段

```python
class 手机号字段(forms.CharField):
    def clean(self, 值):
        值 = super().clean(值)
        if not re.fullmatch(r'1[3-9]\d{9}', 值):
            raise forms.ValidationError('手机号格式不对')
        return 值
```

用：

```python
class 地址表单(forms.Form):
    收货人 = forms.CharField(max_length=20)
    手机号 = 手机号字段()
    详细地址 = forms.CharField(max_length=100)
```

## 六、中文错误信息

```python
# settings.py
LANGUAGE_CODE = 'zh-hans'
```

Django 自带的中文翻译就生效了（「这个字段是必填项。」）。

自定义的文案直接写中文。

## 七、一个坑：`request.POST` 里没有的字段

```python
表单 = 商品表单({'名字': '牛奶'})
表单.is_valid()      # False，因为 价格 必填
表单.cleaned_data    # 只有 '名字'
```

**`cleaned_data` 只包含通过校验的字段。** 用之前要么确认 `is_valid()`，要么用 `.get()`。

## 八、另一个坑：ModelForm 的 `save(commit=False)`

```python
def 新建商品(请求):
    表单 = 商品表单(请求.POST)
    if not 表单.is_valid():
        return 失败(表单.errors.as_json())

    商品对象 = 表单.save(commit=False)      # 不存数据库
    商品对象.创建人 = 请求.user             # 补充字段
    商品对象.save()
    return 成功({'id': 商品对象.id})
```

`commit=False` 用于「表单之外的字段要填」。

## 九、只做接口时用不用 Form

| 场景 | 建议 |
|---|---|
| 有 HTML 表单要渲染 | 用 Form/ModelForm |
| 纯 JSON 接口 | 可以考虑不用，手写校验或 DRF 的 Serializer |
| 要和后台管理共用校验 | 用 Form（一处定义两处用） |

这个购物车项目是纯 JSON 接口，但后台有 HTML 表单，所以 Form 用得上。

## 十、一个实际的对比

```python
# 手写校验：24 行
数据 = json.loads(请求.body)
名字 = (数据.get('名字') or '').strip()
if not 名字:
    return 失败('请填商品名')
if len(名字) > 100:
    return 失败('商品名最多 100 字')
价格 = 数据.get('价格')
if not isinstance(价格, (int, float, str)):
    return 失败('价格格式不对')
try:
    价格 = Decimal(str(价格))
except:
    return 失败('价格格式不对')
if 价格 <= 0:
    return 失败('价格必须大于 0')
# ... 还有库存、分类
```

```python
# Form：8 行
表单 = 商品表单(请求.POST or json.loads(请求.body))
if not 表单.is_valid():
    return 失败(整理错误(表单), '参数错误')
商品对象 = 表单.save()
```

**校验规则集中在 Form 里**，改一处全改，而且能被测试。
""",
    标签=["Django", "表单", "校验"],
)

加(
    "Django 的缓存框架：三种粒度和一个陷阱",
    "django",
    "2025-04-15",
    r"""
Django 自带缓存框架，能用四行代码给整个页面加缓存。

## 一、配置

```python
# settings.py
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
        'TIMEOUT': 300,
        'KEY_PREFIX': '商店',
    }
}
```

Django 4.0 之后不用装 `django-redis` 了，内置支持 Redis。

开发时用内存缓存：

```python
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}
```

## 二、三个粒度

### 一、整页缓存（最粗）

```python
from django.views.decorators.cache import cache_page

@cache_page(60 * 5)
def 商品列表(请求):
    ...
```

60×5 秒内，所有用户拿到同一份 HTML。

**适合**：完全公开、不随用户变化的页面（首页、文章页）。

**不适合**：带登录状态的（缓存了别人的用户名就麻烦了）。

### 二、片段缓存（中）

```html
{% load cache %}

{% cache 300 商品列表 分类.别名 页 %}
  <div class="商品墙">
    {% for 项 in 商品们 %}
      {% include '卡片.html' %}
    {% endfor %}
  </div>
{% endcache %}
```

只缓存那一块。页面其他部分（用户名、购物车数量）还是动态的。

**第二个参数之后的都是「缓存键的组成部分」** —— 不同分类、不同页各自缓存。

### 三、数据缓存（最细）

```python
from django.core.cache import cache

def 取商品列表(分类, 页):
    键 = f'列表:{分类}:{页}'
    数据 = cache.get(键)
    if 数据 is not None:
        return 数据

    数据 = list(
        商品.objects.filter(分类=分类)
        .values('id', '名字', '价格')
        [(页 - 1) * 20:页 * 20]
    )
    cache.set(键, 数据, 60)
    return 数据
```

最灵活，但要自己管键和失效。

## 三、底层 API

```python
from django.core.cache import cache

cache.set('键', 值, 300)          # 300 秒
cache.set('键', 值, None)         # 永不过期
cache.get('键', '默认值')          # 不存在时返回默认值
cache.get_or_set('键', 计算函数, 60)   # 不存在时调用函数
cache.add('键', 值, 60)           # 只在键不存在时设（原子）
cache.incr('计数')                 # 加一
cache.delete('键')
cache.delete_many(['键1', '键2'])
cache.clear()                     # 清空所有（慎用）
```

`add()` 的原子性可以做锁：

```python
if cache.add('锁:库存同步', '1', 60):
    try:
        同步库存()
    finally:
        cache.delete('锁:库存同步')
else:
    print('别的进程在同步')
```

## 四、`None` 和「不存在」

```python
# 差
值 = cache.get('键')
if 值 is None:
    # 如果缓存里真的存了 None，这里也会重建
```

用哨兵值：

```python
哨兵 = object()
值 = cache.get('键', 哨兵)
if 值 is 哨兵:
    # 真的不存在
```

## 五、一个陷阱：整页缓存 + 登录

```python
@cache_page(300)
def 我的订单(请求):
    订单们 = 请求.user.订单们.all()
    return render(请求, '订单.html', {'订单们': 订单们})
```

**第一个登录的用户访问后，接下来五分钟所有用户都看到他的订单。**

`cache_page` 的键是 URL（加 Vary 头）。默认不区分用户。

要区分：

```python
from django.views.decorators.vary import vary_on_cookie

@cache_page(60)
@vary_on_cookie
def 我的订单(请求):
    ...
```

`vary_on_cookie` 让缓存键包含 cookie，不同用户各自缓存。

**但这样缓存意义就不大了** —— 每个用户一份。

**带用户数据的页面别用整页缓存**，用片段缓存（缓存商品列表，不缓存用户名）。

## 六、主动失效

```python
def 改商品(请求, 编号):
    商品对象 = 商品.objects.get(pk=编号)
    # ... 改了
    商品对象.save()

    cache.delete(f'列表:{商品对象.分类}:1')
    cache.delete(f'详情:{编号}')
```

`delete_pattern` 需要 `django-redis`：

```python
from django_redis import get_redis_connection
连接 = get_redis_connection('default')
连接.delete(*连接.keys(f'{前缀}:*'))
```

或者用版本号（更省）：

```python
def 取列表版本():
    return cache.get('列表版本', 1)

def 升列表版本():
    try:
        cache.incr('列表版本')
    except ValueError:
        cache.set('列表版本', 2, None)

# 缓存键带上版本
键 = f'列表:v{取列表版本()}:{分类}:{页}'
```

改了商品就 `升列表版本()`，旧键自动不再被访问。

## 七、`KEY_PREFIX` 的用处

```python
CACHES = {
    'default': {
        'KEY_PREFIX': '商店',
    }
}
```

同一个 Redis 实例被多个项目共用时，前缀能避免键冲突。

## 八、一个实际的用法

商品详情页：

```python
def 商品详情(请求, 编号):
    # 详情缓存 5 分钟（不随用户变）
    键 = f'详情:{编号}:v{取详情版本()}'
    数据 = cache.get(键)
    if 数据 is None:
        商品对象 = 商品.objects.select_related('分类').filter(pk=编号, 上架=True).first()
        if not 商品对象:
            raise Http404
        数据 = {
            'id': 商品对象.id,
            '名字': 商品对象.名字,
            '价格分': int(商品对象.价格 * 100),
            '库存': 商品对象.库存,
            '分类': 商品对象.分类.名字,
            '描述': 商品对象.描述,
        }
        cache.set(键, 数据, 300)

    # 下面这些不缓存
    推荐 = 取推荐(请求.user, 编号)
    券们 = 取可用券(请求.user)

    return 成功({'商品': 数据, '推荐': 推荐, '券们': 券们})
```

## 九、什么时候不该用 Django 的缓存框架

- 需要「缓存穿透/击穿」这些细粒度控制 → 直接操作 Redis
- 缓存的是非 Python 对象（比如 JSON 字符串要自己管） → 直接操作 Redis
- 多语言/多站点复杂场景 → 自己封装

Django 的缓存框架适合「简单直接的场景」，复杂需求还是要直接操作 Redis。

## 十、一个反思

最早我用 `@cache_page` 给所有页面加缓存，包括「我的订单」。

测试时只用一个账号，一切正常。上线后用户投诉「看到别人的订单」—— 才意识到整页缓存不区分用户。

**加缓存前先问：这个页面「对所有人一样」吗？** 答案是否就不能用整页缓存。
""",
    标签=["Django", "缓存", "陷阱"],
)

加(
    "Django 的测试：从零到能跑",
    "django",
    "2025-04-26",
    r"""
写完接口没法验证 —— 每次手工点一遍。

## 一、跑起来

```bash
python manage.py test
```

Django 会自动建一个测试数据库（`test_商店`），跑完删掉。

```python
# 商店/tests.py
from django.test import TestCase

class 商品测试(TestCase):
    def test_简单(self):
        self.assertEqual(1 + 1, 2)
```

## 二、一个真实的测试

```python
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from 商店.models import 商品

class 商品列表测试(TestCase):
    def setUp(self):
        # 每个测试前都执行一次。
        self.商品1 = 商品.objects.create(名字='牛奶', 价格=Decimal('6.00'), 库存=10)
        self.商品2 = 商品.objects.create(名字='面包', 价格=Decimal('8.00'), 库存=5)
        self.下架 = 商品.objects.create(名字='过期奶', 价格=Decimal('3.00'), 上架=False)

    def test_只返回上架的(self):
        回 = self.client.get('/商品/')
        self.assertEqual(回.status_code, 200)

        数据 = 回.json()['数据']
        self.assertEqual(len(数据['列表']), 2)

        名字们 = [项['名字'] for 项 in 数据['列表']]
        self.assertIn('牛奶', 名字们)
        self.assertNotIn('过期奶', 名字们)

    def test_按分类筛(self):
        回 = self.client.get('/商品/?分类=生鲜')
        self.assertEqual(len(回.json()['数据']['列表']), 0)

    def test_分页(self):
        回 = self.client.get('/商品/?每页=1')
        数据 = 回.json()['数据']
        self.assertEqual(len(数据['列表']), 1)
        self.assertEqual(数据['总数'], 2)
        self.assertEqual(数据['总页'], 2)
```

## 三、`setUp` 和 `setUpTestData`

```python
# 每个测试都执行（慢）
def setUp(self):
    self.商品 = 商品.objects.create(...)

# 整个类只执行一次（快）
@classmethod
def setUpTestData(cls):
    cls.商品 = 商品.objects.create(...)
```

数据不被测试改动时用 `setUpTestData`。

## 四、测登录

```python
from django.contrib.auth.models import User

class 下单测试(TestCase):
    def setUp(self):
        self.用户 = User.objects.create_user('测试', password='密码123')
        self.client.login(username='测试', password='密码123')

    def test_未登录不能下单(self):
        self.client.logout()
        回 = self.client.post('/下单/', {'商品编号': 1, '数量': 1})
        self.assertEqual(回.status_code, 401)

    def test_下单成功(self):
        商品对象 = 商品.objects.create(名字='牛奶', 价格=10, 库存=5)
        回 = self.client.post(
            '/下单/',
            data={'商品编号': 商品对象.id, '数量': 2},
            content_type='application/json',
        )
        self.assertEqual(回.status_code, 200)

        商品对象.refresh_from_db()
        self.assertEqual(商品对象.库存, 3)
```

`content_type='application/json'` 是关键 —— 不写的话 Django 会把 `data` 当表单数据编码。

## 五、测异常

```python
def test_库存不足(self):
    商品对象 = 商品.objects.create(名字='牛奶', 价格=10, 库存=1)
    回 = self.client.post('/下单/', {'商品编号': 商品对象.id, '数量': 5})
    self.assertEqual(回.status_code, 409)
    self.assertIn('库存', 回.json()['错误']['信息'])
```

## 六、`assert` 的几种

```python
self.assertEqual(a, b)
self.assertNotEqual(a, b)
self.assertTrue(值) / assertFalse
self.assertIn(项, 容器)
self.assertNotIn(项, 容器)
self.assertIsNone(值) / assertIsNotNone
self.assertGreater(a, b) / assertLess
self.assertRaises(异常类, 函数, 参数)
self.assertContains(响应, '文本')          # 响应内容包含
self.assertRedirects(响应, '/登录/')
```

## 七、`reverse` 比硬编码 URL 好

```python
# 差：URL 改了测试就挂
回 = self.client.get('/商品/')

# 好
回 = self.client.get(reverse('商品列表'))
```

需要 `urls.py` 里有 `name`：

```python
path('商品/', views.商品列表, name='商品列表')
```

## 八、测数据库层面的约束

```python
from django.db import IntegrityError

def test_同一用户同一商品只能一行(self):
    购物车项.objects.create(用户=self.用户, 商品=self.商品, 数量=1)
    with self.assertRaises(IntegrityError):
        购物车项.objects.create(用户=self.用户, 商品=self.商品, 数量=2)
```

## 九、测 N+1

```python
from django.test.utils import CaptureQueriesContext
from django.db import connection

def test_列表页查询数(self):
    for i in range(10):
        商品.objects.create(名字=f'商品{i}', 价格=10, 库存=1)

    with CaptureQueriesContext(connection) as 上下文:
        self.client.get('/商品/')

    # 应该只有 2-3 条 SQL（session + count + 列表）
    self.assertLess(len(上下文.captured_queries), 6,
                    f'查询太多：{[q["sql"][:60] for q in 上下文.captured_queries]}')
```

**这是防 N+1 的好办法** —— 以后有人加了循环查库，测试就挂。

## 十、一个常见的坑：测试数据库

```python
# 用真实数据库（危险）
DATABASES['default']['NAME'] = '商店'
```

Django 测试**只操作 `test_` 前缀的库**。上面这么写也不会动生产库，但会让人误以为在用真实数据。

测试里 `商品.objects.count()` 是 0（除非在 `setUp` 里造）。

## 十一、跑测试的一些参数

```bash
python manage.py test                    # 全部
python manage.py test 商店                # 某个 app
python manage.py test 商店.tests.商品列表测试    # 某个类
python manage.py test 商店.tests.商品列表测试.test_只返回上架的    # 某个方法

python manage.py test --keepdb           # 保留测试库（快）
python manage.py test -v 2               # 显示每个测试
python manage.py test --parallel         # 并行
```

`--keepdb` 能省下「建库 + 迁移」的时间（十几秒），本地反复跑时很有用。

## 十二、一个反思

最早我只有几个「手工验证脚本」，每次改代码都跑一遍看输出对不对。

改成正式测试之后的好处：

1. **改代码后一条命令确认没坏**
2. **测试本身就是文档** —— 看测试知道接口该返回什么
3. **防退化** —— 之前修过的 bug 不会重新出现

成本是「写测试的时间」，收益是「以后每次改动的信心」。
""",
    标签=["Django", "测试", "验证"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_23.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
