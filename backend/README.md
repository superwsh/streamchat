# Streamchat 后端

需要 Python 3.11 或更新版本。进入 `backend` 后安装项目和测试依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest
```

## 启动 HTTP 服务

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

任务记录和 LangGraph 检查点保存在服务进程内。请使用单个 Uvicorn worker，
并在同一服务实例上提交审批。浏览器关闭 SSE 连接后，已经接受的操作继续执行，
可通过查询接口获取当前状态。

| 方法和路径 | 响应 |
| --- | --- |
| `POST /api/runs` | 接收 `{"message":"未来科技城市"}`，返回 SSE，暂停时以 `approval.required` 结束本次响应。 |
| `POST /api/runs/{run_id}/resume` | 接收 `{"decision":"approve"}`、`{"decision":"edit_approve","edited_prompt":"雨中的未来城市"}` 或 `{"decision":"reject"}`，返回 SSE。 |
| `GET /api/runs/{run_id}` | 返回状态、当前节点、搜索结果、提示词、审批、图片和最终回复。 |
| `GET /api/images/{image_id}.svg` | 返回 `image/svg+xml` 文件。 |
| `GET /health` | 返回 `{"status":"ok"}`。 |

请求体验证失败返回 HTTP `422`。找不到任务或图片返回 `404`。审批正在执行、
任务已结束或尚未进入审批节点时，恢复请求返回 `409`。已经开始的流通过
`error` 和 `run.failed` 报告执行错误。

## SSE 协议

每条业务事件使用以下格式，`timestamp` 为 Unix 毫秒时间戳。空行标记事件结束，
空闲连接每 15 秒发送一条 `: heartbeat` 注释。

```text
event: search.started
data: {"event":"search.started","run_id":"example","timestamp":1796342400000,"data":{}}

```

| 事件 | `data` 字段 |
| --- | --- |
| `run.started` | `status` |
| `search.started` | 空对象 |
| `search.completed` | `search_results` |
| `prompt.generated` | `prompt`、`explanation` |
| `approval.required` | `approval_id`、`prompt`、`explanation` |
| `image.started` | 空对象 |
| `image.completed` | `image_id`、`image_url`、`prompt`、`mime_type`、`width`、`height` |
| `message.started` | 空对象 |
| `message.delta` | `delta` |
| `message.completed` | `text` |
| `run.completed` | `status`，值为 `COMPLETED` 或 `REJECTED` |
| `run.failed` | `status`、`error` |
| `error` | `code`、`message` |

### 浏览器联调

默认允许本地 Vite 开发页从 `http://localhost:5173` 或 `http://127.0.0.1:5173`
跨域访问。其他站点在服务进程中设置逗号分隔的 `STREAMCHAT_CORS_ORIGINS`。
跨域页面可用 `new URL(image_url, apiBase)` 解析图片地址。

```javascript
async function postRunStream(apiBase, path, body, onEvent) {
  const response = await fetch(new URL(path, apiBase), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status} ${await response.text()}`);
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;

      let end;
      while ((end = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, end);
        buffer = buffer.slice(end + 2);
        const data = frame.split("\n").find((line) => line.startsWith("data: "));
        if (data) onEvent(JSON.parse(data.slice(6)));
      }
    }
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
}

const apiBase = "http://127.0.0.1:8000";
let runId;
await postRunStream(apiBase, "/api/runs", { message: "未来科技城市" }, (event) => {
  runId = event.run_id;
  console.log(event);
});

// 用户确认后，用同一个 run_id 发起新的 POST 流。
await postRunStream(apiBase, `/api/runs/${runId}/resume`, { decision: "approve" }, console.log);
```

## 直接调用 Python 工作流

在同一个 Python 进程中运行以下示例。每次新建任务都分配唯一的 `run_id` 和
`thread_id`。恢复时复用原来的图和配置。

```python
from uuid import uuid4

from langgraph.types import Command

from app.workflow.graph import build_graph

graph = build_graph()
run_id = uuid4().hex
config = {"configurable": {"thread_id": uuid4().hex}}

paused = graph.invoke(
    {"run_id": run_id, "user_input": "帮我生成一张未来科技城市的图片"},
    config=config,
    version="v2",
)
print(paused.interrupts[0].value)

resumed = graph.invoke(
    Command(resume={"decision": "edit_approve", "edited_prompt": "雨中的未来城市，青色霓虹"}),
    config=config,
    version="v2",
)
print(resumed.value["final_response"])
print(resumed.value["generated_image"]["image_url"])
```

`approve` 使用当前提示词。`edit_approve` 需要提供非空的 `edited_prompt`。
`reject` 将任务状态置为 `REJECTED` 并直接结束。暂停时可以通过
`graph.get_state(config)` 查看 `WAITING_APPROVAL` 状态。检查点保存在当前图的
`InMemorySaver` 中。

模拟搜索和生图默认分别耗时 1.5 秒和 4 秒。SVG 默认写入 `storage/generated`，
Python 调用结果中的 `image_url` 是本地文件 URI。可通过 `build_graph(output_dir=...)` 或
`STREAMCHAT_IMAGE_DIR` 指定输出目录。
