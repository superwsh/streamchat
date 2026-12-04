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
- 收到任务 ID 后，页面刷新或流意外断开时可通过 `GET /api/runs/{run_id}` 恢复任务快照。只有任务 ID 保存在本地。查询到任务仍在执行时会继续查询，直到待确认或终态。任务和审批检查点随当前后端进程结束而失效。

参见 [HTTP API](../backend/docs/api.md) 和 [SSE 协议](../backend/docs/sse.md)。

## 示例图像

`src/mocks/future-city.png` 是第一阶段的静态演示资产，由内置 ImageGen 生成。生成时使用的提示词如下。

> Create a wide landscape cinematic photorealistic concept-art image for an Agent Workflow dashboard mock generated-image result. A futuristic metropolitan city at dusk, establishing view down a broad avenues from slightly elevated street level. Elegant dense glass skyscrapers with richly detailed layered architecture, subtle warm lights in windows, reflective wet pavement, a few understated aerial transit vehicles, dramatic warm peach sunset at the central vanishing point and lavender-blue atmosphere above. Tasteful violet-blue and amber contrasts with realistic global illumination, architectural visualization, editorial color grade, strong horizontal composition. Full bleed, 16:9 landscape, important details centered so it crops to 2.55:1. No text, no labels, no frames, no typography, no logos, no watermarks.
