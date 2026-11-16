# -*- coding: utf-8 -*-
"""第三十七批：补 TypeScript / CI-CD / Git / 接口联调 / 各分类收尾。

正文里不出现三个连续引号。
"""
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


# ══════════════ TypeScript（10 → 13）
加(
    "TS 的 interface 和 type 有什么区别",
    "typescript",
    "2024-10-18",
    r"""
两个都能描述对象，实际用起来差别在哪。

## 一、基本用法看起来一样

```ts
interface 商品 {
  id: number
  名字: string
}

type 订单 = {
  id: number
  状态: string
}

const 甲: 商品 = { id: 1, 名字: '牛奶' }
const 乙: 订单 = { id: 1, 状态: '待付款' }
```

## 二、能做的和不能做的

| | interface | type |
|---|---|---|
| 描述对象 | 能 | 能 |
| 联合类型 | 不能 | `'甲' \| '乙'` |
| 交叉类型 | 不能（用 extends） | `甲 & 乙` |
| 元组 | 不能 | `[string, number]` |
| 基本类型别名 | 不能 | `type 编号 = number` |
| 声明合并 | **能** | 不能 |
| 实现（implements） | 能 | 能（对象类型时） |
| 映射类型 | 不能 | 能 |

## 三、interface 能「声明合并」

```ts
interface 配置 {
  地址: string
}

interface 配置 {
  端口: number
}

// 合并成 { 地址: string; 端口: number }
const 配: 配置 = { 地址: '127.0.0.1', 端口: 8000 }
```

`type` 同名的会报错：

```ts
type 配置 = { 地址: string }
type 配置 = { 端口: number }      // 报错：重复标识符
```

**声明合并的用途**：给第三方库补类型。

```ts
// types/扩展.d.ts
declare module 'express' {
  interface Request {
    用户?: { id: number }
  }
}
```

## 四、type 能做联合和交叉

```ts
type 订单状态 = '待付款' | '待发货' | '已发货' | '已完成' | '已取消'

type 带时间<T> = T & { 创建时间: string }

const 单: 带时间<{ id: number }> = { id: 1, 创建时间: '2024-10-18' }
```

`interface` 做不到「联合」。

## 五、interface extends 和 type &

```ts
// interface
interface 基础商品 {
  id: number
  名字: string
}

interface 食品 extends 基础商品 {
  保质期: number
}

// type
type 基础商品2 = { id: number; 名字: string }
type 食品2 = 基础商品2 & { 保质期: number }
```

两者结果相似，但：

- `interface extends` 在递归时更清晰
- `type &` 遇到同名属性类型冲突时会变成 `never`（不报错，很难查）

```ts
type 甲 = { 值: string }
type 乙 = { 值: number }
type 丙 = 甲 & 乙      // 丙.值 是 never
```

`interface` 会直接报错：

```ts
interface 甲 { 值: string }
interface 乙 extends 甲 { 值: number }      // 报错：类型不兼容
```

## 六、一个实际的判断

```
描述对象的结构？
  → interface（能合并、extends 清晰）

需要联合、元组、条件类型、映射类型？
  → type

给第三方库补类型？
  → interface（要声明合并）

团队约定？
  → 跟约定走，别混用
```

## 七、团队一致性更重要

```ts
// 混用（难维护）
interface 商品 { id: number }
type 订单 = { id: number }
interface 用户 { id: number }
type 优惠券 = { id: number }
```

两种风格混着写，读代码时要判断「这个能不能 extend」。

**选一种为主**：项目里我选 `interface` 描述对象、`type` 处理联合和工具类型。

## 八、几个坑

### 一、`type` 不能声明合并导致补类型失败

```ts
// 想给 window 加属性
type Window = { 我的库: unknown }      // 不生效
```

要用 `declare global`：

```ts
declare global {
  interface Window {
    我的库: { 初始化(): void }
  }
}
export {}
```

`interface Window` 才能合并到全局的 `Window`。

### 二、`interface` 的空声明

```ts
interface 空 {}
```

合法但没有意义 —— 它的意思是「任意非 null 的对象」。

`{}` 类型不是「空对象」，是「任何有值的类型」（除了 `null` / `undefined`）。

### 三、`type` 的循环引用

```ts
type 甲 = { 乙: 乙 }
type 乙 = { 甲: 甲 }
```

合法（类型层面支持递归）。但 `interface` 的递归在某些深度下会报「循环引用」。

### 四、`implements` 对 `type`

```ts
type 形状 = { 面积(): number }
class 圆 implements 形状 { ... }      // 可以
```

但 `type` 如果是联合，就不能 implements。

## 九、一个反思

最早我全用 `interface`（因为「官方推荐」）。

后来写工具类型时发现做不到 —— `Pick`、`Omit`、条件类型都返回 `type`。

现在的规则很简单：**「描述一个对象」用 interface，「加工类型」用 type。**

这条规则没什么争议，也不用在代码里纠结。
""",
    标签=["TypeScript", "interface", "type"],
)

