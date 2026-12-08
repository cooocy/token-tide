# TokenTide 🌊

TokenTide 包含两个彼此独立的领域：AI 平台余额监控，以及 coding agent Token
使用量采集与查看。余额 Dashboard 当前支持 OpenRouter、DeepSeek、SiliconFlow、
xAI，以及实验性的 OpenCode Zen。

## 工程结构

```text
.
├── backend/      # FastAPI API、定时刷新和 MySQL 持久化
├── cli/          # 独立运行的本地数据采集工具
├── frontend/     # React + TypeScript + Vite
└── docs/plan/    # 实施计划
```

前后端位于同一 Git 仓库，但依赖、启动入口和部署生命周期彼此独立。

## 环境要求

- Python 3.12+
- Node.js 20+
- pnpm 10+
- MySQL 8+

## 后端

### 1. 创建数据库

```sql
CREATE DATABASE token_tide
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

创建独立数据库用户并只授予 `token_tide` 数据库所需权限。

### 2. 安装依赖

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -e '.[test]'
```

### 3. 配置

`application-example.yaml` 只用于说明配置结构。实际配置存放在远端配置仓库的：

```text
token-tide/application-{CONFIGURATION_TAIL}.yaml
```

启动时通过 Bookstore 下载到 `backend/application-{CONFIGURATION_TAIL}.yaml`。支持以下配置源：

```bash
# GitHub Raw
export BOOKSTORE_ENGINE=github
export BOOKSTORE_GITHUB_URL=https://raw.githubusercontent.com/<owner>/<repo>/main
export BOOKSTORE_GITHUB_TOKEN=<token>

# GitLab Repository Files API
export BOOKSTORE_ENGINE=gitlab
export BOOKSTORE_GITLAB_URL=https://gitlab.example/api/v4/projects/<id>/repository/files
export BOOKSTORE_GITLAB_TOKEN=<token>

# 阿里云 Codeup Files API
export BOOKSTORE_ENGINE=codeup
export BOOKSTORE_CODEUP_URL=https://openapi-rdc.aliyuncs.com/oapi/v1/codeup/organizations/<org>/repositories/<repo>/files
export BOOKSTORE_CODEUP_TOKEN=<token>
```

三组凭证只需配置当前 `BOOKSTORE_ENGINE` 对应的一组。下载失败、内容为空或 YAML 校验失败时，迁移和应用都会立即停止。运行时配置文件已被 Git 忽略。

首页平台顺序由 `providers.order` 控制，余额接口也会保持相同顺序。可以只列出需要
优先展示的平台，未列出的已启用平台会按默认顺序追加：

```yaml
providers:
  order:
    - opencode
    - xai
    - openrouter
```

未配置 `order` 时，默认顺序为 OpenRouter、DeepSeek、SiliconFlow、xAI、OpenCode。
列表中的已禁用平台会被忽略；未知平台名或重复项会导致配置校验失败。

Token Usage 上报接口必须配置独立的 Bearer Token；缺失或为空会阻止服务启动：

```yaml
token-usage:
  auth-token: replace-with-a-long-random-token
  model-mapping:
    "anthropic/Claude-Sonnet-4-20250514": claude-sonnet-4
    "Claude-Sonnet-4": claude-sonnet-4
```

`model-mapping` 可选，使用全局、大小写敏感的原始 model 名精确匹配。多个原始名可以
映射到同一个展示名；未命中的名称保持原样。数据库始终保存采集到的原始名称，mapping
只在查询聚合后应用，因此修改 mapping 不需要迁移或回填历史数据，重启服务后生效。

每个平台可以独立配置可选的 HTTP/HTTPS 代理。例如仅让 xAI 的服务端请求经过本地代理：

```yaml
providers:
  xai:
    enabled: true
    api-key: replace-me
    base-url: https://management-api.x.ai
    proxy-url: http://127.0.0.1:3128
    team-id: replace-me
```

