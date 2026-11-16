# -*- coding: utf-8 -*-
"""第二十六批：补 CI/CD / Git / Linux / TypeScript / Vue3。"""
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


# ══════════════ CI/CD（6 → 9）
加(
    "CI 的缓存：配对了快十倍",
    "ci-cd",
    "2025-12-10",
    r"""
每次 CI 都重新装依赖，浪费时间和额度。

## 一、先看现状

```yaml
- run: pip install -r requirements.txt      # 90 秒
- run: npm ci                              # 75 秒
- run: npm run build                       # 60 秒
```

225 秒，其中 165 秒在装依赖。

## 二、Python 的缓存

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: '3.12'
    cache: 'pip'
```

`setup-python` 内置了 pip 缓存。键是 `requirements.txt` 的哈希 —— 依赖没变就复用。

90 秒 → 8 秒。

手动配（更灵活）：

```yaml
- uses: actions/cache@v4
  with:
    path: ~/.cache/pip
    key: pip-${{ hashFiles('requirements.txt') }}
    restore-keys: |
      pip-
```

`restore-keys` 是「找不到精确匹配时用前缀匹配的旧缓存」—— 改了依赖也能用上一版的部分缓存。

## 三、Node 的缓存

```yaml
- uses: actions/setup-node@v4
  with:
    node-version: '20'
    cache: 'npm'
```

键是 `package-lock.json` 的哈希。

用 pnpm：

```yaml
- uses: pnpm/action-setup@v4
  with:
    version: 9

- uses: actions/setup-node@v4
  with:
    node-version: '20'
    cache: 'pnpm'

- run: pnpm install --frozen-lockfile
```

## 四、构建产物也能缓存

```yaml
- uses: actions/cache@v4
  with:
    path: dist
    key: 构建-${{ hashFiles('src/**', 'package-lock.json') }}
```

**代码没变就跳过构建** —— 但要注意「环境变量变了产物也应该变」。

键里加上环境相关的哈希：

```yaml
key: 构建-${{ hashFiles('src/**') }}-${{ hashFiles('.env.production') }}
```

## 五、几个常见的坑

### 一、缓存了 `node_modules`

```yaml
# 错
path: node_modules
```

`node_modules` 有几万个文件，压缩和解压比重新装还慢。

**缓存「下载缓存目录」**（`~/.npm`、`~/.cache/pip`），不是缓存「装好的结果」。

### 二、lock 文件没提交

```yaml
cache: 'npm'      # 找不到 package-lock.json，缓存不生效
```

`setup-node` 的 `cache` 依赖 lock 文件。没提交的话它会在日志里警告：

```
Warning: Either 'package-lock.json' or 'yarn.lock' was not found.
```

### 三、键设计不当导致永不命中

```yaml
key: deps-${{ github.run_id }}      # 每次都不同，永远不命中
```

键要基于「输入内容」的哈希，不是「运行 ID」。

### 四、缓存过期不清

GitHub Actions 的缓存**7 天不用就删**，而且总容量有上限（每个仓库 10GB），超了会按 LRU 淘汰。

定期清理：

```bash
gh cache list
gh cache delete 键
```

## 六、一个完整的配置

```yaml
name: 测试与部署

on:
  push:
    branches: [main]
  pull_request:

jobs:
  测试:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
          cache: 'pip'

      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: 'npm'

      - name: 装后端依赖
        run: pip install -r requirements.txt

      - name: 装前端依赖
        run: npm ci

      - name: 跑后端测试
        run: python manage.py test

      - name: 前端类型检查
        run: npm run type-check

      - name: 前端构建
        run: npm run build

      - name: 保存构建产物
        uses: actions/upload-artifact@v4
        with:
          name: 前端产物
          path: dist/
          retention-days: 3
```

`upload-artifact` 让后续 job 能拿到产物，不用重复构建。

## 七、实测对比

| | 无缓存 | 有缓存 |
|---|---|---|
| pip install | 90s | 8s |
| npm ci | 75s | 12s |
| 构建 | 60s | 60s |
| **合计** | **225s** | **80s** |

大约快 3 倍。

如果前端构建也能跳过（产物缓存命中）：

| | 有依赖缓存 | + 产物缓存 |
|---|---|---|
| 合计 | 80s | 25s |

## 八、缓存的边界

**不该缓存**：

- 测试数据库（每次要干净状态）
- 编译产物但环境变量会变（可能用到旧配置）

**该缓存**：

- 包管理器的下载缓存
- 构建工具的中间产物（webpack 的 `.cache`、tsc 的 `.tsbuildinfo`）

## 九、一个反思

早期我觉得「CI 慢就慢吧，反正不用我等着」。

后来一次改一行代码，CI 跑了 7 分钟，我在那儿盯着。加上缓存变 80 秒之后，推送完就去干别的，回来结果已经好了。

**CI 的速度影响「你愿不愿意频繁提交」。** 慢的 CI 会让人攒一堆改动一起推 —— 那时候出问题更难定位。
""",
    标签=["CI/CD", "缓存", "优化"],
)

