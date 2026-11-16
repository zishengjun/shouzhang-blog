# -*- coding: utf-8 -*-
'''第九批：2025-12 ~ 2026-06，项目实战 —— 把购物车从「前端 Demo」做成「能上线的系统」。

这时所有技术都有了：Vue3 + Django + MySQL + Redis + Celery + Docker + Nginx。
写的是「怎么把它们串起来」，以及串起来之后遇到的问题。
'''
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


加(
    "给前端 Demo 配后端：接口怎么设计",
    "接口联调",
    "2025-12-08",
    r'''
前端 Demo 用的是本地 JSON 文件。要变成真系统，第一步是定接口。

## 先定三件事

### 一、路径风格

```
GET    /商品/              列表（带筛选、分页）
GET    /商品/123/          详情
POST   /购物车/            加入
GET    /购物车/            查看
PATCH  /购物车/12/         改数量
DELETE /购物车/12/         删除
POST   /订单/              下单
GET    /订单/              我的订单
```

用名词复数，不用动词（不是 `/取商品`）。动作靠 HTTP 方法表达。

### 二、统一响应格式

```json
{
  "成功": true,
  "数据": { "id": 1, "名字": "牛奶" }
}
```

或者失败时：

```json
{
  "成功": false,
  "错误": { "代码": "库存不足", "信息": "牛奶只剩 2 件" }
}
```

**关键是一致** —— 前端封装一次就能处理所有接口。

### 三、分页格式

```json
{
  "成功": true,
  "数据": {
    "列表": [{ "id": 1, "名字": "牛奶" }],
    "总数": 137,
    "页": 1,
    "每页": 20,
    "总页": 7
  }
}
```

前端拿到 `总数` 就能算分页器，不用额外请求。

## Django 的实现

**models.py**

```python
from django.db import models

class 商品(models.Model):
    名字 = models.CharField(max_length=100)
    价格 = models.DecimalField(max_digits=8, decimal_places=2)
    库存 = models.IntegerField(default=0)
    分类 = models.CharField(max_length=20, default='')
    上架 = models.BooleanField(default=True)
    创建时间 = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-创建时间']


class 购物车项(models.Model):
    用户 = models.ForeignKey('auth.User', on_delete=models.CASCADE, related_name='购物车项们')
    商品 = models.ForeignKey(商品, on_delete=models.CASCADE)
    数量 = models.IntegerField(default=1)
    加入时间 = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [('用户', '商品')]     # 同一商品只一行，改数量
```

**统一响应**

```python
from decimal import Decimal
from django.http import JsonResponse

def 成功(数据=None):
    return JsonResponse({'成功': True, '数据': 数据}, json_dumps_params={'ensure_ascii': False, 'default': _转}

def 失败(信息, 代码='', 状态=400):
    return JsonResponse(
        {'成功': False, '错误': {'代码': 代码, '信息': 信息}},
        status=状态,
        json_dumps_params={'ensure_ascii': False},
    )

def _转(对象):
    if isinstance(对象, Decimal):
        return float(对象)      # Decimal 不能直接 JSON 序列化
    raise TypeError(f'不能序列化 {type(对象)}')
```

`Decimal` 必须转 —— 价格字段是 `DecimalField`，不转就报 `Object of type Decimal is not JSON serializable`。

**列表接口**

```python
from django.core.paginator import Paginator

def 商品列表(请求):
    查询 = 商品.objects.filter(上架=True)

    分类 = 请求.GET.get('分类')
    if 分类:
        查询 = 查询.filter(分类=分类)

    关键词 = 请求.GET.get('找', '').strip()
    if 关键词:
        查询 = 查询.filter(名字__icontains=关键词)

    每页 = min(int(请求.GET.get('每页', 20)), 100)     # 上限防止被人拉爆
    分页 = Paginator(查询, 每页)
    页 = 分页.get_page(请求.GET.get('页'))

    return 成功({
        '列表': [
            {'id': 项.id, '名字': 项.名字, '价格': float(项.价格), '库存': 项.库存, '分类': 项.分类}
            for 项 in 页
        ],
        '总数': 分页.count,
        '页': 页.number,
        '每页': 每页,
        '总页': 分页.num_pages,
    })
```

**详情接口**

```python
def 商品详情(请求, 编号):
    商品对象 = 商品.objects.filter(pk=编号, 上架=True).first()
    if not 商品对象:
        return 失败('没有这个商品', '不存在', 404)

    return 成功({
        'id': 商品对象.id,
        '名字': 商品对象.名字,
        '价格': float(商品对象.价格),
        '库存': 商品对象.库存,
        '分类': 商品对象.分类,
    })
```

**购物车接口**

```python
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_http_methods
import json

@login_required
@require_http_methods(['GET', 'POST'])
def 购物车(请求):
    if 请求.method == 'POST':
        数据 = json.loads(请求.body)
        商品编号 = 数据.get('商品编号')
        数量 = int(数据.get('数量', 1))

        if 数量 < 1 or 数量 > 99:
            return 失败('数量必须在 1-99 之间', '参数错误')

        商品对象 = 商品.objects.filter(pk=商品编号, 上架=True).first()
        if not 商品对象:
            return 失败('没有这个商品', '不存在', 404)

        项, 新建 = 购物车项.objects.get_or_create(
            用户=请求.user, 商品=商品对象, defaults={'数量': 数量}
        )
        if not 新建:
            项.数量 = min(99, 项.数量 + 数量)
            项.save(update_fields=['数量'])

        return 成功({'项编号': 项.id, '数量': 项.数量})

    # GET
    项们 = 请求.user.购物车项们.select_related('商品').all()
    return 成功({
        '列表': [
            {
                '项编号': 项.id,
                '数量': 项.数量,
                '商品': {
                    'id': 项.商品.id,
                    '名字': 项.商品.名字,
                    '价格': float(项.商品.价格),
                    '库存': 项.商品.库存,
                },
            }
            for 项 in 项们
        ],
        '合计': float(sum(项.商品.价格 * 项.数量 for 项 in 项们)),
    })
```

## 前端对接

```js
// api/index.ts
const 基地址 = import.meta.env.VITE_接口地址 || ''

async function 请求<T>(路径: string, 选项: RequestInit = {}): Promise<T> {
  const 回 = await fetch(`${基地址}${路径}`, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', ...(选项.headers as object) },
    ...选项,
  })

  if (回.status === 401) {
    location.href = '/登录?下一步=' + encodeURIComponent(location.pathname)
    throw new Error('需要登录')
  }

  const 结果 = await 回.json()

  // 统一结构的最大好处：错误处理只写一次
  if (!结果.成功) {
    throw new Error(结果.错误?.信息 || `请求失败（${回.status}）`)
  }

  return 结果.数据 as T
}

export const 接口 = {
  取商品们: (参数: { 分类?: string; 找?: string; 页?: number }) => {
    const 串 = new URLSearchParams()
    if (参数.分类) 串.set('分类', 参数.分类)
    if (参数.找) 串.set('找', 参数.找)
    if (参数.页) 串.set('页', String(参数.页))
    return 请求<{ 列表: 商品[]; 总数: number; 总页: number }>(`/商品/?${串}`)
  },
  取商品: (编号: number) => 请求<商品>(`/商品/${编号}/`),
  加购物车: (商品编号: number, 数量: number) =>
    请求('/购物车/', { method: 'POST', body: JSON.stringify({ 商品编号, 数量 }) }),
}
```

## 几个设计上的决定

### 一、价格用 float 传给前端

`DecimalField` 在数据库里精确，但 JSON 没有 Decimal。用 `float` 会有精度问题（`0.1 + 0.2` 那种）。

对「显示」够用。真要精确计算（比如对账），传「分」的整数：

```python
'价格分': int(商品对象.价格 * 100),
```

前端 `(价格分 / 100).toFixed(2)` 显示。

### 二、错误用 HTTP 状态码 + 业务码

```python
return 失败('没有这个商品', '不存在', 404)
```

HTTP 404 让前端能统一处理，业务码 `不存在` 让前端能区分具体原因。只靠 HTTP 状态码不够（所有业务错误都是 400），只靠业务码又让监控工具看不出异常。

### 三、分页参数上限

```python
每页 = min(int(请求.GET.get('每页', 20)), 100)
```

不设上限，有人请求 `?每页=100000` 就能把数据库拖死。100 够用。

### 四、登录用 `login_required` 但返回 JSON

`login_required` 默认 302 跳登录页，接口会拿到 HTML。要自定义：

```python
def 要登录(视图):
    def 包装(请求, *参数, **关键字):
        if not 请求.user.is_authenticated:
            return 失败('请先登录', '未登录', 401)
        return 视图(请求, *参数, **关键字)
    return 包装
```

前端收到 401 自己跳登录页，比跟着 302 拿一堆 HTML 干净。
''',
    标签=["接口设计", "联调", "Django"],
)