`proxy-url` 省略或设为 `null` 时直连。代理只影响所属 Provider 的余额 API 请求，不影响其他 Provider 或远端配置下载。

OpenCode Zen 尚未提供支持 API Key 鉴权的公开余额接口。TokenTide 的实验性接入使用
OpenCode Web Dashboard 内部 billing RPC，需要登录 Cookie 和 Workspace ID：

```yaml
providers:
  opencode:
    enabled: true
    auth-cookie: auth=replace-me
    workspace-id: wrk_01EXAMPLE
    base-url: https://opencode.ai
    proxy-url: null
```

- `auth-cookie` 支持直接填写 Cookie value、单枚 `auth=...` / `__Host-auth=...`
  Cookie，或包含认证 Cookie 的完整 Cookie Header；发送前只保留认证 Cookie。
- `workspace-id` 可从 OpenCode Workspace 页面 URL 中取得。
- 启用时 `base-url` 必须为 `https://opencode.ai`，请求不跟随跳转，防止 Cookie
  被发送到其他主机。
- OpenCode 当前登录 Session 的名义有效期是 365 天，但退出登录、清理 Cookie、
  服务端撤销或密钥轮换都可能使其提前失效。
- 该 RPC 没有公开稳定性保证；若 function ID 或响应格式变化，刷新会安全失败并保留
  最后一次成功余额。

### 4. 迁移与启动

```bash
export CONFIGURATION_TAIL=local
.venv/bin/alembic upgrade head
.venv/bin/token-tide
```

也可以使用：

```bash
CONFIGURATION_TAIL=local ./start.sh
```

`start.sh` 会创建或复用 `.venv`、更新安装 TokenTide、下载配置、执行数据库迁移、安全停止旧进程并以后台进程重新启动。默认 Python 路径为 `/opt/python/3.12.13/bin/python3`，其他安装位置可通过 `PYTHON_BIN` 指定：

```bash
CONFIGURATION_TAIL=local \
PYTHON_BIN=/path/to/python3 \
./start.sh
```

运行时 PID 保存在 `backend/run/token-tide.pid`。应用、Uvicorn、安装和迁移日志分别写入 `backend/logs/app.log`、`uvicorn.log`、`install.log` 和 `alembic.log`；Python 日志按单文件 20 MiB、保留 10 份滚动。

APScheduler 当前运行在 Web 进程内。生产环境只能启动一个后端 Worker，否则每个 Worker 都会执行定时刷新。

### API

```text
GET  /
GET  /balances
GET  /balances/{provider}/history
POST /refresh
POST /refresh/{provider}
GET  /token-usage/overview
GET  /token-usage/calendar
GET  /token-usage/summary
GET  /token-usage/totals
GET  /token-usage/card.svg
GET  /token-usage/{tool}/checkpoint
POST /token-usage/{tool}/events/batch
```

历史接口支持：

```text
currency
start-time
end-time
limit        # 默认 100，最大 1000
```

Token Usage 汇总接口公开读取，支持：

```text
tool                       # 可选：claude、codex、opencode 或 pi
start-time                 # 必填，包含时区
end-time                   # 必填，包含时区；查询区间右侧不包含
timezone-offset-minutes    # 必填，本地时间相对 UTC 的分钟偏移
timezone                   # 可选，IANA 时区；按历史日期日界线聚合时建议传入
```

查询跨度最大 31 天。响应包含区间总量、Token 类型明细、各工具汇总、按查看者本地
日历日聚合的连续趋势，以及模型用量排行；模型项使用 `model`、`event_count` 和
`total_tokens` 字段。`total_tokens` 是独立统计字段，输入、输出、
缓存和推理 Token 仅作明细展示，不保证相加后等于总量。汇总接口不返回原始事件；
checkpoint 与批量上报接口仍要求 Token Usage Bearer Token。

