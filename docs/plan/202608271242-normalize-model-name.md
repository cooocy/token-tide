# 模型名归一化（后端归一 + GROUP BY normalize_model + 纯函数）

日期：2026-08-27 12:42
范围：`backend/token_tide/token_usage` + 新 Alembic 迁移 + 独立清洗脚本 + 后端测试 + 前端 `tokenUsage.ts` / `TokenUsagePage.tsx`

## 背景与问题

`token_usage` 把各 tool 采集到的原始 `model` 字符串直接存入 `token_usage_event.model`，
再按该列 `GROUP BY` 聚合。不同 provider 的 model 命名存在大小写、日期版本后缀、`/` 前缀
等差别，导致同一模型被拆成多行。前端 `normalizeModelUsage` 仅做客户端兜底合并，归一规则
弱（只去 `/` 前缀），覆盖不到大小写/日期后缀。

## 决策（已确认）

1. 归一统一在后端做。
   1.1 DB 增加 `normalize_model` 列，存归一后的模型名。
   1.2 DB 原始 `model` 列保持不变。
   1.3 增加数据清洗脚本（独立、可重跑），与 migration 共用同一归一函数。
   1.4 返回结果用 `normalize_model` 字段；后端直接 `GROUP BY normalize_model` 聚合为单行。
       API 仅返回 `normalize_model`，不再返回原始 `model`（原始名保留在 DB 供追溯）。
2. 前端 `normalizeModelUsage` rename 为 `aggregateModelUsage`：只按 `normalize_model` 做
   sum + 排序，不做归一（删除前端 `normalizeModelName`）。
3. 后端归一逻辑提取为纯函数 `normalize_model_name`，便于后续接入 mapping。

命名约定：DB 列、SQLAlchemy 属性、API 字段、TS 字段统一 `normalize_model`；归一纯函数名
`normalize_model_name`。

## 归一规则（单一来源：`normalize_model_name`）

`backend/token_tide/token_usage/normalization.py` 导出：

```python
def normalize_model_name(model: str) -> str
```

步骤：`strip()` → 取最后一个 `/` 之后部分（去 OpenRouter 风格前缀；为空则回退用原串）→
`lower()` → 去末尾日期版本后缀 `re.sub(r"-\d{8}$", "", name)` → `strip()`。

| 输入 | 归一结果 |
| --- | --- |
| `gpt-5` / `GPT-5` | `gpt-5` |
| `claude-sonnet-4-20250514` | `claude-sonnet-4` |
| `anthropic/claude-sonnet-4` | `claude-sonnet-4` |
| `Claude-Sonnet-4` | `claude-sonnet-4` |
| `glm-5.2` / `deepseek-v4-flash` | 不变 |

后续接入 mapping：函数扩展为「先查 mapping 表、回退轻量规则」，签名与调用方不变。

## 数据流

- 写入：`collector` 仍产原始 `model` → `ingest` → `_new_event` 同时写 `model` 与
  `normalize_model=normalize_model_name(value.model)`；`_update_event` 同步重算；
  `_event_changed` 不比较 `normalize_model`（派生值）。
- 读取：`overview`/`summary` 直接 `GROUP BY normalize_model` 聚合为单行；API 仅返回
  `normalize_model`。

## 具体改动

### 后端

1. `token_usage/normalization.py`（新）：`normalize_model_name` 纯函数。
2. `token_usage/models.py`：`TokenUsageEventModel` 增
   `normalize_model: Mapped[str] = mapped_column(String(255), nullable=False)`。
3. `token_usage/schemas.py`：`TokenUsageModelSummary` 移除 `model` 字段，改为
   `normalize_model: str`（+ `event_count`、`total_tokens`）。`TokenUsageEventInput`
   不加 `normalize_model`（输入仅原始 `model`，归一入库算）。
4. `token_usage/service.py`：`_new_event` 设 `normalize_model`；`_update_event` 同步；
   `overview()` 的 model_statement 改 `group_by(TokenUsageEventModel.normalize_model)`、
   select `TokenUsageEventModel.normalize_model`、order by `func.lower(...normalize_model)`；
   构造 `TokenUsageModelSummary(normalize_model=row.normalize_model, ...)`。`summary()` 内存
   聚合 key 由 `event.model` 改为 `event.normalize_model`，输出
   `TokenUsageModelSummary(normalize_model=..., ...)`。