加(
    "多环境部署：测试、预发、生产怎么管",
    "ci-cd",
    "2025-12-18",
    r"""
直接推生产风险大。加一层「预发」，出问题在预发就拦住。

## 一、三个环境

| 环境 | 用途 | 数据 | 谁能访问 |
|---|---|---|---|
| 开发 | 本地调试 | 假数据 | 开发者 |
| 测试 | 集成验证 | 测试数据 | 团队 |
| 预发 | 上线前最后验证 | **生产数据副本** | 团队 |
| 生产 | 线上 | 真实数据 | 所有人 |

小项目可以省掉测试，但**预发很重要** —— 它和生产用一样的配置，只有数据是副本。

## 二、配置怎么区分

```python
# settings/base.py —— 公共
INSTALLED_APPS = [...]
MIDDLEWARE = [...]

# settings/dev.py
from .base import *
DEBUG = True
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': 'db.sqlite3'}}

# settings/prod.py
from .base import *
DEBUG = False
ALLOWED_HOSTS = ['商店.example.com']
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'HOST': os.environ['DATABASE_HOST'],
        'PASSWORD': os.environ['DATABASE_PASSWORD'],
    }
}
```

用哪个：

```bash
DJANGO_SETTINGS_MODULE=站点.settings.prod python manage.py migrate
```

或者用环境变量区分（更省事）：

```python
# settings.py
import os

环境 = os.environ.get('ENV', 'dev')

DEBUG = 环境 == 'dev'

if 环境 == 'dev':
    DATABASES = {'default': {..., 'NAME': '商店'}}
else:
    DATABASES = {'default': {..., 'HOST': os.environ['DATABASE_HOST']}}
```

## 三、前端环境变量

```
.env.development     VITE_接口地址=http://127.0.0.1:8000
.env.staging         VITE_接口地址=https://预发.example.com
.env.production      VITE_接口地址=
```

```bash
npm run build -- --mode staging
```

`--mode staging` 会加载 `.env.staging`。

**只有 `VITE_` 开头的会暴露给前端。**

## 四、CI 里的环境选择

```yaml
jobs:
  部署测试:
    if: github.ref == 'refs/heads/develop'
    environment: 测试
    steps:
      - run: ./部署.sh --环境 测试

  部署预发:
    if: github.ref == 'refs/heads/main'
    environment: 预发
    steps:
      - run: ./部署.sh --环境 预发

  部署生产:
    needs: 部署预发
    if: github.ref == 'refs/heads/main'
    environment: 生产
    steps:
      - run: ./部署.sh --环境 生产
```

GitHub 的 `environment` 可以配：

- 各自独立的 Secrets
- 需要审批（合入 main 后要人点一下才部署生产）
- 环境保护规则（比如只允许 main 分支）

## 五、数据同步

预发要用生产数据副本（脱敏）：

```bash
# 1. 从生产 dump
ssh 生产 "mysqldump --single-transaction 商店" | gzip > 生产备份.sql.gz

# 2. 脱敏（重要！）
python 脱敏.py 生产备份.sql.gz > 脱敏后.sql

# 3. 导到预发
gunzip < 脱敏后.sql | mysql -h 预发 -u 商店 -p 商店
```

`脱敏.py` 的核心：

```python
import re

替换们 = [
    (r"1[3-9]\d{9}", "13800000000"),                     # 手机号
    (r"[\w.+-]+@[\w-]+\.[\w.]+", "user@example.com"),    # 邮箱
    (r"\d{18}|\d{17}X", "110101199001011234"),           # 身份证
]

for 行 in 输入:
    for 模式, 替换 in 替换们:
        行 = re.sub(模式, 替换, 行)
    输出.write(行)
```

**预发环境不能有真实手机号和身份证。** 万一泄露，是数据事故。

## 六、域名和 HTTPS

```
商店.example.com          生产
预发.example.com          预发
测试.example.com          测试
```

三个都用 HTTPS。预发用独立的证书：

```bash
certbot --nginx -d 预发.example.com
```

或者用通配符证书：

```bash
certbot --nginx -d example.com -d *.example.com     # 需要 DNS 验证
```

## 七、数据库迁移的顺序

**迁移必须先于代码上线**（新代码可能依赖新字段）。

```
1. 预发跑迁移 → 验证
2. 生产跑迁移（此时旧代码还在跑，要保证兼容）
3. 部署新代码
```

所以迁移要「向后兼容」：

```python
# 加字段：给默认值，旧代码不受影响
新字段 = models.CharField(max_length=20, default='')

# 删字段：分两步（先代码不用，再删字段）
```

## 八、回滚

```bash
./部署.sh --回滚      # 回到上一个版本
```

代码能秒回滚，**数据库不能**。所以：

- 迁移要能「向前兼容」（新代码跑在旧库上也不崩）
- 或者迁移前备份，回滚时一起恢复

## 九、一个实际的流程

```
开发 → 推 develop 分支
  → CI 跑测试
  → 自动部署测试环境
  → 团队验证

合入 main
  → CI 跑测试
  → 自动部署预发
  → 预发验证（人工）
  → 点「批准」
  → 部署生产
  → 健康检查
  → 失败自动回滚
```

## 十、几个坑

### 一、环境变量搞混

测试环境的数据库密码配成了生产的 —— 测试跑一次清空了生产数据。

**防护**：

```python
if 环境 != 'dev' and '测试' in DATABASES['default']['NAME']:
    raise SystemExit('数据库名不匹配，拒绝启动')
```

生产环境启动时检查「数据库名里不能有 test」。

### 二、预发和生产的配置不同

「预发好的，生产出问题」—— 因为预发的 `.env` 和生产不一样。

**定期比对**：

```bash
diff <(ssh 预发 cat /var/www/商店/.env | sort) \
     <(ssh 生产 cat /var/www/商店/.env | sort)
```

除了地址和密码，其他应该一致。

### 三、测试环境被当生产用

有人把测试环境的地址发给客户。

**防护**：测试环境加一个明显的横幅：

```python
if 环境 == '测试':
    MIDDLEWARE.insert(0, '商店.middleware.测试横幅')

# 或者在模板里
{% if 环境 == '测试' %}
<div class="环境横幅">⚠️ 这是测试环境</div>
{% endif %}
```

## 十一、一个反思

最早我只有「本地」和「线上」两个环境 —— 本地测好直接上线。

出过两次问题：一次是漏了迁移，一次是生产的 `.env` 少配了一项。

加了预发环境之后，这两类问题都能提前发现。代价是多一台服务器和一套部署流程，但对「别人在用」的项目值得。
""",
    标签=["CI/CD", "环境", "部署"],
)