加(
    "TS 的工具类型：九个够用的",
    "typescript",
    "2024-10-26",
    r"""
`Pick`、`Omit`、`Required`、`Partial`、`Record`、`Exclude`、`Extract`、`NonNullable`、`ReturnType`。

## 一、`Partial`：全部可选

```ts
interface 商品 {
  id: number
  名字: string
  价格分: number
}

type 商品改动 = Partial<商品>
// { id?: number; 名字?: string; 价格分?: number }
```

**用途**：PATCH 接口的入参（只传要改的字段）。

## 二、`Required`：全部必填

```ts
interface 草稿 {
  id?: number
  名字?: string
}

type 完整 = Required<草稿>
// { id: number; 名字: string }
```

**用途**：表单填完提交后，确信字段都有值。

## 三、`Readonly`：全部只读

```ts
type 常量商品 = Readonly<商品>

const 商品: 常量商品 = { id: 1, 名字: '牛奶', 价格分: 1050 }
商品.名字 = '面包'      // 编译报错
```

只是编译期检查 —— 运行时还是可以改（用 `Object.freeze` 才是真的）。

## 四、`Pick`：挑几个

```ts
type 商品摘要 = Pick<商品, 'id' | '名字'>
// { id: number; 名字: string }
```

**用途**：列表页只要部分字段。

## 五、`Omit`：去掉几个

```ts
type 商品新增 = Omit<商品, 'id'>
// { 名字: string; 价格分: number }
```

**用途**：创建时的入参（id 由服务端生成）。

## 六、`Record`：键值对

```ts
type 分类计数 = Record<string, number>

const 计数: 分类计数 = { 生鲜: 12, 零食: 8 }
```

也可用于「有限键」：

```ts
type 状态文案 = Record<'待付款' | '待发货' | '已完成', string>

const 文案: 状态文案 = {
  待付款: '等待付款',
  待发货: '等待发货',
  已完成: '交易完成',
}
```

漏一个键就报错 —— 加状态时编译器强制你补文案。

## 七、`Exclude` 和 `Extract`

```ts
type 状态 = '待付款' | '待发货' | '已发货' | '已完成' | '已取消'

// 去掉某些
type 进行中 = Exclude<状态, '已完成' | '已取消'>
// '待付款' | '待发货' | '已发货'

// 只留某些
type 终态 = Extract<状态, '已完成' | '已取消'>
// '已完成' | '已取消'
```

## 八、`NonNullable`

```ts
type 可能空 = string | null | undefined

type 有值 = NonNullable<可能空>
// string
```

**用途**：从接口类型里剥掉 null。

## 九、`ReturnType`

```ts
function 造商品(名字: string) {
  return { id: 1, 名字, 价格分: 0 }
}

type 商品类型 = ReturnType<typeof 造商品>
// { id: number; 名字: string; 价格分: number }
```

**用途**：不想手写类型时，从函数推导。

## 十、一个实际的组合

```ts
interface 商品 {
  id: number
  名字: string
  价格分: number
  库存: number
  描述: string
  创建时间: string
  内部备注: string      // 不对外
}

// 列表：只要几个
type 列表项 = Pick<商品, 'id' | '名字' | '价格分'>

// 详情：去掉内部字段
type 详情 = Omit<商品, '内部备注'>

// 新增：不要 id 和创建时间
type 新增入参 = Omit<商品, 'id' | '创建时间' | '内部备注'>

// 改动：全可选，且只能改这几个
type 改动入参 = Partial<Pick<商品, '名字' | '价格分' | '库存' | '描述'>>
```

**一份 `商品` 类型派生出四个，改字段只改一处。**

## 十一、几个坑

### 一、`Partial` 之后不能随便传

```ts
function 改商品(改动: Partial<商品>) { ... }

改商品({ 名字: '面包' })      // 对
改商品({ 名字: undefined })   // 也对（显式 undefined）
```

如果后端用 `exclude_unset` 区分「没传」和「传了 undefined」，前端要注意别显式写 `undefined`。

### 二、`Omit` 一个不存在的键不报错

```ts
type 错 = Omit<商品, '不存在的字段'>      // 不报错，结果和 商品 一样
```

所以拼写错了发现不了。

用 `Pick` 更安全（键不存在会报错）：

```ts
type 对 = Omit<商品, '内部备注'>      // 拼错就不报错
type 也好 = Pick<商品, Exclude<keyof 商品, '内部备注'>>    // 会报错
```

### 三、深层工具类型没有内置

```ts
type 深层只读 = Readonly<商品>      // 只读第一层
```

嵌套对象的第二层还是可写的。要深层只读自己写递归类型（或者用 `type-fest` 库）。

### 四、`Record` 的键限定太严

```ts
type 计数 = Record<string, number>
const 计: 计数 = { 甲: 1 }
计.不存在的键      // 类型是 number，但运行时 undefined
```

`Record<string, T>` 会让「任意键都存在」。要安全用 `Partial<Record<...>>`。

## 十二、一个反思

最早我手写每个接口的类型：

```ts
type 商品列表项 = { id: number; 名字: string; 价格分: number }
type 商品详情 = { id: number; 名字: string; 价格分: number; 库存: number; 描述: string }
```

后端加一个字段，要改五个地方。

改用工具类型之后，只改 `商品` 一处，其他自动跟着变。**类型也要 DRY。**
""",
    标签=["TypeScript", "工具类型"],
)

