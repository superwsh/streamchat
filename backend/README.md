# Streamchat 后端

需要 Python 3.11 或更新版本。进入 `backend` 后安装项目和测试依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

## 启动 HTTP 服务

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

任务记录、SSE 事件历史和 LangGraph 检查点保存在服务进程内。使用单个 Uvicorn 服务进程，
并在同一服务实例上提交审批。浏览器关闭 SSE 连接后，服务继续执行已接受的操作，
可用任务 ID 查询状态或按 `seq` 补发。服务重启后，已有 SVG 文件仍在输出目录，
任务记录、事件历史和待审批检查点随进程结束而清除。

## 接口与测试

- [API 文档](docs/api.md)包含请求参数、查询字段、状态和错误码。
- [SSE 协议](docs/sse.md)包含事件顺序、数据结构、心跳和断连后的查询流程。

运行全部测试。真实 HTTP 测试会在本机回环地址启动 Uvicorn，并通过 HTTPX 读取 SSE。

```powershell
.\.venv\Scripts\python.exe -m pytest -vv
```

## 浏览器联调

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

断线时保存已处理的最后一个 `seq`，使用 `GET /api/runs/{run_id}/events?after={seq}`
重连。补发和实时事件使用同一种帧格式。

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
`InMemorySaver` 中。恢复时 LangGraph 从 Approval 节点开头执行，Search 和 Prompt
已在此前的 checkpoint 中。HTTP 服务使用该 checkpoint 的中断 ID 定向恢复。

模拟搜索和生图默认分别耗时 1.5 秒和 4 秒。SVG 默认写入 `storage/generated`，
Python 调用结果中的 `image_url` 是本地文件 URI。可通过 `build_graph(output_dir=...)` 或
`STREAMCHAT_IMAGE_DIR` 指定输出目录。