加(
    "前后端联调：接口字段对不上怎么办",
    "接口联调",
    "2025-12-15",
    r'''
后端返回 `商品名称`，前端写 `名字`。页面上全是 `undefined`。

## 这类问题的三种处理

### 一、前端适配（最快，最容易乱）

```ts
function 转商品(原: any): 商品 {
  return {
    id: 原.id,
    名字: 原.商品名称 || 原.名字,
    价格: 原.单价 || 原.价格,
    库存: 原.库存量 ?? 原.库存,
  }
}
```

能跑，但字段一多就成了养蛊。而且后端一改，这里要跟着改。

### 二、后端适配（推荐）

后端对外就用前端要的名字：

```python
def 商品详情(请求, 编号):
    ...
    return 成功({
        'id': 商品对象.id,
        '名字': 商品对象.名字,
        '价格': float(商品对象.价格),
    })
```

ORM 字段名可以保持 `名称`，对外输出时改成 `名字`。

**这样前端不用做任何转换**，接口文档写什么就是什么。

### 三、接口契约先定

写代码之前先写一份接口文档：

```markdown
## GET /商品/{id}/

响应：
| 字段 | 类型 | 说明 |
|---|---|---|
| id | number | 商品编号 |
| 名字 | string | 商品名 |
| 价格 | number | 单价（元） |
| 库存 | number | 剩余可售 |
```

前端按这个写类型，后端按这个返回。做完对比一次。

## 我怎么保证对得上

### 一、前端类型就是文档

```ts
// types/index.ts
export interface 商品 {
  id: number
  名字: string
  价格: number
  库存: number
}
```

后端返回多一个字段没关系，少一个前端立刻报错。

### 二、写个冒烟测试

```python
# 后端的测试
def 测商品详情字段(客户端, 示例商品):
    回 = 客户端.get(f'/商品/{示例商品.id}/')
    数据 = 回.json()['数据']

    # 字段必须齐全
    for 字段 in ['id', '名字', '价格', '库存']:
        assert 字段 in 数据, f'缺字段 {字段}'

    assert isinstance(数据['price'], (int, float))
```

字段少了测试就挂，不用等前端发现。

### 三、前端也测一次

```ts
// 用 vitest
it('接口返回的字段能和类型对上', async () => {
  const 商品 = await 接口.取商品(1)
  expect(商品).toHaveProperty('id')
  expect(商品).toHaveProperty('名字')
  expect(typeof 商品.价格).toBe('number')
})
```

## 类型对不上的常见坑

### 一、数字变字符串

后端是 `Decimal` 或 `int`，JSON 里可能是 `"1"`（取决于序列化方式）：

```python
'价格': str(商品对象.价格)     # 前端拿到 "19.90"，做加法会拼接
```

**统一用数字**，或者前端 `Number()` 转。

### 二、null 和缺失字段

```json
{ "id": 1, "分类": null }
{ "id": 1 }
```

前端 `数据.分类` 两种情况都不报错（都是 undefined / null），但 `数据.分类.名字` 会崩。

统一策略：**要么恒有该字段（空值用 null），要么别给这个字段**。

### 三、时间格式

```
"2025-12-15T10:30:00Z"     ISO 8601，带时区
"2025-12-15 10:30:00"      不带时区，前端 new Date() 在某些浏览器上解析失败
```

统一用 ISO 8601。Django 默认就是这个（`USE_TZ=True` 时）。

### 四、布尔值变字符串

```
"上架": true      对
"上架": "true"    前端 if ("false") 是 true
```

`"false"` 在 JS 里是真值。这种 bug 很难查。

## 一个实用的检查脚本

前后端各跑一次，比对字段：

```python
# 后端的接口输出
import json, urllib.request

需要的字段 = {
    '/商品/': ['列表', '总数'],
    '/商品/1/': ['id', '名字', '价格', '库存'],
}

for 路径, 字段们 in 需要的字段.items():
    回 = urllib.request.urlopen(f'http://127.0.0.1:8000{路径}')
    数据 = json.loads(回.read())['数据']
    缺 = [f for f in 字段们 if f not in 数据]
    print(f'{路径}: {"OK" if not 缺 else "缺 " + str(缺)}')
```

## 联调时最省事的做法

1. 先把接口文档写出来（哪怕只是几张表格）
2. 后端先按文档返回假数据（`return 成功({'id': 1, '名字': '测试'})`）
3. 前端对着假数据把页面写完
4. 后端再换成真查询

这样两边并行，不会互相等。**关键是第 2 步要真的返回假数据，不是先写查询再调**。

## 一个反思

一开始我让前端做适配（方案一），觉得「后端不用改，前端改一下就行」。

结果字段改了三次，前端那个转换函数越来越长，最后有两处逻辑不一致，一个页面显示对了另一个显示错了。后来统一成后端适配，前端零转换，才稳定下来。

**字段名谁用谁定，但只能定一次。**
''',
    标签=["联调", "接口", "字段"],
)