5. `migrations/versions/202608271242_add_token_usage_normalize_model.py`（新，
   `down_revision = "202607301546"`）：
   - `upgrade()`：`op.add_column(... normalize_model String(255) nullable=False server_default="")`
     → 若非离线（`not op.get_context().as_sql`）用 `op.get_bind()` 遍历
     `SELECT id, model`，每行 `UPDATE ... SET normalize_model=:nm WHERE id=:id`
     （值=`normalize_model_name(row.model)`）。
   - `downgrade()`：`op.drop_column`。
   - 迁移内 `from token_tide.token_usage.normalization import normalize_model_name`，
     与脚本共用同一函数。
   - 用 `server_default=""` 一次到位（避免 nullable→not-null 的 SQLite alter 限制）；
     离线 `--sql` 模式跳过 Python 回填，仅产 `ADD COLUMN`。
6. `scripts/backfill_normalize_model.py`（新，根 `scripts/`，沿用现有脚本目录）：通过
   `bootstrap_settings()` + `create_engine` 拿 DB，遍历 `token_usage_event` 重算
   `normalize_model` 并 UPDATE。幂等，供规则升级后补数据；非启动依赖。

### 前端

1. `frontend/src/api/tokenUsage.ts`：
   - `TokenUsageModelSummary` interface：`model: string` → `normalize_model: string`。
   - 删除 `normalizeModelName`。
   - `normalizeModelUsage` → `aggregateModelUsage`：以 `model.normalize_model` 为 key 做
     `event_count`/`total_tokens` sum 并 sort（`total_tokens` desc → 首次出现顺序）；
     返回对象字段为 `normalize_model`。
   - `findTokenUsageSummary` / `findTokenUsageOverview` 的 `.then(normalizeModelUsage)` →
     `.then(aggregateModelUsage)`。
2. `frontend/src/pages/TokenUsagePage.tsx` 的 `ModelUsagePanel`：
   `key={model.model}` / `title={model.model}` / `{model.model}` → `model.normalize_model`。

## 测试与验收

后端：
- `normalize_model_name` 单测：上表样例 + 边界（纯前缀 `anthropic/`、多 `/`、无日期后缀、
  已归一名幂等）。
- service 集成：ingest 同模型不同写法（`claude-sonnet-4-20250514` 与 `Claude-Sonnet-4`），
  断言 `overview.models`/`summary.models` 合并为一行 `normalize_model="claude-sonnet-4"`，
  `event_count`/`total_tokens` 累加。
- 现有 `test_token_usage_service.py`：`[m.model ...]` 断言改为 `[m.normalize_model ...]`。
- migration 测试（`test_migrations.py`）：在线 SQLite 建旧表 + 插入含前缀/日期后缀的行，
  调 `revision.upgrade()`（`MigrationContext` + `Operations.context`），断言
  `normalize_model` 正确回填。

前端：
- `aggregateModelUsage`：构造含同 `normalize_model` 多行输入，断言合并为单行、字段为
  `normalize_model`、`event_count`/`total_tokens` 累加、排序正确。

## 验证命令（用户执行）

```bash
# 后端测试 + 静态检查
cd backend && python -m pytest tests/test_token_usage_normalization.py tests/test_token_usage_service.py tests/test_migrations.py -q
cd backend && git diff --check

# 在线迁移校验（备份数据库后）
cd backend && alembic upgrade head

# 前端（类型/构建由用户跑，项目规范）
cd frontend && pnpm tsc --noEmit && pnpm build
```

## 不做

- 不引入 mapping 别名表（仅预留函数接入点）。
- 不改 `cli/token_usage_collector.py`（仍产原始 `model`，归一在入库算）。
- API 不返回原始 `model`；DB 保留原始 `model` 列。
- 不改 `TokenUsagePage.tsx` panel 布局，仅改字段引用。

## 风险

- **API 返回结构变更**：`TokenUsageModelSummary` 由 `model` 改为 `normalize_model` 字段且
  后端聚合到归一名（少行）。前后端须一起部署，否则前端按旧 `model` 字段取值为 `undefined`。
- **migration 回填**：跨 SQLite/Postgres/MySQL 用 Python 遍历回填保证一致；离线 `--sql`
  模式跳过回填仅产 `ADD COLUMN`。migration 失败须阻止启动（convention）。`server_default=""`
  为迁移期过渡值，应用层写入始终显式设值。
- **归一覆盖边界**：仅处理大小写/日期后缀/`/`前缀；跨 provider 同模型别名不在本次范围。
