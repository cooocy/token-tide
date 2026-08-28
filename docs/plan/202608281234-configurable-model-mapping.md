# Token Usage 查询时映射 Model

## Summary

- 数据库仅保存采集到的原始 `model`，删除持久化的 `normalize_model`。
- 查询先在数据库按原始 model 聚合，再由后端根据配置 mapping 合并结果。
- mapping 修改后不迁移、不回填数据；重启服务即可改变查询展示口径。

## Implementation Changes

- 在 `token-usage` 配置中新增可选 `model-mapping: {}`。mapping 使用全局、精确、大小写敏感的一次匹配；未命中时原样返回。键和值不得为空，多个原始名允许映射到同一标准名。
- 将 mapping 注入 `TokenUsageService`。Ingest/upsert 只写原始 `model`，不再执行归一化。
- 新增向前 Alembic 迁移删除 `normalize_model` 列，并移除已失效的手工回填脚本。已发布的旧迁移保持不变，保留其执行全新迁移链所需的历史归一函数；新迁移的 downgrade 恢复旧列并按旧规则回填。
- `/overview` 和 `/summary` 在 SQL 中按原始 `model` 做 `COUNT/SUM/GROUP BY`；后端再执行 mapping、合并映射后同名项，并按 `total_tokens` 降序、model 名稳定排序。
- `/summary` 同时把 totals、tools、timeline 改为数据库聚合，不再加载区间内的原始事件对象；日期边界、时区、31 天限制和零值补齐保持不变。
- 将公开响应的模型字段从 `normalize_model` 改为 `model`。同步后端 schema、前端类型和组件，并删除前端 `aggregateModelUsage()`，由后端独占映射与聚合职责。
- 更新 `application-example.yaml` 和 README，说明配置格式、精确匹配、未命中行为以及重启生效。

## Test Plan

- 配置测试：缺省 mapping 兼容现有配置；空键/空值被拒绝；多个 alias 可指向同一 model。
- 服务测试：数据库只保存原始名；overview/summary 对映射命中项正确二次合并；未命中项保持原样；大小写不同且未配置时保持独立。
- 查询测试：tool 过滤、时区/DST 日界线、零值日期、排序及 totals/tools/timeline 结果与现有语义一致，并确认查询不再加载原始事件对象。
- 迁移测试：upgrade 删除列且保留原始 `model`；downgrade 恢复兼容列；从最早版本执行完整迁移链仍可成功。
- API/前端静态检查：响应和 TypeScript 均使用 `models[].model`，不存在 `normalize_model` 或前端二次聚合的运行时代码。
- Agent 仅执行静态检查和 `git diff --check`；Python 测试及前端构建、类型检查由用户运行。

## Assumptions

- mapping 只影响查询输出，不修改历史记录，也不参与事件去重。
- mapping 不递归解析；如果配置 `A → B`、`B → C`，原始 `A` 的结果是 `B`。
- mapping 在服务启动时读取，不支持热更新。
- `models[].normalize_model → models[].model` 是接受的破坏性 API 变更，所有仓库内消费者同步升级。