加(
    "订单流程：从下单到发货的状态机",
    "接口联调",
    "2025-12-22",
    r'''
订单状态最容易写乱。一开始我用几个布尔值：`已付款`、`已发货`、`已完成`，结果出现了「已发货但没付款」这种不存在的状态。

## 用单个状态字段

```python
class 订单(models.Model):
    状态 = models.CharField(
        max_length=10,
        choices=[
            ('待付款', '待付款'),
            ('待发货', '待发货'),
            ('已发货', '已发货'),
            ('已完成', '已完成'),
            ('已取消', '已取消'),
        ],
        default='待付款',
    )
```

一个字段表达一个状态，不存在「组合矛盾」。

## 状态转换图

```
待付款 ──付款──> 待发货 ──发货──> 已发货 ──确认收货──> 已完成
   │                 │
   │超时/取消        │退款
   ↓                 ↓
已取消            已取消
```

## 转换必须校验

```python
允许的转换 = {
    '待付款': ['待发货', '已取消'],
    '待发货': ['已发货', '已取消'],
    '已发货': ['已完成'],
    '已完成': [],
    '已取消': [],
}


def 改状态(订单对象, 新状态):
    现在 = 订单对象.状态
    if 新状态 not in 允许的转换.get(现在, []):
        raise ValueError(f'订单不能从「{现在}」变成「{新状态}」')
    订单对象.状态 = 新状态
    订单对象.save(update_fields=['状态'])
```

没有这个校验，一个 bug 就能把订单从「已完成」改回「待付款」。

## 用数据库约束兜底

并发下两个请求同时改状态，校验可能都通过。加乐观锁：

```python
class 订单(models.Model):
    状态 = models.CharField(max_length=10, default='待付款')
    版本 = models.IntegerField(default=0)


def 改状态(订单编号, 新状态):
    订单对象 = 订单.objects.get(pk=订单编号)
    旧版本 = 订单对象.版本

    if 新状态 not in 允许的转换.get(订单对象.状态, []):
        raise ValueError('状态不允许')

    # 用版本号做条件，更新失败说明被别人改过了
    影响 = 订单.objects.filter(pk=订单编号, 版本=旧版本).update(
        状态=新状态, 版本=旧版本 + 1
    )
    if 影响 == 0:
        raise ValueError('订单已被其他操作修改，请刷新重试')
```

`UPDATE ... WHERE 版本 = 旧版本` 是原子的。两个请求同时来，只有一个能成功。

## 每个转换要做什么

```python
from django.db import transaction

@transaction.atomic
def 付款(订单编号):
    订单对象 = 订单.objects.select_for_update().get(pk=订单编号)

    if 订单对象.状态 != '待付款':
        raise ValueError('只有待付款的订单能付款')

    # 扣库存
    for 项 in 订单对象.项们.select_related('商品'):
        影响 = 商品.objects.filter(
            pk=项.商品_id, 库存__gte=项.数量
        ).update(库存=F('库存') - 项.数量)
        if 影响 == 0:
            raise ValueError(f'{项.商品.名字} 库存不足')

    订单对象.状态 = '待发货'
    订单对象.付款时间 = timezone.now()
    订单对象.save(update_fields=['状态', '付款时间'])

    # 事务提交后再发通知
    transaction.on_commit(lambda: 发短信.delay(订单对象.id, '付款成功'))
```

库存扣减和状态修改在同一个事务里。库存不足时整个回滚，订单还是「待付款」。

## 超时自动取消

```python
# Celery 定时任务
@应用.task
def 取消超时订单():
    截止 = timezone.now() - timedelta(minutes=30)
    超时们 = 订单.objects.filter(状态='待付款', 创建时间__lt=截止)

    for 订单对象 in 超时们:
        try:
            改状态(订单对象, '已取消')
            释放库存(订单对象)
        except ValueError:
            pass      # 已经被别的流程改过了
```

每 5 分钟跑一次。

## 状态和权限

不同角色能做的操作不同：

| 操作 | 谁能做 | 前置状态 |
|---|---|---|
| 付款 | 买家 | 待付款 |
| 取消 | 买家 | 待付款 |
| 发货 | 卖家 | 待发货 |
| 确认收货 | 买家 | 已发货 |
| 退款 | 买家申请 / 卖家同意 | 待发货、已发货 |

```python
def 发货(请求, 订单编号):
    订单对象 = 订单.objects.get(pk=订单编号)

    # 只有卖家能发货
    if not 请求.user.是卖家:
        return 失败('无权限', '禁止', 403)

    if 订单对象.状态 != '待发货':
        return 失败(f'当前状态是{订单对象.状态}，不能发货', '状态错误')

    改状态(订单对象, '已发货')
    return 成功()
```

## 状态历史

只存当前状态，出问题时查不出「什么时候怎么变的」。加一张日志表：

```python
class 订单日志(models.Model):
    订单 = models.ForeignKey(订单, on_delete=models.CASCADE, related_name='日志们')
    原状态 = models.CharField(max_length=10)
    新状态 = models.CharField(max_length=10)
    操作人 = models.CharField(max_length=50, blank=True)
    备注 = models.CharField(max_length=200, blank=True)
    时间 = models.DateTimeField(auto_now_add=True)
```

每次改状态都记一条：

```python
def 改状态(订单对象, 新状态, 操作人='', 备注=''):
    旧 = 订单对象.状态
    ...
    订单日志.objects.create(
        订单=订单对象, 原状态=旧, 新状态=新状态,
        操作人=操作人, 备注=备注
    )
```

用户投诉「我的订单怎么被取消了」，查日志就知道是超时取消还是有人手动取消。

## 几个坑

### 一、别用多个布尔值

```python
已付款 = models.BooleanField(default=False)
已发货 = models.BooleanField(default=False)
已完成 = models.BooleanField(default=False)
```

会出现「已发货但没付款」。而且加一个新状态要改所有判断。

### 二、状态判断散在各处

```python
# 到处都是
if 订单.状态 == '待发货' or 订单.状态 == '已发货':
    ...
```

收敛成一个方法：

```python
@property
def 可以退款(self):
    return self.状态 in ('待发货', '已发货')
```

### 三、忘了释放库存

订单取消要还库存。忘了就会出现「明明没人买但显示没货」。

```python
@transaction.atomic
def 取消订单(订单编号):
    订单对象 = 订单.objects.select_for_update().get(pk=订单编号)
    改状态(订单对象, '已取消')
    释放库存(订单对象)      # 别漏
```

### 四、状态字段长度不够

```python
状态 = models.CharField(max_length=2)     # '待付款' 三个字存不进
```

`CharField` 的 `max_length` 在 MySQL 上按字符算，但保险起见留够。`max_length=10` 够用。
''',
    标签=["订单", "状态机", "业务"],
)