加(
    "CI 的一次完整流程：从提交到上线",
    "ci-cd",
    "2025-12-28",
    r"""
一个功能从写完到用户能用，中间发生了什么。

## 一、本地

```bash
git checkout -b 功能/优惠券
# ... 写代码
npm run type-check && npm run test && npm run build
git add -A
git commit -m "优惠券：支持满减和折扣两种规则"
git push -u origin 功能/优惠券
```

提交前跑一遍检查 —— 别让 CI 帮你发现低级错误。

## 二、开 PR

GitHub 上开 Pull Request，触发 CI：

```yaml
name: PR 检查

on:
  pull_request:
    branches: [main]

jobs:
  检查:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.12', cache: 'pip' }
      - uses: actions/setup-node@v4
        with: { node-version: '20', cache: 'npm' }

      - run: pip install -r requirements.txt
      - run: npm ci

      - name: 后端测试
        run: python manage.py test

      - name: 前端类型检查
        run: npm run type-check

      - name: 前端测试
        run: npm run test

      - name: 构建
        run: npm run build
```

PR 页面底部显示：

```
✓ 检查 — 2m 14s
```

失败的话点进去看日志。

## 三、代码审查

CI 过了不代表代码好。人工看一遍：

```markdown
## 这个 PR 做了什么
优惠券支持两种规则：满减、折扣。
改了 商品/、订单/、新增 优惠券/。

## 怎么测
1. 后台建一张「满 100 减 10」的券
2. 加购 120 元商品
3. 结算页应显示可用券，选中后合计 110
4. 下单后券变成「已使用」

## 注意
`订单/状态机.py` 里加了「用券」这一步，
所有下单路径都要经过它。
```

**PR 描述写清「怎么测」** —— 审查的人能照着验一遍。

## 四、合入 main

CI 再跑一遍（main 分支的检查），然后：

```yaml
name: 部署

on:
  push:
    branches: [main]

jobs:
  测试:
    runs-on: ubuntu-latest
    steps: [...]

  部署:
    needs: 测试
    runs-on: ubuntu-latest
    environment: 生产
    steps:
      - name: SSH 部署
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.主机 }}
          username: ${{ secrets.用户名 }}
          key: ${{ secrets.私钥 }}
          script: |
            cd /var/www/商店
            git pull
            ./部署.sh
```

## 五、部署脚本里做什么

```bash
#!/bin/bash
set -euo pipefail

上一版本=$(readlink -f /var/www/商店/current)
时间戳=$(date +%Y%m%d-%H%M)
新目录=/var/www/商店/releases/$时间戳

echo "=== 1. 备份 ==="
mysqldump --single-transaction 商店 | gzip > /var/backups/部署前-$时间戳.sql.gz

echo "=== 2. 拉代码 ==="
mkdir -p "$新目录"
git -C "$新目录" clone --depth 1 git@github.com:我/商店.git .

echo "=== 3. 装依赖 ==="
cd "$新目录"
python -m venv venv
./venv/bin/pip install -q -r requirements.txt

echo "=== 4. 迁移 ==="
./venv/bin/python manage.py migrate --noinput

echo "=== 5. 前端构建 ==="
npm ci --silent
npm run build --silent

echo "=== 6. 收集静态 ==="
./venv/bin/python manage.py collectstatic --noinput

echo "=== 7. 切换 ==="
ln -sfn "$新目录" /var/www/商店/current
sudo systemctl restart 商店

echo "=== 8. 健康检查 ==="
for i in {1..10}; do
  if curl -sf http://127.0.0.1:8000/健康检查/ > /dev/null 2>&1; then
    echo "部署成功：$时间戳"
    ls -t /var/www/商店/releases/ | tail -n +6 | xargs -I{} rm -rf /var/www/商店/releases/{}
    exit 0
  fi
  sleep 2
done

echo "=== 健康检查失败，回滚 ==="
ln -sfn "$上一版本" /var/www/商店/current
sudo systemctl restart 商店
exit 1
```

## 六、GitHub 上看到什么

```
✓ 测试 — 2m 14s
✓ 部署 — 1m 48s
  ✓ 备份
  ✓ 拉代码
  ✓ 装依赖
  ✓ 迁移
  ✓ 前端构建
  ✓ 收集静态
  ✓ 切换
  ✓ 健康检查
```

每一步有输出，出问题能定位。

## 七、出问题怎么回滚

### 情况一：健康检查自动回滚了

```
=== 健康检查失败，回滚 ===
✗ 部署 — 1m 52s
```

看日志找原因，修好重新推。

### 情况二：上线后才发现问题

```bash
ssh 生产
cd /var/www/商店
ls releases/
# 20261228-1030  20261227-1800  20261227-0900

ln -sfn releases/20261227-1800 current
sudo systemctl restart 商店
```

30 秒回退。

### 情况三：迁移已经跑了，代码回滚不了

```bash
# 恢复部署前的备份
gunzip < /var/backups/部署前-20261228-1030.sql.gz | mysql 商店
```

所以备份要在「迁移之前」做。

## 八、几个实践建议

### 一、小步提交

一次改 20 个文件、500 行，审查很难看清楚。改成 5 个小 PR，每个改一点。

### 二、PR 不要超过 400 行

超过之后审查质量急剧下降（「太长了，看着没问题就合吧」）。

### 三、main 分支保护

```
Settings → Branches → Add rule
✓ Require a pull request before merging
✓ Require status checks to pass
✓ Require approvals: 1
```

不让直接推 main。

### 四、部署前打 tag

```bash
git tag -a v1.2.0 -m "优惠券功能"
git push --tags
```

出问题时能说「v1.1.0 是好的」，也能从 tag 重建。

### 五、每次部署记一笔

```markdown
# 部署记录

## 2026-12-28 10:30  v1.2.0
- 优惠券功能
- 订单状态机加了「用券」步骤

## 2026-12-27 18:00  v1.1.2
- 修复商品列表分页越界
```

出问题时能快速定位「哪次部署开始的」。

## 九、一个反思

最早我的「部署」是：

```bash
ssh 生产
cd /var/www/商店
git pull
sudo systemctl restart 商店
```

没有备份、没有健康检查、没有回滚方案。

一次 `git pull` 拉到一半断网，代码变成半新半旧，服务起不来。花了两小时手工恢复。

现在的流程每一步都有保护。**流程的价值在出问题时体现 —— 平时觉得「多此一举」。**
""",
    标签=["CI/CD", "流程", "部署"],
)

输出 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_清单_26.json")
with open(输出, "w", encoding="utf-8") as f:
    json.dump(清单, f, ensure_ascii=False, indent=2)

print(f"生成 {输出}  共 {len(清单)} 篇")
总 = 0
for 项 in 清单:
    字 = len(re.sub(r"\s", "", 项["正文"]))
    总 += 字
    print(f"  {项['日期']}  {项['分类']:12} {字:5}字  {项['标题']}")
print(f"\n共 {总} 字")
