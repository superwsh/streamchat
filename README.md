# Streamchat

Streamchat 是一个带人工审批的 Agent 图片工作流演示项目。前端使用 Vue 3、TypeScript 和 Vite，后端使用 FastAPI 和 LangGraph。工作流依次执行模拟搜索、生成提示词、等待审批、生成 SVG 和流式回复。页面支持取消任务、替换提示词后重发，以及按事件序号补发 SSE 消息。

## 项目结构

```text
streamchat/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI 应用入口
│   │   ├── api/             # HTTP 路由和请求、响应模型
│   │   ├── application/     # 任务生命周期与事件流编排
│   │   ├── workflow/        # LangGraph 状态、节点与路由
│   │   ├── infrastructure/  # 内存任务仓库、事件历史和 SVG 生成
│   │   ├── models/          # 任务与事件领域模型
│   │   └── core/            # 配置、状态与取消机制
│   ├── docs/               # API 和 SSE 协议
│   ├── storage/generated/  # 默认 SVG 输出目录
│   ├── tests/              # pytest 单元测试与 HTTP 集成测试
│   └── pyproject.toml
└── frontend/
    ├── src/
    │   ├── api/             # HTTP 和 SSE 请求
    │   ├── components/      # 对话、审批和执行流程界面
    │   ├── composables/     # 会话、任务和 SSE 状态
    │   └── utils/           # SSE 解析等工具
    ├── package.json
    └── package-lock.json
```

## 安装

准备 Python 3.11 或更新版本，以及 Node.js 和 npm。前端建议使用 Node.js 22。下面的命令块均从仓库根目录开始执行。

### 后端

在 Windows PowerShell 中创建虚拟环境并安装项目和测试依赖。

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
```

在 macOS 或 Linux 中使用 `python3 -m venv .venv` 创建环境，再运行
`./.venv/bin/python -m pip install -e ".[test]"`。下文的后端命令也使用对应的虚拟环境解释器。

### 前端

```sh
cd frontend
npm ci
```

## 启动

从仓库根目录打开两个终端，分别启动后端和前端。

**终端 1 · 后端**

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**终端 2 · 前端**

```sh
cd frontend
npm run dev
```

打开 [前端工作台](http://127.0.0.1:5173)，点击「运行示例」即可体验流程。后端提供
[健康检查](http://127.0.0.1:8000/health)和 [OpenAPI 文档](http://127.0.0.1:8000/docs)。

前端默认连接 `http://127.0.0.1:8000`。更换后端地址时，将 `frontend/.env.example`
复制为 `frontend/.env`，修改 `VITE_API_BASE_URL`。前端换用其他地址或端口时，在后端
进程中设置 `STREAMCHAT_CORS_ORIGINS`，多个来源用逗号分隔。

任务、审批检查点和 SSE 历史保存在后端进程内。本地联调使用单个 Uvicorn 进程；重启后需创建新任务。已生成的 SVG 保存在 `backend/storage/generated/`。

## 测试

