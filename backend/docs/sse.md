# SSE 协议

`POST /api/runs` 和 `POST /api/runs/{run_id}/resume` 分别建立一次 SSE 连接。
响应使用 UTF-8 和 `Content-Type: text/event-stream`，并设置 `Cache-Control: no-cache`
和 `X-Accel-Buffering: no`。

## 帧格式

```text
event: search.started
data: {"event":"search.started","run_id":"example","timestamp":1796342400000,"data":{}}

```

每条业务帧由事件名、单行 JSON 和一个空行组成。JSON 包含 `event`、`run_id`、
`timestamp` 和 `data`。事件名与 `event:` 行一致，时间戳是 Unix 毫秒。
客户端按接收顺序处理。网络块可能包含多个帧或半个 UTF-8 字符，浏览器可以通过
`TextDecoderStream` 增量解码，并以空行切分帧。空闲 15 秒时，服务发送
`: heartbeat\n\n`，客户端可跳过此注释帧。

## 事件顺序

- 创建后进入待审批时，依次发送 `run.started`、`search.started`、`search.completed`、
  `prompt.generated`、`approval.required`，然后关闭创建流。
- 通过或修改后通过时，恢复流依次发送 `image.started`、`image.completed`、
  `message.started`、若干条 `message.delta`、`message.completed`、`run.completed`。
- 拒绝时，恢复流发送 `run.completed`，其中 `data.status` 为 `REJECTED`。
- 执行失败时，流先保留已发出的进度，再发送 `error`、`run.failed` 并关闭。
  生图失败时，`image.started` 后直接发送这两条错误事件。

## 事件数据

| 事件 | `data` 字段 |
| --- | --- |
| `run.started` | `status` 为 `RUNNING`。 |
| `search.started` | 空对象。 |
| `search.completed` | `search_results` 数组。元素含 `title`、`description`、`url`。 |
| `prompt.generated` | `prompt`、`explanation`。 |
| `approval.required` | `approval_id`、`prompt`、`explanation`。收到后可提交恢复。 |
| `image.started` | 空对象。 |
| `image.completed` | `image_id`、`image_url`、`prompt`、`mime_type`、`width`、`height`。 |
| `message.started` | 空对象。 |
| `message.delta` | `delta` 为文本片段，按顺序拼接后得到完整回复。 |
| `message.completed` | `text` 为完整回复。 |
| `run.completed` | `status` 为 `COMPLETED` 或 `REJECTED`。 |
| `run.failed` | `status` 为 `FAILED`，`error` 为错误摘要。 |
| `error` | `code`、`message`。错误码包括 `SVG_GENERATION_FAILED`、`WORKFLOW_FAILED`、`WORKFLOW_CANCELLED`。 |

## 断连与重新查询

客户端关闭连接时，已经提交的任务继续推进至审批或终态。用已知的 `run_id`
调用 `GET /api/runs/{run_id}` 重新读取快照。若查询到 `WAITING_APPROVAL`，
可提交审批。若查询到 `RUNNING`，可继续查询。终态快照包含当时的图片、回复或错误。

每条流对应一次 POST 操作，服务通过任务快照提供断连后的状态恢复。重新 POST
创建任务会分配新的 `run_id`，已接受的审批再次提交会返回 HTTP `409`。
在收到 `run.started` 前断连的客户端可能尚未取得任务 ID。