加(
    "给接口加缓存：哪些能加哪些不能",
    "接口联调",
    "2026-01-08",
    r'''
不是所有接口都适合缓存。判断错了，要么没效果，要么出数据错误。

## 三个判断维度

### 一、读多还是写多

```
商品列表：一秒几十次读，几分钟才改一次  → 缓存
库存：每次下单都要读，每次都要准        → 不缓存
订单状态：一个用户几分钟看一次          → 不缓存
用户信息：每次请求都要读                → 缓存
```

### 二、能否容忍过期数据

| 数据 | 容忍度 | 缓存时长 |
|---|---|---|
| 商品列表 | 几分钟 | 60-300 秒 |
| 商品详情 | 几分钟 | 300 秒 |
| 首页推荐 | 十几分钟 | 600 秒 |
| 用户信息 | 几十秒 | 30-60 秒 |
| 库存 | 不能 | 不缓存 |
| 订单状态 | 几秒 | 不缓存或 5 秒 |

### 三、是否被大量重复请求

如果每个用户拿到的都不一样（比如「我的订单」），缓存意义不大 —— 每个 key 只用一次。

## 一个完整的实现

```python
import json
import functools
import hashlib
from django.core.cache import cache

def 缓存结果(前缀, 过期=300):
    # 按前缀 + 请求参数做键，缓存接口结果
    def 装饰器(视图):
        @functools.wraps(视图)
        def 包装(请求, *参数, **关键字):
            # 只缓存 GET
            if 请求.method != 'GET':
                return 视图(请求, *参数, **关键字)

            # 键里带上用户 —— 购物车这类接口每个人不一样
            用户标识 = 请求.user.id if 请求.user.is_authenticated else '匿名'
            键 = f'{前缀}:{用户标识}:{_哈希参数(请求, 参数)}'

            缓存 = cache.get(键)
            if 缓存 is not None:
                return 缓存

            响应 = 视图(请求, *参数, **关键字)
            # 只缓存成功的响应
            if 响应.status_code == 200:
                cache.set(键, 响应, 过期)
            return 响应
        return 包装
    return 装饰器


def _哈希参数(请求, 路径参数):
    材料 = json.dumps(
        {'查询': dict(请求.GET), '路径': [str(p) for p in 路径参数]},
        sort_keys=True, ensure_ascii=False
    )
    return hashlib.md5(材料.encode()).hexdigest()[:16]
```

用：

```python
@缓存结果('商品列表', 过期=120)
def 商品列表(请求):
    ...
```

## 缓存失效：改了数据要清缓存

```python
def 改商品(请求, 编号):
    ...改完之后...
    # 这个商品的详情缓存清了
    cache.delete(f'商品详情:1:{编号}')
    # 列表缓存全清（因为列表里有这个商品）
    cache.delete_pattern('商品列表:*')
```

`delete_pattern` 需要 django-redis 后端：

```python
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': 'redis://127.0.0.1:6379/1',
    }
}
```

**用版本号代替删除**（更省的方案）：

```python
def 拿版本():
    return cache.get('商品版本') or 1

def 升版本():
    cache.incr('商品版本')

# 缓存键里带上版本
键 = f'商品列表:v{拿版本()}:{参数哈希}'
```

改商品时 `升版本()`，所有旧 key 自动失效（不会再被访问到，等它自然过期）。

## 前端也要配合

HTTP 缓存：

```python
from django.views.decorators.cache import cache_control

@cache_control(public=True, max_age=60)
def 商品列表(请求):
    ...
```

响应头：

```
Cache-Control: public, max-age=60
```

浏览器 60 秒内不再请求。**这是最省服务器的一种缓存**。

但要注意：

```python
@cache_control(public=True, max_age=60)     # 公开缓存
def 我的订单(请求):
    ...                                      # 危险：别人可能拿到你的订单
```

带用户数据的接口必须是 `private`：

```python
@cache_control(private=True, max_age=30)
```

## 三个不该缓存的接口

### 一、下单

```python
def 下单(请求):
    # 绝对不能缓存，哪怕一秒
    ...
```

缓存了下单接口 = 用户点两次只生成一个订单（或者更糟，两个用户共用一个订单）。

### 二、库存

```python
def 商品库存(请求, 编号):
    # 缓存了就超卖
    return 成功({'库存': 商品.objects.get(pk=编号).库存})
```

库存只在「加入购物车」时读一次，频率不高，不缓存也不慢。

### 三、任何带 token 的查询

```python
缓存键 = f'订单:{令牌}'    # 如果令牌可变，缓存就乱了
```

带身份的接口，键里必须包含用户 ID，且要谨慎设置过期时间。

## 一个实际的数字

商品列表接口：

| | QPS | 平均耗时 | 数据库负载 |
|---|---|---|---|
| 不缓存 | 200 | 45ms | 高 |
| Redis 缓存 120 秒 | 200 | 4ms | 低 |
| 加 HTTP 缓存 60 秒 | 200 | 0ms（不请求） | 极低 |

**HTTP 缓存效果最好** —— 请求根本没到服务器。但只对「同一用户短时间内重复访问」有效。

## 缓存的顺序

```
1. 先看能不能用 HTTP 缓存（Cache-Control）
2. 再看能不能用 Redis 缓存（服务器侧）
3. 都不行才考虑优化查询或加索引
```

先上 Redis 缓存，再想 HTTP 缓存，是顺序反了 —— 本来可以不发请求的。

## 一个坑：缓存了错误响应

```python
响应 = 视图(请求)
cache.set(键, 响应, 300)     # 500 也被缓存了
```

500 响应被缓存，接下来五分钟所有人看到的都是错误页。

只缓存成功：

```python
if 响应.status_code == 200:
    cache.set(键, 响应, 过期)
```

## 又一个坑：缓存了空结果

```python
# 商品还没上架
return 成功({'列表': [], '总数': 0})
```

缓存 120 秒，结果商品上架后两分钟内还是空的。

对「可能为空」的接口，过期时间短一点，或者在后台加了商品后主动清缓存。
''',
    标签=["缓存", "接口", "性能"],
)

