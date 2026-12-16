# DefectGuard API 与数据库规格

2026-10-15 第二十四阶段当前：限定语义准入工程已验收，交付660条train/validation可追溯上下文与冻结向量、64个未标注未来身份、双人来源复核空白材料及机器准入报告。新分类器拟合/旧test评分为0，hunk覆盖、校准、许可/人工与独立评估等8项门槛未通过，语义产品P1/候选发布仍未完成。研究LR/RF应用和第二十三阶段负结果保持。工作流、真实完成程度及协助条件见[本批报告](reports/2026-10-15-第二十四阶段语义准入准备报告.md)和[准入指导](development/语义准入与独立复核准备.md)；不保证所有历史或潜在问题一定可解决。

## 第二十一阶段当前合同

A17～19已实现首条public研究版本：POST /datasets接name、asset_id/source_hash、purpose=published_binary_12_v1、split_strategy=time_ordered或repository_holdout及默认0.70/0.15/0.15比例，返回202 dataset_id/task_id/status，Idempotency-Key必需。GET列表含有界资产预览（非完整认证）；GET详情仅ready返回成员/summary/工件摘要，可用offset/limit≤100分页或format=csv&partition=train/validation/test受控下载。Viewer读取、Member创建、Owner/Admin管理任务；不允许路径/多余字段或历史/候选资格越级。

schema0010_dataset_numbers：dataset_version冻结根/最新任务、政策、源/计划及最终output；dataset_member以dataset_id/ordinal为主键、canonical_repository/commit_id唯一，保存分区/标签/事件及原行引用。numeric_json是MEDIUMTEXT无损CanonicalJSON，0009旧JSON定义保留、0010增量转换不回填失败数据。旧迁移/表/FeatureRun不改；全路径降级预检非空和dataset任务/引用，禁stamp/手工重建。详见 [指南](development/用途分离数据集与验收.md)。

第二十二阶段交付记录（保留历史入口）：研究LR/RF的0011模型表、可靠训练/监督进程、A20/A21/A23、研究工件注册与页面已实施，A22因研究用途不兼容明确拒绝产品发布。固定106674数据双seed及重复概率复现、真实Worker故障恢复和正常数据备份/隔离恢复已有证据；完整回归/新卷/最终SHA CI另按本批报告登记。生产/历史/候选资格不晋升；预训练语义/融合P1随后。见 [当前模型指南](development/LR与RF研究训练及验收.md)。

## 1 API 通用约定

- 基础路径为 `/api/v1`，JSON 字段使用 `snake_case`。
- 所有业务 ID 使用 UUID；时间使用 UTC ISO-8601。
- 同步创建资源返回 `201 Created`；创建异步任务或接受运行中任务的取消请求返回 `202 Accepted`；任务已取消且无响应体返回 `204 No Content`。
- 错误结构为 `{code, message, request_id, details?}`。生产响应不包含堆栈、SQL、本机路径、命令行或依赖版本。
- 写接口接受 `Idempotency-Key`；同一作用域重复请求返回原资源或明确冲突。
- 分页参数统一为 `page`、`page_size`，`page_size` 最大为 100。
- OpenAPI 由代码生成并由 CI 检查漂移。本文定义产品级契约，最终字段以评审后的 OpenAPI 为准。

## 2 权限模型

| 权限标识 | 含义 |
|---|---|
| Public | 无需登录，仅允许必要的认证和最小健康状态接口 |
| Viewer | 只读查询 |
| Member | Viewer 权限，加发起数据、训练和预测任务 |
| Admin | Member 权限，加发布模型、管理用户和查看审计 |

## 3 接口清单

| ID | 方法与路径 | 用途 | 权限 |
|---|---|---|---|
| A01 | `POST /auth/login` | 登录并创建会话 | Public |
| A02 | `POST /auth/logout` | 撤销当前 refresh/session | Public，按会话 cookie 与 CSRF 校验 |
| A03 | `POST /auth/refresh` | 刷新 access token | Public，按 refresh cookie 与 CSRF 校验 |
| A04 | `GET /users/me` | 当前用户信息 | Viewer |
| A05 | `GET /admin/users` | 用户列表 | Admin |
| A06 | `PATCH /admin/users/{id}` | 修改角色或禁用状态 | Admin |
| A07 | `POST /repositories` | 添加仓库并返回采集任务 | Member |
| A08 | `GET /repositories` | 仓库列表 | Viewer |
| A09 | `GET /repositories/{id}` | 仓库详情、进度和质量摘要 | Viewer |
| A10 | `POST /repositories/{id}/sync` | 增量同步 | Member |
| A11 | `GET /repositories/{id}/commits` | 提交列表 | Viewer |
| A12 | `POST /repositories/{id}/fix-detection` | 运行 Fix 识别 | Member |
| A13 | `POST /repositories/{id}/szz-runs` | 启动 SZZ | Member |
| A14 | `GET /szz-runs/{id}/links` | 查询 SZZ 行级证据 | Viewer |
| A15 | `POST /repositories/{id}/feature-runs` | 启动特征提取 | Member |
| A16 | `GET /repositories/{id}/feature-quality` | 特征质量摘要 | Viewer |
| A17 | `POST /datasets` | 创建不可变数据集 | Member |
| A18 | `GET /datasets` | 数据集列表 | Viewer |
| A19 | `GET /datasets/{id}` | 数据集详情与审计结果 | Viewer |
| A20 | `POST /model-runs` | 发起训练 | Member |
| A21 | `GET /model-runs/{id}` | 训练状态、配置和指标 | Viewer |
| A22 | `POST /model-runs/{id}/publish` | 发布模型 | Admin |
| A23 | `GET /models` | 研究运行/已注册工件和插件；产品列表须另验资格 | Viewer |
| A24 | `POST /predictions/candidate` | 候选 ref 或 diff 预测 | Member |
| A25 | `POST /prediction-tasks` | 创建批量预测 | Member |
| A26 | `GET /prediction-tasks/{id}/results` | 查询风险队列 | Viewer |
| A27 | `GET /predictions/{id}/explanation` | 预测解释详情 | Viewer |
| A28 | `GET /dashboards/trends` | 标签和预测趋势 | Viewer |
| A29 | `GET /tasks` | 任务列表 | Viewer |
| A30 | `GET /tasks/{id}` | 任务详情 | Viewer |
| A31 | `POST /tasks/{id}/retry` | 创建重试任务 | Member |
| A32 | `POST /tasks/{id}/cancel` | 请求取消任务 | Member |
| A33 | `GET /operations` | 操作审计 | Admin |
| A34 | `GET /health` | 最小存活状态 | Public |
| A35 | `POST /tasks/diagnostic` | 开发环境受限诊断任务 | Member，仅 development/test |
| A36 | `GET /model-runs/{id}/risk-items` | 历史风险列表：按模型运行返回逐提交概率与风险等级，默认只列验证与测试分区，不返回真实标签 | Viewer |

## 4 关键请求与响应

### 4.1 添加仓库

`POST /api/v1/repositories`

```json
{
  "url": "https://github.com/example/project.git"
}
```

返回 `202`：

```json
{
  "repository_id": "uuid",
  "task_id": "uuid",
  "status": "queued"
}
```

当前A07保持url-only，未知字段（包括commit_limit）返回422；URL先通过SSRF/TLS/smart HTTP。第七阶段窗口在独立parse请求启用，见第12节，不给克隆任务传无效参数。

### 4.2 创建数据集（后续纵向阶段计划，当前未实现）

`POST /api/v1/datasets`

```json
{
  "repository_id": "uuid",
  "label_version": "time-labels-v1",
  "feature_version": "kamei14-dg-v1",
  "snapshot_at": "2026-09-26T00:00:00Z",
  "split": {"train": 0.70, "validation": 0.15, "test": 0.15},
  "imbalance_strategy": {"kind": "class_weight"}
}
```

没有足够成熟标签、版本不兼容或时间边界无效时返回稳定错误码，不创建部分数据集。

### 4.3 候选预测（A24）

`POST /api/v1/predictions/candidate`

```json
{
  "repository_id": "uuid",
  "model_run_id": "uuid",
  "base_ref": "main",
  "candidate_ref": "feature/example"
}
```