Token Usage 总计接口同样公开读取，仅接受可选的 `tool` 参数。它使用数据库聚合统计
全部历史事件，返回累计请求数、`total_tokens` 和各 Token 类型明细，不返回每日趋势
或模型排行，也不受 31 天查询跨度限制。

Token Usage 日历接口公开读取，支持：

```text
start-date    # 必填，包含的本地起始日期，YYYY-MM-DD
end-date      # 必填，包含的本地结束日期，YYYY-MM-DD
timezone      # 必填，IANA 时区，例如 Asia/Shanghai
```

查询最多覆盖 371 个自然日。接口按所选时区的日界线在数据库聚合，返回零值补齐的每日
请求数、`total_tokens` 和从最早数据年份到当前年份的 `available_years`；它不返回原始
事件或工具明细。

### GitHub Profile 用量仪表

`GET /token-usage/card.svg` 返回可直接嵌入 GitHub Profile README 的 `720×220`
动态 SVG。卡片展示所选区间的 Token 总量、今日用量、请求数、每日趋势和工具占比。
接口公开读取，支持：

```text
period     # 7d 或 30d，默认 7d
tool       # all、claude、codex、opencode 或 pi，默认 all
theme      # dark 或 light，默认 dark
timezone   # IANA 时区，默认 Asia/Shanghai
```

将下方的域名和站点路径替换为实际部署地址，即可随 GitHub 深浅主题自动选择卡片：

```html
<a href="https://token-tide.example.com/token-tide/usage?view=analysis&amp;period=7d&amp;tool=all">
  <picture>
    <source
      media="(prefers-color-scheme: dark)"
      srcset="https://token-tide.example.com/api/token-usage/card.svg?period=7d&amp;tool=all&amp;theme=dark&amp;timezone=Asia%2FShanghai"
    >
    <source
      media="(prefers-color-scheme: light)"
      srcset="https://token-tide.example.com/api/token-usage/card.svg?period=7d&amp;tool=all&amp;theme=light&amp;timezone=Asia%2FShanghai"
    >
    <img
      alt="My AI coding Token usage"
      src="https://token-tide.example.com/api/token-usage/card.svg?period=7d&amp;tool=all&amp;theme=dark&amp;timezone=Asia%2FShanghai"
      width="720"
      height="220"
    >
  </picture>
</a>
```

SVG 响应缓存十分钟，不包含脚本、外部字体或外部图片。无数据时仍会返回完整的
`0 Tokens` 仪表，而不是破损图片。

金额在写入数据库前按四舍五入保留 2 位小数，接口统一以固定 2 位的十进制字符串返回。
`GET /balances` 的当前余额来自每个平台、币种最新的 `balance_snapshot`。
`GET /balances/{provider}/history` 只查询 `balance_change_event`，响应中的 `events`
包含：

```text
id
currency
previous_amount
current_amount
change_amount
change_type        # INITIAL、SUPPLY 或 CONSUMPTION
occurred_at
```

首次建立余额基线时生成 `INITIAL`，其 `previous_amount` 和 `change_amount` 为 `null`，
不计入补给或消耗。后续余额增加生成 `SUPPLY`，余额减少生成 `CONSUMPTION`，余额未变
仍会保留 snapshot，但不会生成事件。历史页使用事件展示区间汇总和阶梯图。

## Token Usage 采集器

`cli/token_usage_collector.py` 是独立的单次同步 CLI。它从服务端回查 Claude Code、
Codex、OpenCode 和 Pi 各自的 cursor，增量读取本地日志并批量上报。首次运行会同步全部
现存历史：

```bash
TOKEN_TIDE_BASE_URL=https://token-tide.example.com/api \
TOKEN_TIDE_TOKEN_USAGE_TOKEN=replace-with-the-server-token \
python3 cli/token_usage_collector.py
```

