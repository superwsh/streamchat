# Agent Workflow Frontend

工作台从 FastAPI 接收搜索结果、提示词和人工确认请求。审批后展示服务端生成的 SVG 和流式回复。点击「运行示例」会使用预填需求创建一条真实任务。

## 本地启动

先按 [后端启动说明](../backend/README.md) 安装依赖，并在 `backend/` 中启动 FastAPI。默认后端地址为 `http://127.0.0.1:8000`。建议使用 Node.js 22 LTS 启动前端。

```sh
cd frontend
npm install
npm run dev
```

## 类型检查与构建

```sh
npm run type-check
npm run build
```

## 环境变量和跨域

使用不同后端地址时，将 `.env.example` 复制为 `.env`，修改 `VITE_API_BASE_URL` 并重启 Vite。后端默认允许 `http://localhost:5173` 和 `http://127.0.0.1:5173`。使用其他前端地址时，请在后端配置 `STREAMCHAT_CORS_ORIGINS`。

## 数据流

- 创建和审批分别订阅 `POST /api/runs` 与 `POST /api/runs/{run_id}/resume` 的 SSE 响应。浏览器用 Fetch 和 ReadableStream 按顺序处理业务事件。
- 创建流收到审批请求后结束。确认、修改后确认或拒绝时，使用相同的任务 ID 建立恢复流。
- 页面刷新时用本地会话 ID 查询 `GET /api/conversations/{conversation_id}/runs`，恢复全部轮次和最新一轮的流程。意外断线时通过 `GET /api/runs/{run_id}` 恢复当前任务快照。当前任务仍在执行时每 1.5 秒查询一次，直到待确认或终态。
- SSE 连续 45 秒未收到数据时触发恢复查询，后端心跳也计入接收数据。关闭页面或开始新任务会取消前端旧连接和查询。后端已受理的任务会继续执行。

### 恢复边界

标题栏的「断开连接」使用 `GET /api/runs/{run_id}/events?after={seq}` 补发。刷新页面时，对话内容从后端读取，浏览器本地保存会话 ID 和最近任务 ID。点击「新建任务」会开始独立会话。对话、事件历史和审批检查点随当前后端进程结束而失效。

参见 [HTTP API](../backend/docs/api.md) 和 [SSE 协议](../backend/docs/sse.md)。

## 第三阶段联调报告

在 2026-12-04 使用本地 FastAPI、Vite 和 Chrome 完成联调。断流、延迟响应、查询失败和图片加载失败场景由测试端注入故障，任务结果仍来自实际后端。

| 场景 | 验证结果 |
| --- | --- |
| 健康检查与创建任务 | 通过。页面显示后端在线。`POST /api/runs` 返回 `run.started`、`search.started`、`search.completed`、`prompt.generated` 和 `approval.required`。工作台显示真实搜索结果与提示词，保存服务端返回的 `run_id`。 |
| `approve` 与 `edit_approve` | 通过。使用相同任务 ID 调用恢复接口，分别使用原提示词和编辑后的提示词。验证提交中禁用重复操作、请求体无效时保留编辑内容。 |
| 生图与最终回复 | 通过。接收 `image.started`、`image.completed`、`message.started`、`message.delta`、`message.completed` 和 `run.completed`。逐段追加文本，完成时与快照中的完整回复一致。后端 SVG 地址可打开，图片加载失败后可单独重试。 |
| `reject` | 通过。后端返回 `run.completed / REJECTED`，生图和回复节点显示已跳过。 |
| 页面刷新与断流 | 通过。刷新恢复待审批、已完成和已拒绝的任务。创建流和恢复流分别截断后均可通过 GET 收敛状态。验证临时查询失败后的自动重试、手动重查和 HTTP 409 审批冲突。 |
| 新建任务与旧请求隔离 | 通过。确认旧 SSE 信号被取消，迟到的旧查询结果也未改写新任务的 ID、对话和时间线。 |
| 异常与解析 | 通过。验证任务失效 HTTP 404、输入验证 HTTP 422、后端离线、`error` 和 `run.failed`。在每个字节位置切分 SSE 样本，验证中文和 emoji、合并帧、多行数据、心跳、空闲超时和取消。 |
| 响应式布局 | 通过。Chrome 下验证 1440、900、390、320 像素视口。桌面两列、手机上下排列，手机端点击「前往确认」可聚焦审批卡并看到操作按钮。 |

- `npm run type-check` 通过。
- `npm run build` 通过。
- 后端 `pytest -q` 的 39 项测试全部通过。

剩余限制见上方「恢复边界」。移动端结果来自 Chrome 视口模拟。

## 示例图像

`src/mocks/future-city.png` 是第一阶段的静态演示资产，由内置 ImageGen 生成。生成时使用的提示词如下。

> Create a wide landscape cinematic photorealistic concept-art image for an Agent Workflow dashboard mock generated-image result. A futuristic metropolitan city at dusk, establishing view down a broad avenues from slightly elevated street level. Elegant dense glass skyscrapers with richly detailed layered architecture, subtle warm lights in windows, reflective wet pavement, a few understated aerial transit vehicles, dramatic warm peach sunset at the central vanishing point and lavender-blue atmosphere above. Tasteful violet-blue and amber contrasts with realistic global illumination, architectural visualization, editorial color grade, strong horizontal composition. Full bleed, 16:9 landscape, important details centered so it crops to 2.55:1. No text, no labels, no frames, no typography, no logos, no watermarks.

## 对话标题栏调试控件

- **断开连接**在收到当前流的事件后可用。点击后关闭前端 SSE 连接，3 秒后从最后处理的序号继续接收。
- **生图失败**会让下一次通过审批的生图返回模拟失败，开始生图时开关自动关闭。拒绝审批会保留开关。
- **取消**停止正在执行或待审批的任务，并在当前对话显示取消结果。
- **再发一次**会先取消当前的活动任务，再用输入框内容从头执行。输入框为空时重发最近的用户消息。