加(
    "TS 的严格模式：开了之后要改什么",
    "typescript",
    "2024-11-02",
    r"""
`"strict": true` 一行打开八个检查项。

## 一、它包含什么

```json
{
  "compilerOptions": {
    "strict": true
  }
}
```

等价于：

```json
{
  "compilerOptions": {
    "noImplicitAny": true,
    "strictNullChecks": true,
    "strictFunctionTypes": true,
    "strictBindCallApply": true,
    "strictPropertyInitialization": true,
    "noImplicitThis": true,
    "alwaysStrict": true,
    "useUnknownInCatchVariables": true
  }
}
```

## 二、最常见的报错

### 一、`noImplicitAny`

```ts
function 处理(参数) {      // 报错：参数隐式 any
  return 参数.值
}
```

改：

```ts
function 处理(参数: { 值: number }) {
  return 参数.值
}

// 或者真的不知道
function 处理(参数: unknown) {
  // 用之前要收窄
  if (typeof 参数 === 'object' && 参数 !== null && '值' in 参数) {
    return (参数 as { 值: number }).值
  }
}
```

### 二、`strictNullChecks`

```ts
const 商品 = 商品们.find(项 => 项.id === 1)
console.log(商品.名字)      // 报错：可能 undefined
```

改：

```ts
const 商品 = 商品们.find(项 => 项.id === 1)
if (!商品) throw new Error('找不到商品')
console.log(商品.名字)
```

### 三、`strictPropertyInitialization`

```ts
class 服务 {
  私有字段: string       // 报错：没有初始化
}
```

改（三选一）：

```ts
// 一、在构造函数里赋值
class 服务 {
  私有字段: string
  constructor() {
    this.私有字段 = '初始值'
  }
}

// 二、给默认值
class 服务 {
  私有字段 = '初始值'
}

// 三、加 !
class 服务 {
  私有字段!: string      // 我保证会赋值
}
```

### 四、`useUnknownInCatchVariables`

```ts
try {
  ...
} catch (错) {
  console.log(错.message)      // 报错：错 是 unknown
}
```

改：

```ts
} catch (错) {
  const 消息 = 错 instanceof Error ? 错.message : String(错)
}
```

## 三、渐进开启

老项目一次开 `strict` 会报几百个错。分步来：

```json
{
  "compilerOptions": {
    "strict": false,
    "noImplicitAny": true
  }
}
```

先开 `noImplicitAny`，修完再开 `strictNullChecks`，最后开 `strict`。

**每开一项，修完再开下一项。**

## 四、局部关闭

```ts
// @ts-expect-error 这里有第三方库的类型问题
某函数(某参数)
```

`@ts-expect-error` 比 `@ts-ignore` 好 —— 如果那个错误消失了，它会报错提醒你删掉注释。

```ts
// @ts-ignore
```

`@ts-ignore` 是「无条件忽略」，错误修好了也不会提醒。

## 五、`as any` 的灾难

```ts
const 商品 = 数据 as any
商品.不存在的字段.再深一层      // 不报错，运行时崩
```

`any` 会「传染」—— 它后面的所有类型检查都失效。

**用 `unknown` 代替**：

```ts
const 数据: unknown = await 回.json()
if (!is商品(数据)) throw new Error('格式不对')
const 商品 = 数据      // 收窄成 商品
```

## 六、一个小技巧：`satisfies`

```ts
const 配置 = {
  地址: '127.0.0.1',
  端口: 8000,
}

// 想检查类型但不想丢失字面量类型
const 配置2 = {
  地址: '127.0.0.1',
  端口: 8000,
} satisfies 配置类型
```

`satisfies` 检查「结构匹配」，但保留原始的字面量类型（`配置2.端口` 的类型是 `8000` 而不是 `number`）。

## 七、`noUncheckedIndexedAccess`

这个不在 `strict` 里，但强烈建议开：

```json
{
  "compilerOptions": {
    "noUncheckedIndexedAccess": true
  }
}
```

```ts
const 商品们: 商品[] = []
const 第一个 = 商品们[0]      // 类型是 商品 | undefined
```

不开的话 `商品们[0]` 类型是 `商品`，但运行时可能是 `undefined`。

## 八、一个实际的迁移

老项目（React + Vue 混着）开 `strict` 之后：

| 检查项 | 报错数 |
|---|---|
| `noImplicitAny` | 87 |
| `strictNullChecks` | 214 |
| `strictPropertyInitialization` | 12 |
| `useUnknownInCatchVariables` | 31 |

总共 344 个。分五次提交修完，每次一到两天。

**价值**：

- 上线后「`undefined` 不是函数」「Cannot read property of null」这类错误降了约 70%
- 改接口字段时编译器会指出所有受影响的地方

## 九、几个坑

### 一、`strict` 只影响编译，不影响运行时

```ts
interface 商品 { 名字: string }
const 商品: 商品 = { 名字: undefined as any }      // 编译过
```

`as any` 能绕过所有检查。严格模式防的是「不小心」，不是「故意」。

### 二、`@ts-expect-error` 被滥用

```ts
// @ts-expect-error
不确定的东西()
```

用多了等于关掉检查。**要有 review 机制** —— 看到 `@ts-expect-error` 就问「为什么」。

### 三、依赖的类型定义不严格

```ts
import 某库 from '某库'
某库.方法(参数)      // 某库的类型定义里全是 any
```

`strict` 管不到第三方库的类型。可以自己补 `declare module`。

### 四、`enum` 在严格模式下的问题

```ts
enum 状态 {
  待付款,
  待发货,
}
```

`enum` 会被编译成运行时代码，而且数值 enum 允许任意数字：

```ts
const 状态值: 状态 = 99      // 编译通过（危险）
```

用字面量联合代替：

```ts
type 状态 = '待付款' | '待发货'
```

## 十、一个反思

最早我认为 `strict: true` 是「给大公司用的，小项目没必要」。

开了之后第一个月很痛苦（三百多个错），但之后写代码的感觉完全变了 —— **编译器在我忘记处理 `null` 时提醒我**，而不是等用户在页面上看到白屏。

**严格模式的成本是一次性的，收益是持续的。**
""",
    标签=["TypeScript", "strict", "配置"],
)

