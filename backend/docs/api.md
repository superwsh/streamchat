# HTTP API

以下路径相对于后端地址。本地开发默认使用 `http://127.0.0.1:8000`，可在
`/docs` 查看生成的 OpenAPI 文档。创建和恢复请求接收 `application/json`，
成功时返回 HTTP `200` 和 [SSE 事件流](sse.md)。

## 创建与恢复

### POST /api/runs

```json
{"message":"生成一张未来城市的图片"}
```

服务为每次请求分配新的 `run_id`，并通过第一条 `run.started` 事件返回。
`message` 为非空白文本，可包含中文、换行和可用于 SVG 的字符。到达审批节点后，
服务保存 checkpoint，发送 `approval.required` 并关闭本次流。

可选字段 `conversation_id` 接收客户端生成的 UUID v4。同一会话的各轮创建请求使用相同的 ID。

### POST /api/runs/{run_id}/resume

提交同一个 `run_id` 和以下 JSON 请求体之一。

| 请求体 | 行为 |
| --- | --- |
| `{"decision":"approve"}` | 使用已保存的提示词生成图片。 |
| `{"decision":"edit_approve","edited_prompt":"雨夜中的未来城市"}` | 使用提交的非空白提示词生成图片。 |
| `{"decision":"reject"}` | 将状态置为 `REJECTED` 并结束任务。 |

调试时可在通过审批的请求中添加 `"simulate_image_failure": true`。该任务进入生图节点后
会发出模拟失败事件；其他任务使用各自的审批参数。

服务在接受恢复前原子读取和更新任务状态。只有处于 `WAITING_APPROVAL` 的任务可以
开始恢复，接受后立即转为 `RUNNING`。并发提交或重复确认返回 `409`，响应格式如下。

```json
{"detail":{"message":"任务当前不可审批","status":"RUNNING"}}
```

## 查询

### GET /api/conversations/{conversation_id}/runs

返回按创建顺序排列的任务快照数组，包含已完成、失败、拒绝、取消和正在进行的轮次。
格式与单任务查询一致。尚无任务的会话返回空数组。对话历史保存在当前后端进程内。

### POST /api/runs/{run_id}/cancel

取消正在执行或等待审批的任务，返回 HTTP `200` 和任务快照。取消后的状态为
`CANCELLED`，可通过 SSE 接收或补发 `run.cancelled`。重复取消返回当前快照。
任务已经完成、失败或被拒绝时，返回已有终态。任务不存在时返回 `404`。

### GET /api/runs/{run_id}/events

返回原任务的 SSE 历史和随后到达的新事件。传 `?after=N` 或 `Last-Event-ID: N`，
服务从第 `N + 1` 条事件发送，请求头优先。缺省值为 0。补发不改变任务状态，
待审批或已结束时发完该阶段的剩余事件即关闭。游标超过最新序号返回 `409`，
非法游标返回 `422`，任务不存在返回 `404`。

### GET /api/runs/{run_id}

返回 HTTP `200` 和任务快照。客户端可以在 SSE 流传输期间查询，也可以在断连后查询。

| 字段 | 含义 |
| --- | --- |
| `run_id`、`user_input` | 任务标识和原始用户输入。 |
| `status` | `RUNNING`、`WAITING_APPROVAL`、`COMPLETED`、`REJECTED`、`FAILED` 或 `CANCELLED`。 |
| `current_step` | 正在执行或最近执行的节点。可能为 `search`、`prompt`、`approval`、`generate_image`、`final_response`。 |
| `search_results` | 搜索结果数组，元素含 `title`、`description`、`url`。初始值为空数组。 |
| `prompt`、`prompt_explanation` | 当前提示词和生成说明。接受修改后，`prompt` 保存实际生图提示词。 |
| `approval_id`、`approval_decision` | 已发出审批的标识和已应用的审批决定。 |
| `generated_image` | 图片元数据，含 `image_id`、`image_url`、`prompt`、`mime_type`、`width`、`height`。 |
| `final_response`、`error` | 完整回复和可公开的错误信息。 |
| `partial_response` | 已发送但尚未完成的回复，供刷新恢复。回复完成后，完整文本由 `final_response` 返回。 |
| `created_at`、`updated_at` | UTC ISO 8601 时间。 |

执行中尚未产生的可选结果字段为 `null`。流内终态事件发送前，对应的查询状态已更新。
运行异常时，服务把任务标为 `FAILED`。

### GET /api/images/{image_id}.svg

返回 HTTP `200` 和 `image/svg+xml`。使用 `image.completed` 事件或任务快照中的
`image_url` 获取图片。该值是相对于后端地址的路径。无效或不存在的图片 ID 返回 `404`。

### GET /health

返回 HTTP `200` 和 `{"status":"ok"}`。

## 错误响应

| HTTP 状态 | 条件 |
| --- | --- |
| `404` | 任务或图片不存在。 |
| `409` | 任务当前不可审批，或补发游标超过当前的最后序号。审批冲突的 `detail.status` 包含当前状态。 |
| `422` | 请求体验证失败。`detail` 为错误数组，每项包含 `loc`、`msg` 和 `type`。 |

SSE 开始后的执行错误通过 `error` 和 `run.failed` 事件返回，HTTP 状态保持 `200`。