### 后端

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -vv
```

测试包含 LangGraph 审批恢复、取消、生图幂等和 SSE 断线补发。HTTP 集成测试会自行在本机回环地址启动临时 Uvicorn 服务。

### 前端

```sh
cd frontend
npm run type-check
npm run build
```

构建产物位于 `frontend/dist/`。联调时可用「断开连接」验证 SSE 补发，用「取消」和「再发一次」验证任务终止及新任务启动。

## SSE 事件列表

创建任务和提交审批各返回一条 SSE 流。每条业务事件的 JSON 使用同一结构。

| 公共字段    | 含义                                                         |
| ----------- | ------------------------------------------------------------ |
| `event`     | 事件名称，与 SSE 的 `event:` 行一致                          |
| `run_id`    | 任务 ID                                                      |
| `seq`       | 同一任务从 1 开始递增的序号，与 SSE 的 `id:` 行一致。审批前后连续编号 |
| `timestamp` | Unix 毫秒时间戳                                              |
| `data`      | 下表列出的业务字段                                           |

| 名称                | `data` 字段                                                  | 什么时候发                                                   |
| ------------------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| `run.started`       | `status`，值为 `RUNNING`                                     | 后端接受创建请求后，作为创建流的第一条事件                   |
| `search.started`    | `{}`                                                         | 模拟搜索节点开始时                                           |
| `search.completed`  | `search_results`，每项含 `title`、`description`、`url`       | 搜索返回结果时                                               |
| `prompt.generated`  | `prompt`、`explanation`                                      | 提示词与说明生成后                                           |
| `approval.required` | `approval_id`、`prompt`、`explanation`                       | 审批检查点保存且任务进入 `WAITING_APPROVAL` 后。发完关闭创建流 |
| `image.started`     | `{}`                                                         | 直接通过或修改后通过审批，生图节点开始时                     |
| `image.completed`   | `image_id`、`image_url`、`prompt`、`mime_type`、`width`、`height` | SVG 生成或复用成功，图片可获取时                             |
| `message.started`   | `{}`                                                         | 最终回复节点开始时                                           |
| `message.delta`     | `delta`，回复文本片段                                        | 逐段发送最终回复时，可出现多次，按序拼接                     |
| `message.completed` | `text`，完整回复                                             | 全部文本片段发完后                                           |
| `run.completed`     | `status`，值为 `COMPLETED` 或 `REJECTED`                     | 成功时紧随 `message.completed`，拒绝审批时直接发出。随后关闭流 |
| `error`             | `code`、`message`                                            | 工作流执行失败时，先报告可公开的错误详情                     |
| `run.failed`        | `status`，值为 `FAILED`，以及 `error`                        | 紧随 `error`，标记本轮失败并关闭流                           |
| `run.cancelled`     | `status`，值为 `CANCELLED`                                   | 用户取消正在执行或等待审批的任务后。活动流随后关闭，已关闭的审批流可通过重连补发 |

空闲连接每 15 秒发送 `: heartbeat` 注释。心跳没有业务序号。按最后处理的序号重连时，调用 `GET /api/runs/{run_id}/events?after=N`，服务从 `N + 1` 补发并继续推送实时事件。也可用 `Last-Event-ID: N`，请求头优先。[SSE 协议](backend/docs/sse.md)

## 任务状态流转

```mermaid
flowchart TD
    New([创建任务]) --> Search["RUNNING · 搜索、生成提示词"]
    Search -->|审批检查点保存| Approval["WAITING_APPROVAL · 等待确认"]
    Approval -->|通过或修改后通过| Render["RUNNING · 生图、流式回复"]
    Approval -->|拒绝| Rejected([REJECTED])
    Render -->|图片及回复完成| Completed([COMPLETED])
    Search -->|执行错误| Failed([FAILED])
    Render -->|生图或回复失败| Failed
    Search -->|取消| Cancelled([CANCELLED])
    Approval -->|取消或再发一次| Cancelled
    Render -->|取消或再发一次| Cancelled
```

两个执行阶段对外都使用 `RUNNING`。点击「再发一次」时，页面等待旧任务的取消请求成功，再创建新任务。新任务拥有自己的 `run_id`，从搜索开始。

## 交互规则

1. **确认卡片还挂着时发送新消息：** 用户可以继续编辑输入框，普通「发送」按钮和回车发送会被拦住，旧卡片继续等待审批。要换新需求，点击「再发一次」。页面先取消旧任务，旧卡片随之关闭，再用输入框内容创建新任务。输入框为空时重发最近一条用户消息。旧对话和取消结果保留在当前页面；若取消请求未确认，本次重发停止。
2. **生图失败：** 我的考虑是应该有重试的，重试3次仍然失败再给用户提示，这里为了演示方便，Agent 直接结束本轮，按顺序发送 `error`（生图错误码为 `SVG_GENERATION_FAILED`）和 `run.failed`，将任务标记为 `FAILED`，页面展示失败原因。由用户点击「再发一次」或发送新消息开启下一轮。
3. **刷新页面，页面恢复：** 页面从浏览器保存的会话 ID 查询后端，按创建顺序重建当前会话的全部轮次，包括用户输入、图片、回复和失败、取消或拒绝结果。流程面板显示最新一轮。点击「新建任务」开始独立会话。

| 操作     | 读取的数据                                                   | 行为                                                         |
| -------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| 刷新页面 | `GET /api/conversations/{conversation_id}/runs` 从应用的内存任务仓库返回整个会话 | 重建历史轮次与当前任务。待确认时恢复审批卡片，执行中每 1.5 秒查询当前任务快照 |
| 提交审批 | LangGraph `InMemorySaver` 中原 `thread_id` 的检查点及待处理的中断 ID | 服务端传入 `Command(resume=...)`，从审批节点继续执行         |
| 重连 SSE | 应用的 SSE 事件历史和客户端最后处理的 `seq`                  | 补发遗漏事件，随后接收实时事件                               |

应用在 LangGraph 阶段结束时通过 `aget_state()` 读取检查点，同步审批状态和运行结果。查询接口还会返回执行中的节点进度、取消状态和应用层流式输出进度。当前检查点、任务记录和事件历史均在内存中，生命周期与后端进程一致。

## 更多文档

- [后端使用说明](backend/README.md) · [HTTP API](backend/docs/api.md) · [SSE 协议](backend/docs/sse.md)
- [前端使用说明](frontend/README.md)