默认每批最多上报 500 条，可通过 `--batch-size` 调小；`--timeout-seconds` 控制请求
超时。脚本默认将整体开始、每个 Tool 的结果和最终汇总写到 stderr；`-v` 会进一步
显示 cursor 回查、扫描结果及每批上传的 created/updated/unchanged。成功批次中的
事件写入与 cursor 更新在服务端同一事务完成，失败重试不会重复计数。

完整但不合法的本地记录以单行 JSON 输出到 stdout，并在输出后跳过。每行只包含
`tool`、`occurred_at`、`source`、`position` 和 `error`，不包含完整原始 JSON；
无法读取原始请求时间时 `occurred_at` 为 `null`。运行状态和网络错误写 stderr。
未完成的 JSONL 尾行不会推进 cursor，会在下次运行时继续读取。

可通过以下变量覆盖本地数据目录：

```text
CLAUDE_CONFIG_DIR
CODEX_HOME
OPENCODE_DATA_DIR
PI_CODING_AGENT_DIR
PI_CODING_AGENT_SESSION_DIR
```

Pi 默认从 `~/.pi/agent/sessions/` 递归读取 Session JSONL。目录解析优先使用
`PI_CODING_AGENT_SESSION_DIR`，其次读取 `PI_CODING_AGENT_DIR/settings.json` 中的
`sessionDir`，最后使用 `PI_CODING_AGENT_DIR/sessions`。相对 `sessionDir` 按 Pi 配置
目录解析；仅通过 Pi 的 `--session-dir` 指定自定义目录时，也需要为采集器设置
`PI_CODING_AGENT_SESSION_DIR`。

Pi 的普通 Assistant、上下文压缩、分支摘要和带 `usage` 的 Tool Result 都计入总量。
普通响应使用日志内的 Provider/Model，摘要沿用当时的 Session 模型；工具内部调用没有
明确模型元数据时归入 `pi-internal`，避免错误归给当前模型。Pi fork/clone 复制的历史
Entry 使用稳定来源 ID 去重，不会重复累计。

采集器完成当前增量后退出，可由 cron 周期执行；不要并发运行多个实例。CLI 不依赖
后端 wheel，Token Usage 领域也不依赖余额功能。本次新增 Pi 不增加后端配置项或
Alembic migration；部署时需要同步更新 Backend、Frontend 和执行采集器的 CLI 文件。

## 前端

前端提供余额看板、余额历史和 Token 用量查看页。Token 用量按今日、日历、总计、用量
分析排列；分析视图默认查看最近 7 天，可切换今天、30 天以及 Claude、Codex、OpenCode、
Pi 单个工具。日历视图按浏览器本地日界线连续展示 53 周 Token 活跃度，支持年份切换；
当前年份以今天为终点，历史年份以 12 月 31 日为终点，跨年窗口无缝衔接真实数据，并在
日历下方展示选中日期的 Token、工具和模型明细。

```bash
cd frontend
cp .env.example .env.local
pnpm install
pnpm dev
```

开发服务器默认把 `/api` 代理到 `http://127.0.0.1:8800`，转发时会移除 `/api` 前缀。独立部署时将 `VITE_API_BASE` 指向后端公开地址，反向代理使用的外部路径前缀不进入 Python Router。

### PWA

生产构建会生成 Web App Manifest 和 Service Worker。通过 HTTPS 部署后，支持的浏览器会在地址栏或系统菜单中提供安装入口；本地开发可通过 `localhost` 验证。安装后的应用以独立窗口启动，新版本发布后由 Service Worker 自动更新。

Service Worker 只预缓存页面外壳和构建产物，不缓存余额、历史或使用量 API 响应。
断网时可以打开已经访问过的应用页面，但数据请求会明确失败，不会把旧数据当作当前
结果展示。

## GitHub Docker CI

推送到 `main` 时，[Docker CI](.github/workflows/docker-ci.yml) 在 GitHub 托管 Runner 上并行构建并推送后端和前端镜像。此流程不部署应用、不启动容器，也不执行数据库迁移；本地无需安装 Docker。