# ══════════════ CI/CD（11 → 13）
加(
    "CI 里的数据库迁移：什么时候跑、失败了怎么办",
    "ci-cd",
    "2026-03-05",
    r"""
`migrate` 放在部署脚本的哪一步？跑挂了怎么办？

## 一、三种放法

### 一、部署前手动跑

```bash
ssh 生产
cd /var/www/商店
git pull
python manage.py migrate
sudo systemctl restart 商店
```

**问题**：靠人记得。忘了迁移 → 新代码报「找不到字段」。

### 二、放在部署脚本里

```bash
#!/bin/bash
set -euo pipefail
cd /var/www/商店
git pull
python manage.py migrate --noinput
sudo systemctl restart 商店
```

**问题**：迁移失败时服务已经停了（或者还在跑旧代码但库已经改了）。

### 三、单独的迁移步骤

```bash
# 1. 备份
mysqldump ... | gzip > 备份-$(date +%F-%H%M).sql.gz

# 2. 迁移（此时旧代码还在跑）
python manage.py migrate --noinput

# 3. 部署新代码
sudo systemctl restart 商店

# 4. 健康检查
curl -sf http://127.0.0.1:8000/健康检查/ || {
    echo "健康检查失败，回滚"
    恢复备份
    git checkout 上一个版本
    sudo systemctl restart 商店
    exit 1
}
```

**推荐第三种** —— 迁移和代码部署分开，每一步都能单独回滚。

## 二、迁移必须「向后兼容」

因为「迁移跑完、代码还没换」这段时间里，**旧代码还在用新库**。

```python
# 加字段：给默认值
新字段 = models.CharField(max_length=20, default='')      # 旧代码不受影响

# 删字段：分两步
# 版本 A：代码不再用这个字段（字段还在库里）
# 版本 B：删字段
```

**不要在一个版本里既加字段又删字段。**

```python
# 危险
class Migration(migrations.Migration):
    operations = [
        migrations.AddField('商品', '品牌', models.CharField(max_length=50, default='')),
        migrations.RemoveField('商品', '旧品牌'),
    ]
```

删了 `旧品牌`，旧代码还在用它 → 报错。

## 三、CI 里验证迁移

```yaml
- name: 检查迁移有没有漏
  run: python manage.py makemigrations --check --dry-run
```

模型改了但没生成迁移文件时，这条会失败：

```
Migrations for '商店':
  商店/migrations/0010_商品_品牌.py
    - Add field 品牌 to 商品
```

**这是很有价值的一步** —— 防止「本地改了模型忘了 makemigrations」。

## 四、在测试库上先跑一遍

```yaml
- name: 在空库上跑全部迁移
  run: python manage.py migrate --noinput

- name: 跑测试
  run: python manage.py test
```

空库跑通说明「从零能建起来」，但不说明「从现有数据能迁上去」。

**验证「从旧版本迁上来」**：

```yaml
- name: 用生产备份的 schema 验证迁移
  run: |
    mysql -h 127.0.0.1 -u root -p密码 -e "CREATE DATABASE 迁移测试"
    zcat 备份/schema.sql.gz | mysql -h 127.0.0.1 -u root -p密码 迁移测试
    DATABASE_NAME=迁移测试 python manage.py migrate --noinput
```

## 五、迁移失败的常见原因

| 错误 | 原因 | 处理 |
|---|---|---|
| `Duplicate column` | 字段已经存在（手工加过） | `--fake` 或改迁移 |
| `Deadlock found` | 多个进程同时 migrate | 加锁或只跑一个 |
| `Lock wait timeout` | 有长事务占着表 | kill 长事务 |
| `Table already exists` | 表存在但没记录 | `--fake-initial` |
| `Data too long` | 缩短字段长度但数据超长 | 先清洗数据 |

## 六、并发迁移的坑

```yaml
# 4 个副本同时启动
replicas: 4
command: python manage.py migrate && gunicorn ...
```

4 个进程同时改表结构 → 冲突。

**修法一，单独的迁移容器**（Compose）：

```yaml
services:
  迁移:
    build: .
    command: python manage.py migrate --noinput
    depends_on:
      mysql: { condition: service_healthy }
    restart: "no"

  web:
    depends_on:
      迁移: { condition: service_completed_successfully }
```

**修法二，用数据库的锁**：

```python
# management/commands/安全迁移.py
from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.db import connection


class Command(BaseCommand):
    def handle(self, *args, **options):
        with connection.cursor() as 游标:
            # 拿一个 MySQL 的命名锁
            游标.execute("SELECT GET_LOCK('商店迁移', 60)")
            结果 = 游标.fetchone()[0]
            if 结果 != 1:
                self.stderr.write('拿不到迁移锁，退出')
                return

            try:
                call_command('migrate', interactive=False)
            finally:
                游标.execute("SELECT RELEASE_LOCK('商店迁移')")
```

## 七、大表的迁移

```python
# 一万行的表加索引
migrations.AddIndex(
    model_name='商品',
    index=models.Index(fields=['上架', '创建时间']),
)
```

一千行以内瞬间完成。一百万行可能要几分钟到几十分钟，期间锁表。

**大表要用在线 DDL 工具**（`pt-online-schema-change`、`gh-ost`），或者：

```python
migrations.RunSQL(
    "ALTER TABLE 商店_商品 ADD INDEX idx_上架时间 (上架, 创建时间) , ALGORITHM=INPLACE, LOCK=NONE"
)
```

`LOCK=NONE` 表示「不锁写」—— 但 MySQL 不一定能做到，做不到会报错（这时候就知道需要在线工具了）。

## 八、`--fake` 什么时候用

```bash
python manage.py migrate 商店 0008 --fake
```

**只在「数据库已经是目标状态，但 Django 认为没执行」时用。**

比如：

- 手工加过字段，又生成了对应的迁移
- 迁移中途失败，DDL 部分完成

用之前确认数据库状态：

```sql
SHOW COLUMNS FROM 商店_商品 LIKE '品牌';
SHOW INDEX FROM 商店_商品;
```

## 九、一个完整的部署脚本（含迁移）

```bash
#!/bin/bash
set -euo pipefail

上一版本=$(readlink -f /var/www/商店/current)
时间戳=$(date +%Y%m%d-%H%M)
备份=/var/backups/商店/部署前-$时间戳.sql.gz

echo "=== 1. 备份数据库 ==="
mysqldump --single-transaction --quick 商店 | gzip > "$备份"

echo "=== 2. 拉代码到新目录 ==="
新目录=/var/www/商店/releases/$时间戳
mkdir -p "$新目录"
git -C "$新目录" clone --depth 1 git@github.com:我/商店.git .
cd "$新目录"
python -m venv venv
./venv/bin/pip install -q -r requirements.txt

echo "=== 3. 检查有没有漏迁移 ==="
if ! ./venv/bin/python manage.py makemigrations --check --dry-run; then
    echo "有模型改动没生成迁移，中止"
    exit 1
fi

echo "=== 4. 执行迁移（旧代码还在跑）==="
if ! ./venv/bin/python manage.py migrate --noinput; then
    echo "迁移失败，数据库可能已部分修改，请手工检查"
    echo "备份在 $备份"
    exit 1
fi

echo "=== 5. 切换 ==="
ln -sfn "$新目录" /var/www/商店/current
sudo systemctl restart 商店

echo "=== 6. 健康检查 ==="
for i in {1..10}; do
    if curl -sf http://127.0.0.1:8000/健康检查/ > /dev/null 2>&1; then
        echo "部署成功"
        ls -t /var/www/商店/releases/ | tail -n +6 | xargs -I{} rm -rf /var/www/商店/releases/{}
        exit 0
    fi
    sleep 2
done

echo "=== 健康检查失败，回滚代码 ==="
ln -sfn "$上一版本" /var/www/商店/current
sudo systemctl restart 商店
echo "代码已回滚到 $上一版本"
echo "注意：数据库迁移可能已生效，如需回滚请恢复 $备份"
exit 1
```

## 十、一个反思

最早我把 `migrate` 写在 `systemctl restart` 之前一行 —— 「反正顺序对了」。

一次迁移因为唯一约束冲突失败，服务没起来，而数据库已经改了一半（前面几个迁移生效了）。

后来改成「先备份、单独跑迁移、失败就停、成功才切代码」，并且**迁移写成「每一步都能独立成功或失败」的小迁移**（一个迁移只做一件事）。

**数据库迁移是部署里唯一「不能简单回滚」的一步** —— 值得多花心思。
""",
    标签=["CI/CD", "迁移", "部署"],
)

