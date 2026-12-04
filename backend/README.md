# Streamchat 后端工作流

需要 Python 3.11 或更新版本。进入 `backend` 后安装项目和测试依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest
```

## 暂停与恢复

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
结果中的 `image_url` 是本地文件 URI。可通过 `build_graph(output_dir=...)` 或
`STREAMCHAT_IMAGE_DIR` 指定输出目录。