仓库地址和命名空间由 [`.github/docker-registry.json`](.github/docker-registry.json) 指定。当前发布到阿里云容器镜像服务（ACR）：

```text
crpi-m1p0mr7c5xdgohrd.cn-shanghai.personal.cr.aliyuncs.com/ns00/token-tide-backend:20261208-a1b2c3d
crpi-m1p0mr7c5xdgohrd.cn-shanghai.personal.cr.aliyuncs.com/ns00/token-tide-frontend:20261208-a1b2c3d
```

在 ACR 控制台确认 `ns00` 下已创建这两个仓库，并使用「访问凭证」页面中的镜像登录用户名和固定密码设置下述 Secrets。

标签格式为 `YYYYMMDD-<git-short-sha>`：日期按北京时间（`Asia/Shanghai`）从提交者时间计算，不取工作流运行日期。重跑同一提交会使用相同标签，不发布 `latest`。

- **GHCR**：`host` 为 `ghcr.io`，使用 GitHub Actions 自动提供的 `GITHUB_TOKEN`。如果同名包已存在，请在包的 **Manage Actions access** 中给本仓库授予写权限。
- **其他仓库**：修改 `host`（例如 `registry.example.com:5000`，不含协议或路径）和 `namespace`（例如 `my-team`）。在仓库的 **Settings → Secrets and variables → Actions** 中添加 `DOCKER_REGISTRY_USERNAME` 和 `DOCKER_REGISTRY_TOKEN`；凭证只用于构建完成后的登录和推送。
- **Docker Hub**：设置 `host` 为 `docker.io`，`namespace` 为 Docker Hub 用户名或组织名，在上述 Secrets 中填写 Docker Hub 用户名和有推送权限的访问令牌。

后端镜像使用 Python 3.12，将短提交哈希注入 `TOKEN_TIDE_COMMIT`。容器启动时提供 `CONFIGURATION_TAIL` 和所选 Bookstore 的环境变量，并确保数据库可达。容器先执行 `alembic upgrade head`，成功后才启动 `token-tide`；镜像声明的容器端口为 `8080`（`EXPOSE` 不会改变监听端口）。部署镜像时请在远端配置中将 `server.host` 设为 `0.0.0.0`、`server.port` 设为 `8080`；本地配置示例仍使用 `8800`。

前端镜像使用 Node.js 22 和 `pnpm@10.14.0` 构建（当前项目未提交 pnpm 锁文件），由 Nginx 在 `80` 端口提供静态文件，页面路由回退到 `index.html`。镜像构建不读取或复制 `.env*`。前端使用同源 `/api`：部署时让前置反向代理将 `/api` 和 `/api/*` 转发到后端并移除 `/api` 前缀，其余路径转发到前端容器。前端 Nginx 本身不代理 API。

## 刷新行为

- 后端启动后异步刷新一次全部已启用平台
- 定时任务按照配置 cron 刷新
- 后端保留手动刷新接口用于兼容，前端页面不主动触发刷新
- 全量刷新并发执行，单个平台失败不会阻断其他平台
- 失败不会删除或覆盖最后一次成功余额
- 不自动重试，也不自动清理历史快照或余额变动事件

## 安全边界

- API Key 和 OpenCode 登录 Cookie 只从后端配置读取
- API Key、Cookie、客户标识和平台原始响应不写入数据库、不返回前端、不输出日志
- 除实验性的 OpenCode Provider 外，不使用网页登录 Cookie 或调用私有接口
- OpenCode Cookie 是完整登录凭证，远端配置仓库必须限制访问，禁止提交到本仓库

## Python 服务规范

后续修改后端前，请阅读仓库根目录的 `python_server_convention.md`。服务器通过普通 wheel 安装运行；源码发生变化后需要重新执行 `pip install --upgrade`，不能依赖工作目录直接导入源码。