候选改动可以改用 `candidate_diff` 直接提交 unified diff 文本，`candidate_ref` 与 `candidate_diff` 必须且只能提供一个。差异文本上限 2 MB、200 个文件、20,000 行改动，超限返回 422 `PRED_INPUT_LIMIT`。请求头 `Idempotency-Key` 必填；同键重放返回原响应，同键不同载荷返回 409 `TASK_IDEMPOTENCY_CONFLICT`。

同步在 1 秒内完成时返回 202 和结果：

```json
{
  "prediction_id": "uuid",
  "model_run_id": "uuid",
  "probability": 0.82,
  "calibration": "validation-chronological-sigmoid-logit-v1",
  "risk_level": "high",
  "effort": 126,
  "risk_density": 0.006508,
  "threshold": 0.5,
  "feature_version": "kamei14-dg-v1",
  "top_factors": [
    {"feature": "la", "value": 92.0, "contribution": 0.18, "direction": "increase"}
  ],
  "limitations": ["模型结果用于安排审查顺序，不是自动合并或拒绝结论。"]
}
```

超过同步时限时返回 202 任务引用 `{"task_id": "uuid", "status": "queued", "prediction_task_id": "uuid"}`，结果通过 A26 查询。候选引用只解析本地 ref，不发网络请求；模型必须已注册且工件完整，仓库必须已完成历史特征提取，否则分别返回 404 `PRED_MODEL_NOT_FOUND`、`PRED_MODEL_INELIGIBLE` 或 `PRED_HISTORY_UNAVAILABLE`。概率不低于阈值为 high，不低于阈值一半为 medium，其余为 low；effort 为候选 LA+LD 之和，risk_density 为概率除以 effort（effort 至少按 1 计），effort 超过 500 在队列中标记 oversized。候选的修复标记按 0 策略代入并写入缺失原因。

### 4.4 批量预测与风险队列（A25/A26）

`POST /api/v1/prediction-tasks`

```json
{
  "repository_id": "uuid",
  "model_run_id": "uuid",
  "base_ref": "main",
  "window_days": 90,
  "max_candidates": 500
}
```

时间窗口限 1～90 天，候选数量限 1～500 条，超出范围在入队前返回 422 `PRED_INPUT_LIMIT`。批量预测恒为异步，返回 202 任务引用 `{"task_id": "uuid", "status": "queued", "prediction_task_id": "uuid"}`，同键重放与冲突语义同 A24。

`GET /api/v1/prediction-tasks/{id}/results` 查询队列，支持 `page`（默认 1）、`page_size`（1～100，默认 20）、`level`（high/medium/low）、`oversized`（布尔）筛选：