加(
    "CI 的成本控制：别让流水线烧钱",
    "ci-cd",
    "2026-03-12",
    r"""
GitHub Actions 免费额度用完了，或者自托管机器 CPU 一直 100%。

## 一、先看额度

GitHub → Settings → Billing：

```
GitHub Actions
  已用 2,847 分钟 / 2,000 分钟（含）
  预计月底 $42
```

**私有仓库有额度**（免费版 2000 分钟/月），公开仓库免费无限。

额度怎么算：

| 系统 | 倍率 |
|---|---|
| Linux | 1× |
| Windows | 2× |
| macOS | 10× |

macOS 上跑 100 分钟 = 1000 分钟额度。

## 二、主要浪费在哪

### 一、重复跑

```yaml
on:
  push:
    branches: ['**']        # 所有分支
  pull_request:
```

推分支跑一次、开 PR 又跑一次 —— 双倍。

```yaml
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
```

### 二、没取消旧任务

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

不加的话，推五次提交跑五遍（前四次的结果早就没意义了）。

### 三、矩阵太大

```yaml
strategy:
  matrix:
    python-version: ['3.9', '3.10', '3.11', '3.12']
    node-version: ['18', '20', '22']
```

12 个组合 × 每个 4 分钟 = 48 分钟。

**只测「最低支持的」和「最新的」**：

```yaml
matrix:
  python-version: ['3.9', '3.12']
```

### 四、没缓存依赖

```yaml
- run: pip install -r requirements.txt      # 90 秒
```

加 `cache: 'pip'` 变 8 秒 —— 一轮省 80 秒。

### 五、跑不需要的测试

```yaml
- run: npx playwright test      # E2E 跑 15 分钟
```

放在每次 PR 上跑。改成定时：

```yaml
on:
  schedule:
    - cron: '0 2 * * *'
```

### 六、`runs-on: ubuntu-latest` 反复装环境

每次都从空机器开始（装 Python、装 Node、装数据库）。

自托管机器可以复用 —— 但要自己维护。

## 三、一个优化前后的对比

优化前：

```yaml
on:
  push:
    branches: ['**']
  pull_request:

jobs:
  测试:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ['3.9', '3.10', '3.11', '3.12']
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '${{ matrix.python-version }}' }
      - run: pip install -r requirements.txt
      - run: pytest
      - run: npx playwright test
```

每个组合约 22 分钟（含 E2E 15 分钟）× 4 = 88 分钟 / 次推送。

优化后：

```yaml
on:
  push:
    branches: [main]
    paths-ignore: ['**.md', 'docs/**']
  pull_request:
    branches: [main]

concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  测试:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    strategy:
      matrix:
        python-version: ['3.9', '3.12']
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: 'pip'
      - run: pip install -r requirements.txt
      - run: pytest

  E2E:
    if: github.event_name == 'schedule' || github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - run: npx playwright test
```

每个组合约 3 分钟 × 2 = 6 分钟（PR）+ 只取消保留最后一次。

## 四、按路径跳过

```yaml
on:
  push:
    paths:
      - 'src/**'
      - 'package.json'
      - 'package-lock.json'
```

**只有这些路径变了才跑。**

反过来更常用：

```yaml
on:
  push:
    paths-ignore:
      - '**.md'
      - 'docs/**'
      - '.gitignore'
      - 'LICENSE'
```

## 五、分阶段：快速失败先跑

```yaml
jobs:
  检查:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npx eslint .      # 20 秒
      - run: npx tsc --noEmit  # 30 秒

  测试:
    needs: 检查              # 检查过了才跑
    runs-on: ubuntu-latest
    steps:
      - run: pytest            # 3 分钟

  E2E:
    needs: 测试
    runs-on: ubuntu-latest
    steps:
      - run: npx playwright test    # 15 分钟
```

**先跑快的** —— 格式错了 20 秒就知道，不用等 15 分钟的 E2E。

## 六、自托管 runner 的取舍

```yaml
runs-on: [self-hosted, linux]
```

**优点**：

- 环境常驻（不用每次装依赖）：一次 3 分钟变 40 秒
- 不消耗 GitHub 额度
- 能访问内网数据库

**缺点**：

- 要维护（磁盘、更新、清理）
- **公开仓库的 PR 会在你的机器上跑任意代码**（安全风险）

**只用在对私有仓库**，而且最好给 runner 单独的机器/容器。

## 七、几个坑

### 一、`timeout-minutes` 没设

默认 6 小时。一个卡住的测试能耗掉你几天的额度。

```yaml
jobs:
  测试:
    timeout-minutes: 15
```

### 二、`actions/cache` 的额度也有限

每个仓库 10GB，超了按 LRU 淘汰。缓存太多反而频繁失效。

### 三、自托管 runner 的磁盘

```bash
df -h /
# 40G 用了 39G
```

每次 job 都留下工作目录，几个月就满了。

```bash
# 每周清一次
docker system prune -af
rm -rf /home/runner/_work/*
```

### 四、`paths-ignore` 和 `paths` 不能同时用

```yaml
on:
  push:
    paths: ['src/**']
    paths-ignore: ['**.md']      # 不能同时写
```

选一个。

## 八、一个检查清单

```
[ ] 只在需要的分支跑（不是 '**'）
[ ] 有 concurrency + cancel-in-progress
[ ] 有 timeout-minutes
[ ] 缓存了依赖（pip / npm）
[ ] 矩阵只测最低 + 最新
[ ] paths-ignore 跳过了文档改动
[ ] E2E 不在每次 PR 上跑
[ ] 快检查（lint）在慢检查（E2E）之前
[ ] 定期看 Billing 页面
```

## 九、一个反思

最早我配 CI 的思路是「越全越好」—— 四个 Python 版本、E2E 每次跑、所有分支。

一个月用了 3400 分钟（超了 1400），而且大部分运行是「改个错别字也跑一遍」。

优化之后每月约 400 分钟，反馈时间从 22 分钟降到 3 分钟。

**CI 的目标是「快速给出结论」，不是「跑完所有检查」。**
""",
    标签=["CI/CD", "成本", "优化"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_37.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