加(
    "一次线上 502：Nginx 和 gunicorn 的超时对不上",
    "ci-cd",
    "2026-02-10",
    r'''
导出订单报表的接口一直 502。本地跑得好好的。

## 现象

```
POST /订单/导出/  →  502 Bad Gateway
```

耗时大概 90 秒后失败。Nginx 的 error.log：

```
upstream prematurely closed connection while reading response header from upstream
```

## 原因

三个超时叠在一起：

| 位置 | 默认值 | 实际 |
|---|---|---|
| Nginx `proxy_read_timeout` | 60 秒 | 60 秒就断 |
| gunicorn `--timeout` | 30 秒 | 30 秒杀 worker |
| 报表实际耗时 | — | 90 秒 |

gunicorn 30 秒就杀掉 worker，Nginx 等 60 秒没等到响应，返回 502。

## 修法一：调大超时（临时）

```nginx
location /订单/导出/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}
```

```bash
gunicorn 商店.wsgi:application \
    --bind 127.0.0.1:8000 \
    --workers 4 \
    --timeout 300
```

能跑，但**治标**。90 秒的请求占着一个 worker，4 个 worker 同时来 4 个导出请求就卡死。

## 修法二：改成异步（正解）

导出这种操作不该同步等。

```python
from celery import shared_task

@shared_task
def 生成报表(用户编号, 条件, 任务编号):
    from django.contrib.auth.models import User
    from 商店.models import 订单
    import csv, os
    from django.conf import settings

    用户 = User.objects.get(pk=用户编号)
    查询 = 订单.objects.filter(用户=用户)
    if 条件.get('起'):
        查询 = 查询.filter(创建时间__gte=条件['起'])
    if 条件.get('止'):
        查询 = 查询.filter(创建时间__lte=条件['止'])

    路径 = os.path.join(settings.MEDIA_ROOT, '导出', f'{任务编号}.csv')
    os.makedirs(os.path.dirname(路径), exist_ok=True)

    with open(路径, 'w', newline='', encoding='utf-8-sig') as 文件:
        写 = csv.writer(文件)
        写.writerow(['订单号', '状态', '金额', '下单时间'])
        for 单 in 查询.iterator(chunk_size=2000):     # 大结果集分批取
            写.writerow([单.id, 单.状态, 单.合计, 单.创建时间])

    return {'文件': f'导出/{任务编号}.csv'}
```

接口：

```python
import uuid

def 导出订单(请求):
    任务编号 = uuid.uuid4().hex[:12]
    任务 = 生成报表.delay(请求.user.id, 请求.GET.dict(), 任务编号)
    return 成功({'任务编号': 任务编号, '任务ID': 任务.id})
```

前端轮询：

```ts
async function 导出() {
  const { 任务编号, 任务ID } = await 接口.请求导出()

  const 轮询 = setInterval(async () => {
    const 状态 = await 查任务状态(任务ID)
    if (状态.就绪) {
      clearInterval(轮询)
      window.location.href = 状态.地址
    }
    if (状态.失败) {
      clearInterval(轮询)
      提示(状态.错误)
    }
  }, 2000)
}
```

查任务状态：

```python
from celery.result import AsyncResult

def 任务状态(请求, 任务ID):
    结果 = AsyncResult(任务ID)
    if 结果.state == 'SUCCESS':
        return 成功({'就绪': True, '地址': f'/上传/{结果.result["文件"]}'})
    if 结果.state == 'FAILURE':
        return 成功({'失败': True, '错误': str(结果.info)})
    return 成功({'就绪': False, '状态': 结果.state})
```

响应时间从 90 秒变成 50ms。

## 其他会造成 502 的原因

### 一、worker 被内存不足杀掉

```
[CRITICAL] WORKER TIMEOUT (pid:1234)
```

机器的内存不够，OOM killer 干掉了 worker。

```bash
# 看内存
free -h
dmesg | grep -i kill
```

### 二、worker 数太少

4 个同步 worker，4 个慢请求就占满。第 5 个请求排队，超过 Nginx 超时就 502。

```bash
# 加异步 worker
gunicorn 商店.wsgi:application \
    --workers 4 \
    --threads 2 \
    --worker-class gthread
```

`--threads` 让每个 worker 能处理多个请求（适合 IO 密集）。

### 三、应用启动就崩

```
502 Bad Gateway
```

但 `systemctl status` 显示服务是 active，因为 systemd 只管进程在不在，不管它能不能响应。

```bash
curl -v http://127.0.0.1:8000/健康检查/
systemctl status 商店
journalctl -u 商店 -n 50
```

### 四、Nginx 配置的 upstream 地址错

```nginx
proxy_pass http://127.0.0.1:8000;     # 但 gunicorn 绑的是 0.0.0.0:8000
```

通常没问题（`0.0.0.0` 包含 `127.0.0.1`），但绑成具体网卡 IP 时就对不上。

## 排查顺序

```
1. curl 后端端口通不通       → 判断是应用问题还是 Nginx 问题
2. 看 Nginx error.log        → 是哪类错误
3. 看应用日志                → 有没有异常栈
4. 看系统资源                → 内存、CPU、文件句柄
```

```bash
# 一条命令看全
curl -sv http://127.0.0.1:8000/ 2>&1 | head -30
journalctl -u 商店 -n 30 --no-pager
tail -20 /var/log/nginx/error.log
free -h
```

## 一个经验

**超过 5 秒的接口都该考虑异步。**

用户的耐心大概就几秒。超过这个时间，不如直接告诉他「已在后台处理，完成后通知你」，比让他看着转圈好。

调大超时只是把「5 秒失败」变成「90 秒失败」，用户体验没变好，资源占用反而更久。
''',
    标签=["502", "排查", "性能"],
)

