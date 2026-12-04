# SSE 协议

`POST /api/runs` 和 `POST /api/runs/{run_id}/resume` 分别建立一次 SSE 连接。
响应使用 UTF-8 和 `Content-Type: text/event-stream`，并设置 `Cache-Control: no-cache`
和 `X-Accel-Buffering: no`。

## 帧格式

```text
id: 2
event: search.started
data: {"event":"search.started","run_id":"example","timestamp":1796342400000,"data":{},"seq":2}

```

每条业务帧包含 `id:`、`event:`、单行 JSON 和一个空行。JSON 包含 `event`、`run_id`、
`timestamp`、`data` 和 `seq`。时间戳是 Unix 毫秒。`id:` 与 `seq` 相同，
同一任务从 1 连续编号，提交审批后继续沿用已有序号。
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
- 显式取消任务时，服务追加 `run.cancelled` 并结束活动流。待审批阶段已经关闭的流可通过重连补发取消事件。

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
| `run.cancelled` | `status` 为 `CANCELLED`。 |
| `error` | `code`、`message`。错误码包括 `SVG_GENERATION_FAILED`、`WORKFLOW_FAILED`、`WORKFLOW_CANCELLED`。 |

## 断连与重新查询

客户端关闭连接时，已经提交的任务继续推进至审批或终态。用已知的 `run_id`
调用 `GET /api/runs/{run_id}` 重新读取快照。若查询到 `WAITING_APPROVAL`，
可提交审批。若查询到 `RUNNING`，可继续查询。终态快照包含当时的图片、回复或错误。

用最后一条已处理业务事件的 `seq` 重新订阅原任务。

```http
GET /api/runs/{run_id}/events?after=12
```

此请求从序号 13 开始补发，补完历史后接收新事件。可用 `Last-Event-ID: 12` 表达同一游标，
请求头优先于查询参数。省略游标或传 0 可读取完整历史。心跳注释没有序号，补发事件保留
原序号和时间戳。客户端应在成功处理事件后保存该任务的最新序号。

重连流在所订阅的执行阶段到达审批或终态时关闭。阶段已结束时，服务发完剩余历史即关闭，
游标已在该阶段末尾时返回空流。审批依然使用 `POST /api/runs/{run_id}/resume`。
补发历史保存在当前服务进程内，与任务快照和 checkpoint 同生命周期。在收到
`run.started` 前断连的客户端可能尚未取得任务 ID。