```json
{
  "prediction_task_id": "uuid",
  "task_id": "uuid",
  "status": "succeeded",
  "repository_id": "uuid",
  "model_run_id": "uuid",
  "base_ref": "main",
  "candidate_kind": "batch",
  "feature_version": "kamei14-dg-v1",
  "threshold": 0.5,
  "empty": false,
  "items": [
    {
      "prediction_id": "uuid",
      "candidate_sha": "40位sha",
      "event_time": "2026-10-23T00:00:00.000000Z",
      "probability": 0.82,
      "risk_level": "high",
      "effort": 126,
      "risk_density": 0.006508,
      "oversized": false,
      "top_factors": [
        {"feature": "la", "value": 92.0, "contribution": 0.18, "direction": "increase"}
      ]
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

队列按概率降序、事件时间升序、候选提交标识升序排列；任务完成且无记录时 `empty` 为 true。任务不存在返回 404 `PRED_NOT_FOUND`。

### 4.5 预测解释（A27）

`GET /api/v1/predictions/{prediction_id}/explanation`

```json
{
  "prediction_id": "uuid",
  "candidate_sha": "40位sha",
  "event_time": "2026-10-23T00:00:00.000000Z",
  "probability": 0.82,
  "risk_level": "high",
  "model_run_id": "uuid",
  "feature_version": "kamei14-dg-v1",
  "threshold": 0.5,
  "method": "lr-scaled-coefficient-v1",
  "factors": [
    {"feature": "la", "value": 92.0, "contribution": 0.18, "direction": "increase"}
  ],
  "limitations": ["模型结果用于安排审查顺序，不是自动合并或拒绝结论。"]
}
```

逻辑回归的解释方法为 `lr-scaled-coefficient-v1`（样本值乘以系数除以标准化尺度），随机森林为 `rf-shap-tree-v1`；factors 按贡献绝对值降序，返回特征名、原始值、贡献值和方向，不承诺因果根因。

## 5 错误码分组

| 范围 | 类别 | 示例 |
|---|---|---|
| `AUTH_*` | 认证和权限 | token 失效、角色不足、用户禁用 |
| `REPO_*` | 仓库输入和状态 | URL 被拒绝、克隆失败、强推待确认 |
| `DATA_*` | 标签、特征和数据集 | 成熟样本不足、版本不一致、泄漏审计失败 |
| `DATASET_IMPORT_*` | 公开数据导入 | 列映射缺失/重复、行内容非法、文件格式或编码错误、行数/字节超限、许可或路径非法 |
| `MODEL_*` | 训练和模型 | 参数非法、工件校验失败、特征 schema 不兼容 |
| `PRED_*` | 预测 | ref 不存在、diff 超限、base 不可达 |
| `TASK_*` | 异步任务 | 状态不允许、任务 stale、取消冲突 |
| `SYSTEM_*` | 基础设施 | 依赖暂不可用、内部错误 |

错误码使用稳定字符串，不让前端依赖自然语言消息。

## 6 数据关系

```mermaid
erDiagram
    USER ||--o{ OPERATION_LOG : performs
    USER ||--o{ AUTH_SESSION : owns
    USER ||--o{ ASYNC_TASK : requests
    REPOSITORY ||--o{ GIT_COMMIT : contains
    GIT_COMMIT ||--o{ FILE_CHANGE : has
    GIT_COMMIT ||--o{ DEFECT_EVIDENCE : may_be_fix
    GIT_COMMIT ||--o{ SZZ_LINK : fix_side
    GIT_COMMIT ||--o{ SZZ_LINK : blamed_side
    GIT_COMMIT ||--o{ COMMIT_LABEL : labeled
    GIT_COMMIT ||--o{ COMMIT_FEATURE : features
    DATASET ||--o{ DATASET_ITEM : contains
    GIT_COMMIT ||--o{ DATASET_ITEM : sampled
    DATASET ||--o{ MODEL_RUN : trains
    MODEL_RUN ||--o{ MODEL_ARTIFACT : produces
    MODEL_RUN ||--o{ PREDICTION_TASK : serves
    PREDICTION_TASK ||--o{ PREDICTION_RESULT : produces
    ASYNC_TASK ||--o| ASYNC_TASK : has_successor
    ASYNC_TASK ||--o{ TASK_OUTBOX : dispatches
```

表名使用 `git_commit`，避免与 SQL 语义和代码中的提交操作混淆。

## 7 表结构摘要

| 表 | 关键字段与约束 | 用途 |
|---|---|---|
| `user` | `id`, `username UNIQUE`, `email_hash`, `password_hash`, `role`, `is_active` | 系统用户；普通查询不返回密码哈希 |
| `auth_session` | `id`, `user_id`, `refresh_hash UNIQUE`, `csrf_hash`, `expires_at`, `revoked_at`, `generation` | 可撤销、轮转的登录会话 |
| `repository` | `id`, `url`, `canonical_url UNIQUE`, `default_branch`, `head_sha`, `status`, `checkpoint_sha` | 仓库及采集状态 |
| `author_identity` | `id`, `name_alias`, `email_hash`, `identity_version` | 版本化作者归并 |
| `git_commit` | `id`, `repository_id`, `sha`, `author_identity_id`, `author_time`, `committer_time`, `message`, `parent_count`; `UNIQUE(repository_id,sha)` | 提交元数据 |
| `file_change` | `id`, `commit_id`, `old_path`, `new_path`, `change_type`, `insertions`, `deletions`, `old_loc`, `is_binary` | 文件变更 |
| `defect_evidence` | `id`, `fix_commit_id`, `type`, `value`, `confidence`, `rule_version`, `review_status` | Fix 证据 |
| `szz_link` | `id`, `fix_commit_id`, `blamed_commit_id`, `path`, `fixed_line`, `blamed_line`, `confidence`, `label_version`; 唯一证据键 | SZZ 行级追溯 |
| `commit_label` | `commit_id`, `label_version`, `state`, `snapshot_at`, `maturity_days`, `reason`; `PK(commit_id,label_version)` | buggy/clean/unknown 标签 |
| `commit_feature`（待实现） | `commit_id`, `feature_version`, `feature_run_id/source_digest`, 14 个原始值与缺失原因, `semantic_artifact_uri`, `computed_at`; 唯一性须绑定冻结输入轮次，不仅是 `(commit_id,feature_version)` | 多版本/快照特征；迁移在后续切片固定 |
| `dataset` | `id`, `repository_id`, `label_version`, `feature_version`, `snapshot_at`, split 边界, `config_json`, `content_hash` | 不可变数据集 |
| `dataset_item` | `dataset_id`, `commit_id`, `split`, `label`, `feature_version`, `label_version`; `PK(dataset_id,commit_id)` | 数据集成员 |
| `model_run` | `id`, `dataset_id`, `plugin`, `family`, `code_sha`, `dependency_digest`, `params_json`, `seed`, `status`, `metrics_json`, `threshold`, `calibration`, `source_run_id` | 一次训练运行 |
| `model_artifact` | `id`, `model_run_id`, `kind`, `uri`, `sha256`, `size` | 模型、预处理器、校准器、词表 |
| `prediction_task` | `id`（与 async_task 同键）, `model_run_id`, `repository_id`, `base_ref`/`base_sha`, `candidate_kind`（single_ref/single_diff/batch）, `candidate_json`, `feature_version`, `input_digest` | 单次或批量预测任务 |
| `prediction_result` | `id`, `task_id`, `candidate_ordinal`, `candidate_sha`, `event_time`, `probability`, `threshold`, `risk_level`, `effort`, `risk_density`, `oversized`, `numeric_json`/`reasons_json`/`explanation_json`/`input_json`; `UNIQUE(task_id,candidate_sha)` | 一任务多结果 |
| `async_task` | `id`, `type`, `scope_key`, `idempotency_key`, `payload_hash`, `actor_id`, `status`, `progress`, `heartbeat_at`, `lease_until`, `execution_token`, `retry_of UNIQUE`, `error_code`; 唯一任务键 | 通用长任务状态，细则见第 10 节 |
| `task_outbox` | `id`, `task_id`, `event_type`, `status`, `attempts`, `next_attempt_at`, `lease_until`, `delivery_token`; `UNIQUE(task_id,event_type)` | 事务内创建、至少一次投递 |
| `operation_log` | `id`, `actor_id`, `action`, `object_type`, `object_id`, `result`, `request_id`, `created_at`, `detail_json` | 操作审计 |

## 8 索引和一致性

至少建立以下索引：

- `git_commit(repository_id, committer_time, sha)`；
- `file_change(commit_id)`；
- `commit_label(label_version, state)`；
- `commit_feature(feature_version)`；
- `dataset_item(dataset_id, split)`；
- `async_task(status, heartbeat_at)`；
- `prediction_result(task_id, probability)`。

外键按业务生命周期选择限制或级联，不能依赖应用代码模拟唯一性。批量写入使用事务和 upsert；checkpoint 只能在对应批次成功提交后推进。

## 9 保留与删除策略

- 数据集和已发布模型引用的工件不可由普通清理任务删除。
- 任务详细日志按配置保留，错误摘要长期保留但必须脱敏。
- 删除仓库仅允许 Admin 执行；先生成影响清单并二次确认。
- 默认采用软删除或归档状态保留审计关系，实际文件清理与元数据状态在同一受控任务中协调。

## 10 框架首批实施契约（bootstrap-application）

第三批已实现 A01～A04 与认证迁移 `0001_auth`；第四阶段通过 `0002_tasks` 实现任务表/outbox、A29～A32/A35、实际权限和可靠执行。A34 `/health` 仅表示进程存活，`/health/ready` 检查 MySQL/Redis 和当前精确迁移版本 `0003_repositories`；不可用返回 503 `SYSTEM_DEPENDENCY_UNAVAILABLE`。API 启动时版本缺失/不兼容即拒绝启动。响应带 UUID X-Request-ID，细则见 [认证与迁移](development/认证与数据库迁移.md) 和 [可靠任务与验收](development/可靠任务与运行验收.md)。

本节在 `wang` 个人开发分支生效，定义认证和可靠任务的接口及迁移约束。第四阶段完成任务后端，第五阶段完成操作页面。已实现接口导出至 `docs/contracts/bootstrap-openapi.json`，CI 检查实际代码与基线是否漂移；变更须同步规格。

### 10.1 认证 A01～A04

预置账号仅由显式配置创建；username 限 1～64 个 ASCII 字母/数字/下划线/点/短横线，统一小写保存。密码不做隐式 trim，预置密码至少 12 字符且不提供默认值；Argon2id 仅保存哈希。登录请求 `{"username":"...","password":"..."}`，错误用户/密码/禁用状态统一返回 `401 AUTH_INVALID_CREDENTIALS`；单用户/IP 登录尝试默认 5 次/分钟，超限 `429 AUTH_RATE_LIMITED`，限流不依赖单进程内存。

登录创建会话返回 201；刷新返回 200，结构如下（值为类型示例）：

```json
{
  "access_token": "jwt",
  "token_type": "bearer",
  "expires_in": 900,
  "csrf_token": "random_token",
  "user": {"id": "uuid", "username": "member", "role": "Member"}
}
```

refresh 不放入 JSON，使用 cookie `dg_refresh`：HttpOnly、SameSite=Strict、Path=/api/v1/auth，HTTPS 使用 Secure；仅 development/test loopback 本地 HTTP 允许关闭 Secure，production HTTP 返回 400 AUTH_HTTPS_REQUIRED。refresh 随机强度至少 256 bit，只在 DB 保存 SHA-256。会话固定有效期默认 7 天，刷新不延长绝对到期；cookie Max-Age 和 access 的 expires_in 不超过剩余会话寿命（access 最长 900 秒）。用行锁及 generation 轮转 refresh/CSRF 值，旧 refresh 返回 401，不允许两个并发刷新都成功。

JWT 包含 `sub/sid/iat/exp/iss/aud`，允许的签名算法由服务端固定，禁止信任输入 alg；生产配置禁止默认密钥。受保护请求检查用户活动状态和 session 未撤销/未过期。禁用、退出后现有 access 也立即失效。

刷新和退出须在 `X-CSRF-Token` 中提供登录/刷新响应获得的 token，比较 session 内的 csrf_hash；浏览器 Origin 必须与显式前端允许列表一致，非浏览器无 Origin 仍必须有 cookie 和 CSRF。登录只接受 application/json，浏览器 Origin 也执行相同允许列表检查；带凭据 CORS 不使用通配符。无效 CSRF/Origin 返回 `403 AUTH_CSRF_REJECTED`。前端 access 和 CSRF 仅保存在内存，刷新页面时重新登录可接受；数据库任务不会因重新登录丢失。后续若要求无感恢复，再评审恢复协议，不能把 refresh 明文放 localStorage。

退出成功返回 204 并清 cookie，已到期/撤销但凭据匹配的会话重复退出同样 204；无有效身份且不能匹配会话的请求返回 401。刷新失效返回 `401 AUTH_SESSION_INVALID`。`GET /users/me` 返回当前 user，不返回邮箱、密码/令牌哈希。角色不足 `403 AUTH_FORBIDDEN`；未登录/无效 access `401 AUTH_REQUIRED`。

### 10.2 任务创建、幂等与查询 A29/A30/A35

A35 只接受 `{"duration_seconds":1}`；时长为整数 0～30，默认 1，未知字段及空/超长 Idempotency-Key 返回 `422 TASK_INVALID_INPUT`。禁止 URL、路径、脚本等额外输入。production 不挂载该路由（404）。任务 payload 最多 16KiB，诊断结果最多 4KiB。

创建返回 202：`{"task_id":"uuid","status":"queued"}`。所有任务创建/重试请求要求 1～128 个可见 ASCII 的 Idempotency-Key；`scope_key` 包含操作者 ID 与资源范围，`payload_hash` 对接口版本、规范化类型化输入（JSON 键排序，无 NaN）、作用域计算 SHA-256，不包含令牌。唯一键 `(type,scope_key,idempotency_key)` 在事务中裁决，同键同载荷返回原 task_id，同键异载荷 `409 TASK_IDEMPOTENCY_CONFLICT`。框架阶段保留键记录，不自动过期复用。

`GET /tasks?type=&status=&page=1&page_size=20` 返回 `{items,total,page,page_size}`，默认 `created_at desc,id asc`；页码最小 1，page_size 为 1～100；非法过滤返回 422。任意角色可查询当前部署的共享任务，不引入未声明多租户能力。Member 仅能取消/重试自己发起的任务，Admin 可操作全部。

任务详情和列表 items 的公共字段：

| 字段 | 类型与规则 |
|---|---|
| id、type、status、stage | UUID、字符串、状态枚举、有限阶段名称 |
| progress、processed、total | progress 为 0～100 数值；计数非负或 total=null |
| heartbeat_at、created_at、started_at、finished_at | UTC ISO-8601，可为空 |
| health | healthy/stale；stale 派生于 running/cancel_requested 的过期租约 |
| retry_of、result | 原任务 UUID 或 null；受限、安全化结果或 null |
| error | null 或 `{code,message,request_id}`，不含本机路径/SQL/命令/secret |

不存在任务返回 `404 TASK_NOT_FOUND`。租约内部 token、payload_hash、用户秘密和原始日志不进入响应。刷新页面通过 A30 获取真实 DB 结果。

### 10.3 取消与重试 A31/A32

queued 取消原子转 cancelled，204；重复 cancelled 取消 204。running 首次取消转 cancel_requested，202 返回 task_id/status；重复请求仍返回 202。已 succeeded/failed 取消 `409 TASK_STATE_CONFLICT`。cancel_requested 后 Worker 的成功提交必须失败并走取消检查点；若完成先提交，则取消返回 409。

failed/cancelled 可手动 retry；新任务初始 queued，202 返回新 task_id 和 retry_of。succeeded/running/queued/cancel_requested 不可 retry，返回 409。原任务最多一个直接 successor：同作用域同幂等键重放返回原 successor 的当前状态，不同 key 并发重试已有 successor 返回 `409 TASK_RETRY_EXISTS`，如要再次重试应请求失败的 successor。当前自动恢复只针对 running 租约过期 `TASK_LEASE_EXPIRED`，原请求链默认最多 3 次；取消、队列超时和投递超限不自动创建后继。业务任务、outbox 和 audit 在同一 MySQL 事务保存。

### 10.4 首批 MySQL 字段、外键和约束

所有表使用 InnoDB；UUID 用 `CHAR(36) CHARACTER SET ascii COLLATE ascii_bin`，哈希用 ascii_bin CHAR(64)，枚举用有 CHECK 的 VARCHAR，不依赖 MySQL ENUM 的隐式排序。时间为 UTC `DATETIME(6)`；所有表含 created_at，适用表含 updated_at。业务字符串 utf8mb4。以下字段为首批 migration 的明确约束，后续不得用 SQLite 验证代替 MySQL 约束验收。

| 表 | 字段与首批约束 |
|---|---|
| user | id PK；username VARCHAR(64) ascii_bin NOT NULL UNIQUE；password_hash VARCHAR(255) NOT NULL；role VARCHAR(16) CHECK Viewer/Member/Admin；is_active BOOLEAN NOT NULL；email_hash CHAR(64) NULL |
| auth_session | id PK；user_id NOT NULL FK user RESTRICT；refresh_hash NOT NULL UNIQUE；csrf_hash NOT NULL；generation BIGINT NOT NULL DEFAULT 0；expires_at NOT NULL；revoked_at NULL；INDEX(user_id,revoked_at)、INDEX(expires_at) |
| async_task | id PK；actor_id NOT NULL FK user RESTRICT；type VARCHAR(64) ascii_bin；scope_key VARCHAR(192) ascii_bin；idempotency_key VARCHAR(128) ascii_bin；payload_hash NOT NULL；payload JSON NOT NULL；status VARCHAR(24) CHECK queued/running/cancel_requested/succeeded/failed/cancelled；stage VARCHAR(64)；progress DECIMAL(5,2) CHECK 0～100；processed BIGINT DEFAULT 0 CHECK >=0；total BIGINT NULL CHECK >=0；heartbeat_at/lease_until/execution_token/started_at/finished_at NULL；retry_of NULL UNIQUE FK async_task RESTRICT；root_task_id NOT NULL；retry_count INT DEFAULT 0 CHECK >=0；queued_deadline NOT NULL；result_json JSON NULL；error_code VARCHAR(64) NULL；error_message VARCHAR(512) NULL；request_id UUID；version BIGINT DEFAULT 0；UNIQUE(type,scope_key,idempotency_key) |
| task_outbox | id PK；task_id NOT NULL FK async_task RESTRICT；event_type VARCHAR(32) DEFAULT execute；status VARCHAR(16) CHECK pending/dispatching/sent/dead；attempts INT DEFAULT 0 CHECK >=0；next_attempt_at NOT NULL；lease_until/delivery_token/sent_at NULL；last_error_code VARCHAR(64) NULL；UNIQUE(task_id,event_type)；INDEX(status,next_attempt_at)、INDEX(status,lease_until) |
| operation_log | id PK；actor_id NOT NULL FK user RESTRICT；action VARCHAR(64)；object_type VARCHAR(64)；object_id UUID；result VARCHAR(32)；request_id UUID；detail_json JSON（脱敏且限 4KiB）；INDEX(actor_id,created_at)、INDEX(object_type,object_id) |

上述所有表字段均 NOT NULL，除表中显式 NULL 的字段；stage 初始 queued，progress/processed 初始 0，version 为乐观条件更新版本。execution_token/delivery_token 为随机 UUID。root_task_id 用最初请求任务 ID，设置自引用 FK async_task RESTRICT；根任务插入时指向自己的 ID，应用校验同一 retry 链并在集成测试断言，不允许孤立 root。增加 `INDEX(status,queued_deadline)`、`INDEX(status,lease_until)`、`INDEX(created_at,id)`。request_id 是观测标识，使用 CHAR(36)；错误摘要必须安全化。

### 10.5 投递、领取与事务边界

outbox 与 task 同事务插入。投递器以短事务锁/租约领取到期 pending 或过期 dispatching，设置随机 delivery_token，释放 DB 锁后发送；成功/失败写回必须检查 token，不能覆盖另一个投递器的领取结果。delivery 租约默认 30 秒，尝试上限 8，延迟 `min(5*2^(n-1),60)` 秒。到上限设置 dead，并只对仍 queued 任务写 failed/TASK_DISPATCH_FAILED；实际已经 running/succeeded 的任务由自身状态决定。

Worker 按 `status=queued` 原子领取、设置随机 execution_token 与 lease_until；重复消息领取失败即安全结束。心跳间隔 10 秒，执行租约 45 秒，扫描间隔 15 秒。任何业务写入、checkpoint 和成功/失败写回须在检查当前 status、execution_token、lease_until 尚有效的同一事务中完成；不能仅在进程内检查后无条件写入。

协调器确认 running lease 过期后写 failed/TASK_LEASE_EXPIRED，再按恢复上限创建 successor；cancel_requested 的过期执行收敛为 cancelled，不自动重试。自动 successor 当前只针对 TASK_LEASE_EXPIRED，投递/排队超限保留明确失败，用户可手动重试。queued 等待默认 10 分钟超时写 failed/TASK_QUEUE_TIMEOUT，明确涵盖 Redis 丢消息。租约过期、用户取消、投递未知结果和进程 kill 的验证不得只用单元 mock 或 Celery eager mode 替代实际故障注入。


## 11 第六阶段仓库契约及第七阶段扩展（个人 wang）

A07～A09已接入登录权限，第七阶段初次解析已实现；整个采集change仍待Fix。A07要求Member/Admin、Idempotency-Key与{url}，202返回repository_id/task_id/status；同用户同键/规范URL重放不联网，同键异URL409 TASK_IDEMPOTENCY_CONFLICT，不同键/已有规范URL409 REPOSITORY_ALREADY_EXISTS。接收前检查预计增长/公开smart HTTP，重定向拒绝。网络检查在事务外，最终同事务创建repository/task/outbox/audit。

A08 GET `/repositories?page=1&page_size=20` 返回 `{items,total,page,page_size}`（最大100），按created_at desc/id asc。A09返回仓库元数据、最新task、commits_imported和parse_status；第七阶段详情额外返回parse_window（HEAD/commit_limit/parser_version/processed/total/checkpoint_sha或null）。commits_imported仅完整解析窗口成功为true。不存在404 REPOSITORY_NOT_FOUND。所有已认证角色查看共享目录，不返回storage_key/命令输出。

迁移0003创建repository基本字段；0004增加parse_status（pending/queued/parsing/parsed/failed/cancelled）和parse_root_task_id FK task。产品级raw url字段不创建；checkpoint_sha实际在parse_checkpoint中。降级前检查整条受影响路径非空及已建立解析窗口，MySQL隐式提交前即拒绝，保留认证/任务/采集数据。

repository.clone仍表示bare克隆成功，第八阶段A10和第九阶段A12已实现。repository.parse/fix计数单位为提交，total在扫描完成前为null；最后批次与100%/成功同事务。取消/重试遵循既有归属权限，公开task不返回payload/token。

## 第九阶段A12与0006实际契约

A12 POST fix-detection接受rule_version（当前fix-evidence-v1）及严格include_medium布尔，默认true，Idempotency-Key/202；Member/Admin写入，Viewer只读。关联GET fix-runs及fix-runs/{run_id}/evidence有界分页；PATCH fix-evidence/{assessment_id}/review要求status、expected_revision、非空理由，冲突409，同用户相同已接受决策可重放。不接受路径、任意regex、Issue URL或confirmed_bug。A09增加fix_status和安全fix_run；任务类型repository.fix，解析/同步/Fix互斥。详细路径/返回与错误见 [Fix指导](development/Fix证据与验收.md) 和 [实际OpenAPI](contracts/bootstrap-openapi.json)。

0006冻结DDL新增repository.fix_status/root，fix_run（根任务/仓库/接受HEAD及私有存储/解析及规则版本、摘要、政策、覆盖度、计划/计数）、fix_assessment（轮次+commit唯一、规则判定、内容覆盖、复核revision/actor/note/time）、defect_evidence（判定+ordinal唯一、fix_commit_id/type/value/confidence/rule_version/source）及issue_observation（轮次+Issue编号唯一/冻结snapshot）。逻辑证据的review_status由所属assessment关联返回，原证据不随复核改写；OperationLog保存完整复核历史，公开查询最近20条。FK RESTRICT、计数/状态/等级CHECK和索引实际MySQL验证；旧0005数据保留，非空降级第一条DDL前检查整个受影响路径和已建根任务。

拒绝/失败码包括 REPOSITORY_UNSAFE_URL、UNSAFE_ADDRESS、REDIRECT_REJECTED、NOT_PUBLIC_GIT（422），DNS_UNAVAILABLE、NETWORK_UNAVAILABLE、STORAGE_UNAVAILABLE、STORAGE_UNSAFE、GIT_UNAVAILABLE（503），STORAGE_LOW（507），ALREADY_EXISTS（409），以及 Worker CLONE_FAILED、CLONE_TIMEOUT、SIZE_LIMIT、TRANSFER_LIMIT、OUTPUT_LIMIT、HEAD_UNAVAILABLE、INVALID_METADATA。上述缩写均带 REPOSITORY_ 前缀；响应始终带 request_id，错误不回显用户 URL、凭据或路径。

详细启动、安全边界及排障见 [安全仓库克隆](development/安全仓库克隆与验收.md)。

## 12 第七阶段解析契约

`POST /repositories/{id}/parse`（A09关联操作）要求Member/Admin、Idempotency-Key与body `{commit_limit:null}`或正整数（最多10000000），未知字段/布尔/字符串拒绝。null为HEAD全部可达历史，N为时间/SHA排序后最近N；成功202 `{task_id,status}`。同用户/仓库/键重放，不同载荷409 TASK_IDEMPOTENCY_CONFLICT。仓库未cloned、已建立窗口而非原键重放返回409 REPOSITORY_PARSE_STATE_CONFLICT；另键不能静默重算，使用当前失败/取消任务retry。受理/每批次需要512MiB增长预算+2GiB余量。

A11 `GET /repositories/{id}/commits` 返回稳定committer_time/SHA升序分页：id、sha、author{id,name_alias}、UTC双时间、message（列表最多4096字符及truncated标记）、parents/parent_count、parse_status/parser_version、file_count。数据库保留完整受限消息。`GET /repositories/{id}/commits/{sha}/files`为A11只读子资源，按ordinal稳定分页返回双路径、change_type、LA/LD/old_loc、is_binary/content_status/parser_version；不存在404 REPOSITORY_COMMIT_NOT_FOUND。普通查询不导出邮箱或大patch。全部沿用page>=1/page_size<=100及真实Viewer读权限。

0004固定DDL：author_identity UUID、identity_key+identity_version UNIQUE、name_alias<=256、email_hash NULL；git_commit唯一(repository_id,sha)，author/repository外键RESTRICT、双UTC时间/分钟偏移、message MEDIUMTEXT、parents JSON/计数、状态/版本，事件索引(repository_id,committer_time,sha)；file_change外键commit RESTRICT、唯一(commit_id,ordinal)、双路径MEDIUMTEXT/路径bytes哈希、blob SHA、类型、非负可空计数、binary标志、内容状态、受限diff/行号JSON/版本；parse_checkpoint root_task_id PK FK task、repository_id UNIQUE FK repository、固定HEAD/窗口/版本/plan_hash、processed/total/last_sha，约束0<=processed<=total、窗口>0。

状态与资源策略详见 [解析指导](development/提交解析与验收.md)。稳定码还包括PARSE_TIMEOUT/PARSE_FAILED/PARSE_RESOURCE_LIMIT及PARSE_PLAN_CONFLICT/PARSE_VERSION_CONFLICT（均REPOSITORY_前缀），只返回安全摘要和request_id。成功分批写与checkpoint/终态原子，回执未知保留数据；强推/多快照同步下批交付，不能由初次解析冒称完成。


## 13 第八阶段增量同步契约

A10 POST `/repositories/{id}/sync`：Member/Admin、Idempotency-Key、严格空对象{}，先完成初次解析；202返回task_id/status。同用户/仓库/键重放；另键已有活动/失败/取消/待复核窗口409 REPOSITORY_SYNC_STATE_CONFLICT，失败/取消走A31同根重试。不接收URL/ref/路径/窗口重选。受理及候选不存在时预算2*repository_max_bytes+512MiB及2GiB余量。

A09增加sync_status、sync_window及history_coverage；GET `/repositories/{id}/sync-windows`是A10只读子资源，Viewer，created_at desc/root_task_id asc，page/page_size最大100。窗口返回root_task_id、base_head_sha/head_sha/default_branch、relation、parser_version、processed/total/checkpoint_sha和created_at，不返回存储路径/token/邮箱。A11仍可读已提交批次并集，不代表已完成同步的HEAD。

0005冻结DDL：repository.sync_status CHECK pending/queued/syncing/synced/requires_review/failed/cancelled，sync_root_task_id FK async_task RESTRICT；sync_window root_task_id PK FK task、repository_id FK RESTRICT、base/head SHA、两份存储引用/分支、非负size、relation CHECK pending/initial/unchanged/fast_forward/requires_review、parser_version/plan_hash/processed/total/last_sha、计数CHECK、repository/created/root索引。首次checkpoint UNIQUE不变，升迁保留现存数据；降级前整路径及已建窗口检查，在任何DDL前拒绝非空。

repository.sync复用租约/取消/重试/outbox；克隆期processed单位字节，parsing后单位新提交。无变化0/0成功；强推/分支变化/历史消失task succeeded且result.disposition=requires_review，repository.sync_status=requires_review，保存候选但正式HEAD/数据不变；没有自动解除/重新基线。成功导入最后一批、checkpoint和HEAD/引用在同事务。SYNC_BASE_CONFLICT、SYNC_STATE_CONFLICT、PARSE_VERSION_CONFLICT均REPOSITORY_前缀；外网安全错误继续复用克隆契约。详见 [同步指导](development/增量同步与验收.md)。

## 第十阶段A13/A14实际扩展

A13要求fix_run_id，algorithm_version固定baseline-szz-v1，as_of可null或带时区UTC截止且未来拒绝；202/幂等/Member+。A14分页行证据，另有仓库szz-runs历史及/szz-runs/{id}/results提交状态；均认证只读/page_size最大100。0007增加szz_run固定Fix/HEAD/私有快照/解析/算法/Git/覆盖/cutoff/输入及标签摘要，szz_item冻结assessment/review输入与批次结果，szz_link按(item,ordinal)唯一保存行证据JSON；repository.szz_status/root/latest随任务变化。规划ER图中的blamed_commit引用以SHA证据保存，有限历史来源无本地commit行时必须保留Unknown，不能伪造FK。完整契约见 [SZZ指导](development/SZZ追溯与验收.md) 及生成OpenAPI。

## 第十一阶段特征接口边界

第十一阶段只交付纯内核；第十二阶段新增 A15/A16 及关联分页历史，生成 OpenAPI/schema `0008_features` 更新。feature_run/item绑定接受快照、输入/规则/身份/Fix冻结摘要，唯一性包含轮次；数据集 A17～19仍待实施。原始十四维 null 与原因单独保存，不填零，不作为监督标签；实现与下一批约束见 [Kamei指导](development/Kamei14计算与验收.md)。


## 第十二阶段特征纵向接入（2026-10-11）

US-06/07个人wang实现A15/A16、feature_run/item（0008_features）、repository.feature可靠任务与FeaturePanel质量页。固定接受HEAD/private快照/解析身份/覆盖/用途/Fix复核，Worker可达性排除未接受并集，冻结输入后每10结果原子发布/恢复；旧令牌与变更输入拒绝。完整质量只在全部发布后出现，缺失保留原因，提供稳定分页/缺失和数值降序下钻。不得构造标签、拟合填充或将晚到FIX回填；US-08/09及A17～19成熟度/不可变数据集与模型仍待后续。详情见 [Kamei指导](development/Kamei14计算与验收.md)；完成验收结果另写本批报告，不标记团队故事Done，不归档change，仅wang。

## 第十五阶段在线边界

第十五阶段当时无新增迁移/API/任务，schema0008_features和A15/A16只接受旧kamei14-dg-v1合同。该段为历史记录；第十六阶段变更如下。

## 第十六阶段 A15/A16 版本合同

A15 的 feature_version 枚举扩为 kamei14-dg-v1 / kamei14-dg-message-v2，缺省保持 v1，purpose 仍为 historical/candidate；v2 与非空 fix_run_id 组合拒绝422，服务层也检查，不读最新 Fix。原幂等键在不同版本/用途/参数重用会冲突，Viewer 只能读。A16 返回的每轮版本及 source_digest/input_digest/quality 随真实轮次，不混用当前页面版本选择。

v2 feature_item.input_json 为 SHA、最小 commit 数值输入、message_purpose（值、原因、消息摘要）与 native_record_digest，fix_json={}、fix_root_task_id=null；恢复验证摘要/版本/规则/租约/接受HEAD/private存储。质量 source_validation 包含 native-record-binding-v1、accepted_head、native_records_digest、feature_population_complete、label_coverage_complete=false、product_training_ready=false。full 可达解析缺口/冻结或规则漂移为 FEATURE_SOURCE_CONFLICT；原生Git与DB事实漂移为 FEATURE_GIT_RECORD_CONFLICT；限额为 FEATURE_RESOURCE_LIMIT。失败不发布完整质量。旧表即可存储新 JSON，不新增迁移或接口编号。

数据集 A17～19、完整负例/最早知识来源认证仍待实现；旧 production-time-labels-v1 来源入口严格拒绝 v2，不能将特征校验标志当成负例认证。


## 第十七阶段增量（2026-10-12）

无新增端点/字段/迁移，A15/A16及0008_features保留。旧已完成v2轮次按冻结结果读取；未完成轮次的旧rule_hash按原FEATURE_SOURCE_CONFLICT拒绝，新轮次另创建，不修改冻结规则或旧quality。

见 [当前指导](development/v2文件历史索引与验收.md) 与 [阶段报告](reports/2026-10-12-第十七阶段v2文件历史索引报告.md)。

## 第十八阶段增量（2026-10-12）

无新API/迁移/字段，schema0008_features。FileChange按eligible IDs和ordinal分组并限制10001条证明越界；fenced输入冻结全体原子落库，写失败/过期全体回滚，恢复不重复。

见 [当前指导](development/原生特征读取与冻结验收.md) 与 [阶段报告](reports/2026-10-12-第十八阶段原生特征读取与冻结报告.md)。

## 2026-10-14 新用途与公开资产设计边界（未实现）

现有35个API编号、schema0008_features和OpenAPI不变。A17～19后续必须显式声明repository_native / published_benchmark等用途、asset/source/adapter版本、质量审计引用及compatible feature/input版本，旧调用兼容性与稳定拒绝条件一起设计；本页4.2是原生用途旧计划示例，不适用于直接上传外部CSV或语义输入。

拟增public_asset/manifest、review与可选type/location证据、派生数据、语义工件引用；不是已迁移表名承诺。公共导入/重载/导出端点待独立API设计与编号，不伪装成A07仓库创建字段；M1/RBAC/幂等/任务/审计/冻结/来源失效/安全降级复用现有合同。模型运行与候选发布校验用途、language/domain、input schema/checkpoint/tokenizer及质量能力；非兼容工件明确拒绝。语义不直接扩展旧14维响应或改旧FeatureRun false。

详见 [决策](decisions/2026-10-14-公开数据兼容与预训练语义路线.md)、[指导](development/公开数据与语义模型衔接指南.md)；实施前再改OpenAPI/迁移/规格/回归，当前文档不能被视为新增服务能力。

## 第二十阶段实际边界

本批只新增本机资产/复核CLI及磁盘清单，35 API/schema0008_features/OpenAPI保持。A17～19及公开导入/目录/复核用户身份/应用权限、模型注册/发布均未实现；本机operator不是应用用户。后续迁移/用途/恢复合同按 [实际指导](development/用途分离数据集与验收.md) 和总规划细化，不通过本机目录默认给予Viewer写权。


## 第二十二阶段模型研究增量

当前schema0011_models。model_run保存dataset_id/plugin/params_json/seed/code_sha/snapshot_json/metrics_json/output_json/latest_task_id，模型JSON无损文本；model_artifact保存固定kind/uri/hash/size。code_sha为规范源文件和锁文件SHA256，Git交付另绑定。A20仅dataset_id/plugin/params/seed，A21支持固定名称artifact下载；A23分页研究运行并明确production_models=[]，A22 Admin仍拒绝不兼容研究用途。0011在整条降级请求任何DDL前检查所有将受影响旧表、引用和任务，0001～0010不改。

## 第二十三阶段候选预测增量

当前schema0012_prediction。prediction_task与async_task共用主键，保存repository_id/model_run_id/base_ref/base_sha/candidate_kind（single_ref/single_diff/batch）/candidate_json/feature_version/input_digest，候选结果唯一约束(task_id,candidate_sha)，队列索引(task_id,probability)；prediction_result保存定点小数概率与阈值、等级、effort、风险密度、超大标识，以及数值、缺失原因、解释和输入快照的JSON无损文本。A24支持candidate_ref与candidate_diff二选一，同步一秒内完成、超时转任务；A25批量范围在入队前拒绝，恒为异步；A26队列按概率降序、事件时间和提交标识并列稳定，支持等级与超大筛选；A27返回解释方法、因素和声明。0012降级在任何DDL前检查预测任务类型与两张表均为空，0001～0011不改。

## 第二十五阶段特征自选与二维表增量（2026-10-30）

无数据库迁移。A20请求体新增可选 `features`（12个数值字段代码的子集，非空、去重、只允许 `la/ld/nf/nd/ns/ent/ndev/age/nuc/aexp/arexp/asexp`）与 `forms`（按已选特征给出 `raw/log1p/standardize`，键必须是已选特征的子集）；缺省等于旧的固定行为：lr 全部标准化、rf 全部原始值，数值与旧管线一致。不合法在任务创建前返回 422 `MODEL_FEATURE_INVALID`，不落任务。标准化均值/尺度只在训练分区拟合（零方差列按尺度 1，与 StandardScaler 一致），全部分区共享同一套统计；effort（la+ld 工作量）始终按原始值计算，不受形式影响。所选特征与形式写入任务载荷、`request.json`、报告和模型工件，重放可复现；旧请求无这两个字段，重放语义不变。

`GET /datasets/{id}` 新增可选查询参数 `filter_partition`（train/validation/test）与 `filter_label`（0/1），仅对 JSON 详情生效（format=csv 不变，仍按 partition 导出完整文件）；筛选后的总数放在 `member_total`，分页按筛选结果计数。下载不受筛选影响。

变更记录：`openspec/changes/add-dataset-table-and-feature-choice`，模型版本 `research-lr-rf-v4`。OpenAPI 见 [bootstrap-openapi.json](contracts/bootstrap-openapi.json)。

## 第二十六阶段十四维行级与比例自选增量（2026-11-12）

无数据库迁移。数据集版本升为 `published-binary-12-v2`：每个 `dataset_member` 的 source_json 新增 `fix`（布尔，来自上游已发布修复元数据，不进训练特征）与 `lt`（改动前文件总行数；存储的上游源没有 lt，恒为 null 并带 `lt_missing_reason="upstream_source_omits_lt"`），成员一致性校验（重试续跑）把这两个字段一并比较；摘要新增 `auxiliary_features`/`lt_source` 并把 lt 缺失列入 limitations。CSV 工件表头以 `...,fix,lt` 结尾，fix 写布尔字面量、lt 缺失留空。

`POST /datasets` 的 `validation_ratio` 下限由大于 0 放宽为大于等于 0（0 表示不切验证分区）；三比例总和必须为 1、train/test 必须大于 0，不合法 422 不落任务。两分区数据集的摘要与 CSV 工件只有 train/test；下载不存在的分区（如 validation）返回 404 `DATA_PARTITION_ABSENT`，而不是空文件。

无验证分区的训练（模型版本仍为 `research-lr-rf-v4`）：在训练分区内按事件时间切前后两段，前段拟合校准器、后段定门槛，流程与有验证分区同构；报告 `calibration.method` 记为 train-chronological-sigmoid-logit-v1、`calibration_partition="train"`，门槛指标键为 `train_threshold`（有验证分区时仍为 `validation_threshold`），limitations 记录 `no_validation_partition_train_internal_calibration`；此类模型的风险列表默认分区为 `("test",)`。审计仍按实际存在的分区过滤。

变更记录：`openspec/changes/add-dataset-14dim-and-split-choice`。OpenAPI 见 [bootstrap-openapi.json](contracts/bootstrap-openapi.json)（validation_ratio 下限已重导出）。

## 第二十七阶段公开数据集导入（2026-11-13）

无数据库迁移、无新表。导入文件被归一化为与内置 apachejit 资产同构的密封资产目录（source 下三个 CSV + acquisition.json、normalized.jsonl、quality.json、manifest.json），资产编号 `asset_id = content_hash(identity)`，identity 含列映射、许可声明与全部文件摘要：同文件同映射同许可 → 同一资产（幂等），不同映射或许可 → 新资产。导入 acquisition 记录 `source_kind="user_import"`、`upstream_code_executed=false`、`import_license_declaration`、`import_columns`、`fix_column_mapped`，不落获取时间戳（导入的获取时间即 first_stored_at；时间戳进 identity 会破坏幂等键）。

三个端点（前缀 `/api/v1/assets`）：

- `GET /assets/import-columns?path=`（Admin）：读服务器本地文件首行，返回列名列表。
- `POST /assets/import`（Member）：请求体为原始文件字节（CSV 或 JSONL、UTF-8，容忍 BOM），查询参数 `columns`（JSON 对象：canonical_repository / commit_id / event_epoch / label 四个身份列与 la～asexp 十二个数值特征列必填，fix 可选）与 `license`（CC-BY-4.0 / CC0-1.0 / Apache-2.0 / MIT / OTHER）。上限 20,000 行、32 MB。
- `POST /assets/import-from-path`（Admin）：JSON `{"path", "columns", "license"}`，走同一密封管线。

导入错误码（422）：`DATASET_IMPORT_COLUMNS_INVALID`（未知字段、缺必填列并列出缺口、同一列映射多个字段、列名不合法）、`DATASET_IMPORT_ROW_INVALID`（标签只接受 0/1/True/False、时间必须是 0～4102444800 整数、数值特征必须是非负有限数、fix 只接受 True/False）、`DATASET_IMPORT_FILE_INVALID`（空文件、非 UTF-8、非法 JSON 行、CSV 表头缺失或重复、无数据行）、`DATASET_IMPORT_LIMIT`（行数或字节超限）、`DATASET_IMPORT_LICENSE_INVALID`、`DATASET_IMPORT_PATH_INVALID`（路径通道）。

导入语义（prepare 消费导入资产时生效）：成员身份键为任意 ≤64 字符提交号 + ≤128 字符仓库名（不要求 apache/ 前缀与 40 位十六进制）；摘要与成员标记 `event_clock="user_declared_event_epoch_UTC"`、`label_confidence="user_declared_import_label"`、`target="user_declared_import_label"`；fix 列已映射时成员 fix 为布尔，未映射时 fix 为 null 且带 `fix_missing_reason="import_source_omits_fix"`、limitations 增加 `fix_unavailable_in_imported_source`；时间窗口类合并（hadoop 同月同仓库去重）只对内置资产生效。资产预览返回 `source_kind`（user_import / builtin_asset），列表与详情据此区分「导入/内置」。

变更记录：`openspec/changes/add-public-dataset-import`。OpenAPI 见 [bootstrap-openapi.json](contracts/bootstrap-openapi.json)（已重导出）。

## 第二十八阶段模型池复用（2026-11-17）

新增 `model_pool` 表（迁移 0013）：池条目保存插件、超参、特征合同（features/forms）与估计器参数的密封工件引用（artifact_uri / artifact_sha256 / artifact_size）；`source_kind` 区分 preset（预置基线）与 run（用户把成功运行加入池），用户条目带 `source_run_id` 与 `owner_id`；`status` 为 active/removed（移除只标记，不删工件）；`code_sha` 记录训练时代码指纹，跨代码版本的条目不能复用（防静默混用旧参数）。预置基线用内置 apachejit 资产按默认配置训练、随代码版本注册（名称 `preset-{lr|rf}-{VERSION}`，幂等），无所有者，只能由管理员移除。

端点（前缀 `/api/v1`）：

- `GET /model-pool?page=&page_size=`：活跃池条目列表，含插件、参数、特征与形式的契约摘要。
- `POST /model-runs/{run_id}/pool`（Member，201）：把一次成功运行的估计器参数抽入池（只取参数，丢弃校准器与门槛）；同一运行重复加入幂等返回原条目。
- `DELETE /model-pool/{entry_id}`（Member）：条目所有者或 Admin 移除（预置条目仅 Admin）。
- `POST /model-runs` 请求体扩展 `reuse_from`（显式池条目 id）与 `reuse_policy: "auto"`（按插件 + 超参 + 特征集 + 特征形式四元组精确匹配，命中多个取最新）。

复用语义：绑定发生在训练任务创建时，把 `reuse`（池条目 id、来源、契约）写进请求；执行时子进程跳过估计器拟合，标准化统计、校准器与门槛全部在新数据集上重做。显式指定的条目契约不一致 → 422 `MODEL_POOL_CONTRACT_MISMATCH`（不回退、不创建训练）；旧代码版本条目 → 409 `MODEL_POOL_VERSION_CONFLICT`；自动匹配零命中 → 从零训练，报告 limitations 记录 `pool_auto_match_none_trained_from_scratch`。复用训练报告新增 `reused_from` 与 limitation `estimator_parameters_reused_from_pool_calibration_threshold_refit`，评估指标、风险列表与从零训练同构；复用不改变发布资格。子进程启动前二次校验池条目（active、契约、工件摘要），条目被移除或工件被篡改会让训练失败，而不是静默复用。

错误码：`MODEL_POOL_NOT_FOUND`（404）、`MODEL_POOL_CONTRACT_MISMATCH`（422）、`MODEL_POOL_VERSION_CONFLICT`（409）、`MODEL_POOL_FORBIDDEN`（403）、`MODEL_POOL_INVALID`、`MODEL_POOL_SOURCE_INVALID`（409）、`MODEL_POOL_ARTIFACT_DRIFT`、`MODEL_POOL_ARTIFACT_UNTRUSTED`、`MODEL_POOL_ARTIFACT_MISSING`、`MODEL_POOL_ARTIFACT_LIMIT`、`MODEL_POOL_PRESET_ASSET_MISSING`（409）。

变更记录：`openspec/changes/add-model-pool-reuse`。OpenAPI 见 [bootstrap-openapi.json](contracts/bootstrap-openapi.json)（已重导出）。

## 第二十九阶段修复参考检索（2026-11-18）

无数据库迁移、无新表。修复参考检索是只读能力：从同一仓库已采集的全部修复提交（含时间上晚于目标提交的修复）里按相似度排序返回参考案例，检索材料不参与模型训练。

端点（前缀 `/api/v1`）：

- `GET /repositories/{repository_id}/fix-recommendations?sha=&limit=`（Viewer 及以上）：目标提交的修复参考列表。查询参数 `sha` 为目标提交编号（7～64 字符），`limit` 默认 20、上限 100。响应含 `items`（每条：fix_sha、message_summary、touched_files、evidence_level、similarity 的 file_overlap/file_path_overlap/feature_distance/evidence_rank）、`total`（匹配总数，可大于 limit）、`limit`、`rule_version`（本次检索使用的修复证据规则版本）、`target` 与 `scope`（`repository_full_history_including_later_fixes`）。

相似度排序：触及文件重叠数量降序 → 路径重合数降序 → 十四维特征距离升序（两边都缺失或没有特征轮次时为 null，排后）→ 证据把握等级降序（高 > 中 > 低）→ 提交编号升序。候选修复口径与 SZZ 冻结一致：规则命中且已确认，或规则命中未复核。目标提交自身不进入参考列表。

错误码：`FIX_RECOMMEND_COMMIT_NOT_FOUND`（404，提交不在该仓库解析历史里）、`FIX_RECOMMEND_REPOSITORY_NOT_FOUND`（404）、`FIX_RECOMMEND_LIMIT_INVALID`（422）。

变更记录：`openspec/changes/add-fix-recommendations`。OpenAPI 见 [bootstrap-openapi.json](contracts/bootstrap-openapi.json)（已重导出）。

## 第三十阶段训练预测分离与并发契约（2026-11-18）

无数据库迁移、无新表——本阶段把已在架构里的边界写成明确契约并用测试固化。

**分离契约**：训练与数据集构建请求一律 202 落任务队列（`POST /model-runs`、`POST /datasets`），执行走 worker 租约与 outbox；预测（`GET /model-runs/{id}/risk-items` 与候选/批量预测）由在线服务同步读取已注册模型的密封工件（哈希校验的 model.skops/report.json/probabilities.csv），不产生任务队列消息、不获取任务租约、不等待任何训练任务。训练任务排队或卡死（租约过期未恢复）不影响既有已注册模型的预测。注册发布是训练到预测的唯一通道：任务成功与工件发布在同一事务完成，未注册模型任何状态都不可预测（409 `MODEL_NOT_READY`），已注册运行的任务不可重试（409 `MODEL_STATE_CONFLICT`），预测结果在任务状态查询前后保持一致。

**并发三规则**：① 幂等去重——幂等登记与任务创建在同一事务，`(type, scope_key, idempotency_key)` 唯一约束裁决并发同键请求，其余请求重放返回同一任务标识；② 租约串行——worker 按任务租约一次执行一个实例，执行中崩溃（租约过期）由 reconcile 产出重试任务恢复，终态与一次成功执行一致；③ 所有权隔离——任务按 `user.id + ":" + type` 分 scope，跨用户取消/重试/管理一律 403，产物与报告各归各主。

变更记录：`openspec/changes/add-training-prediction-separation-and-concurrency`。

## 第三十一阶段纵向数据集接入（2026-11-19）

新增 `dataset_observation` 表（迁移 0014，接在 model_pool 之后）：每个数据集版本最多一条观察关系，记下仓库、已接受的特征轮次、1～32 个 SZZ 轮次与绑定摘要。降级在动第一条 DDL 前预检下游链，只要下游还有数据就拒绝，做法与 0011～0013 一致，避免删表之后版本没回退的半截状态。

`POST /datasets` 的请求体新增来源分支：

| 来源 | 必填字段 | 含义 |
|---|---|---|
| `asset`（默认） | `asset_id`、`source_hash` | 内置或导入的公开数据资产，行为与旧版本一致 |
| `repository` | `repository_id`、`feature_run_id`、`szz_run_ids`（1～32 个） | 已接受仓库的冻结轮次组合，切分政策字段不变 |

两种来源互斥：仓库来源带资产字段、资产来源带轮次字段、缺字段或轮次数越界，都在任务创建前返回 422。仓库来源先冻结观察关系再做构建：同一仓库、同一轮次组合与同一切分政策的重复请求返回同一数据集版本，重试沿用原关系而不新建绑定；换一个轮次组合不会被旧绑定覆盖。绑定摘要像一次性的封条——封条相同就认作同一份数据，封条不同就另起一版，既不拆封重切也不把旧内容悄悄换成新的。

构建把审计结论换成成员行时，十二个数值特征按固定顺序统一转成浮点数（内核可能产出整数，只有统一表示才能让 CSV 往返后的内容摘要一致），缺任一特征的行直接排除、绝不插补。审计说两类不齐或覆盖不完整时，任务失败并把数量与原因写进错误信息，明确「不移动切分边界、不伪造样本」。真实小仓库探针的 buggy 标签本来就不足，所以正路径用合成审计替身验证全链路（含观察落库、幂等与训练注册），真实仓库走明确拒绝路径。

错误码：`DATA_OBSERVATION_SELECTION_INVALID`（422，来源字段、轮次组合或 UUID 不合法）、`DATA_MATURE_SAMPLES_INSUFFICIENT`（任务失败，成熟两类样本不足）、`DATA_FEATURE_COVERAGE_INCOMPLETE`（任务失败，特征轮次不是全历史）。原有的 `DATA_OBSERVATION_TIME_UNVERIFIED`、`DATA_OBSERVATION_INVALID` 继续由成熟度内核给出。

变更记录：`openspec/changes/add-feature-dataset`。OpenAPI 见 [bootstrap-openapi.json](contracts/bootstrap-openapi.json)（已重导出）。


## 第三十二阶段反馈批接口（2026-12-16）

训练请求 `POST /api/v1/model-runs` 新增 cleaning（deduplicate/missing_policy/
outlier_percentile）与 selector（algorithm/k/correlation_threshold）字段（Pydantic
契约，非法载荷 422）。新增 `GET /datasets/{id}?format=csv&partition=all`（总和二维
数据集，split 列 + CSV_FIELDS）、`GET /datasets/{id}/distribution`、
`GET /model-runs/{id}/evaluation`（曲线/重要性/阈值定义/树文本，由工件重算）、
`GET /model-runs/{id}/consistency?other=`（交叉判定与保守选择策略）。模型列表/详情
新增 display_number（{plugin}-{seq:03d}）。无新迁移。见 [反馈批报告](reports/2026-12-16-第三十二阶段Sprint3反馈批报告.md)。