加(
    "Docker 部署踩过的四个坑",
    "docker",
    "2026-03-15",
    r'''
从「本地能跑」到「服务器上能跑」，四个坑。

## 坑一：容器时区是 UTC

日志时间比北京时间早 8 小时，订单超时判断全错。

```dockerfile
FROM python:3.12-slim

ENV TZ=Asia/Shanghai
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone
```

或者 compose 里：

```yaml
environment:
  TZ: Asia/Shanghai
```

Python 里也要确认：

```python
# settings.py
TIME_ZONE = 'Asia/Shanghai'
USE_TZ = True      # 数据库存 UTC，读出来转本地
```

`USE_TZ=True` 时 Django 内部用 UTC，模板渲染时转 `TIME_ZONE`。`USE_TZ=False` 时全部当本地时间，跨时区会出问题。

## 坑二：静态文件 404

```
GET /静态/样式/主.css  →  404
```

Django 的 `runserver` 会自动发静态文件，生产环境不会。

**修法一：collectstatic + Nginx**

```python
# settings.py
STATIC_ROOT = BASE_DIR / '静态收集'
```

```dockerfile
RUN python manage.py collectstatic --noinput
```

```nginx
location /静态/ {
    alias /app/静态收集/;
}
```

但容器里的 `/app/静态收集/` 宿主机上的 Nginx 访问不到，要挂载出来：

```yaml
volumes:
  - ./静态收集:/app/静态收集
```

**修法二：全交给 Nginx，前端构建产物直接放宿主机**

```nginx
server {
    root /var/www/商店前端/dist;
    location / { try_files $uri $uri/ /index.html; }
    location /接口/ { proxy_pass http://127.0.0.1:8000/; }
}
```

前端是纯静态，没必要进容器。

## 坑三：数据库迁移和容器启动竞争

```yaml
command: >
  sh -c "python manage.py migrate &&
         gunicorn 商店.wsgi:application"
```

4 个 worker 的 gunicorn，如果多个容器副本同时启动，都跑 `migrate`，会撞：

```
django.db.utils.OperationalError: (1213, 'Deadlock found when trying to get lock')
```

**修法一：单独的迁移容器**

```yaml
services:
  迁移:
    build: .
    command: python manage.py migrate --noinput
    depends_on:
      mysql: { condition: service_healthy }
    restart: "no"

  web:
    build: .
    depends_on:
      迁移: { condition: service_completed_successfully }
    command: gunicorn 商店.wsgi:application --bind 0.0.0.0:8000
```

**修法二：加锁**

```python
# 迁移脚本里
from django.core.management.base import BaseCommand
import fcntl

class Command(BaseCommand):
    def handle(self, *args, **options):
        with open('/tmp/迁移锁', 'w') as 锁:
            fcntl.flock(锁, fcntl.LOCK_EX)     # 拿不到锁就等
            call_command('migrate', interactive=False)
```

## 坑四：上传的文件在容器重启后消失

```python
MEDIA_ROOT = BASE_DIR / '上传'
```

容器里的 `上传/` 是镜像层的一部分，容器删了就没了。

```yaml
volumes:
  - ./上传:/app/上传
```

或者用命名卷：

```yaml
volumes:
  - 上传文件:/app/上传
```

**别忘了备份**：

```bash
# 备份命名卷
docker run --rm -v 上传文件:/数据 -v $(pwd):/备份 alpine \
  tar czf /备份/上传-$(date +%F).tar.gz -C /数据 .
```

## 附加坑：环境变量泄漏到镜像

```dockerfile
# 错，密码会留在镜像层里
ENV DATABASE_PASSWORD=123456
```

```bash
docker history 商店:1.0
# 能看到每一层的命令和环境变量
```

只���运行时注入：

```yaml
environment:
  DATABASE_PASSWORD: ${数据库密码}
```

或者在 `docker-compose.yml` 同目录放 `.env`（**不要提交到 git**）。

## 附加坑：镜像太大

```bash
docker images
# 商店   1.0   a1b2c3d4   2 分钟前   1.34GB
```

1.34GB 的 Django 镜像。检查：

1. 基础镜像是不是 `slim`
2. `.dockerignore` 有没有排除 `.git`、`venv`
3. 有没有用多阶段构建
4. `pip install` 有没有 `--no-cache-dir`

改成多阶段 + slim + dockerignore 后：

```
商店   1.0   4e5f6a7b  1 分钟前  218MB
```

## 一个完整的生产 Dockerfile

```dockerfile
FROM python:3.12-slim AS 构建

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc default-libmysqlclient-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt


FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai \
    PATH=/root/.local/bin:$PATH

RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

# 运行时依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=构建 /root/.local /root/.local
COPY . .

RUN python manage.py collectstatic --noinput

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/健康检查/')"

CMD ["gunicorn", "商店.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--threads", "2", \
     "--worker-class", "gthread", \
     "--timeout", "60", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
```

`--access-logfile -` 输出到 stdout，`docker logs` 能看到访问日志。

## 上线前检查清单

- [ ] 时区对不对（日志时间）
- [ ] 静态文件能访问
- [ ] 上传目录挂载了
- [ ] 迁移有没有跑
- [ ] 密钥是不是运行时注入
- [ ] 健康检查能不能通过
- [ ] 镜像大小可接受
- [ ] 数据有备份方案
''',
    标签=["Docker", "部署", "踩坑"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_09.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
