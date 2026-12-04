# Agent Workflow Frontend

第一阶段提供可在浏览器独立运行的 Agent 工作流演示。打开页面时会显示已完成的样例。点击「运行示例」可以走完搜索、提示词整理、人工确认、示例图像和逐段回复。也可以点击「新建任务」，输入自定义需求或选用示例输入。

## 本地启动

建议使用 Node.js 22 LTS。本阶段也已在 Node.js 20.20.2 验证。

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

## 数据来源和环境变量

`src/mocks/` 提供本地参考数据、示例图像和流程更新。`src/api/runApi.ts` 定义界面消费的数据源契约，`src/App.vue` 装配本地实现。通过时会展示固定示例图，并保留用户实际确认的提示词。拒绝时会跳过生图和最终回复步骤。

第一阶段无需配置环境变量。`.env.example` 中的 `VITE_API_BASE_URL` 预留给后续 FastAPI 联调。SSE 解析、后端请求和任务恢复属于后续阶段，相关协议见仓库根目录的《前端设计.md》和 `backend/docs/`。

## 示例图像

`src/mocks/future-city.png` 由内置 ImageGen 生成。生成时使用的提示词如下。

> Create a wide landscape cinematic photorealistic concept-art image for an Agent Workflow dashboard mock generated-image result. A futuristic metropolitan city at dusk, establishing view down a broad avenues from slightly elevated street level. Elegant dense glass skyscrapers with richly detailed layered architecture, subtle warm lights in windows, reflective wet pavement, a few understated aerial transit vehicles, dramatic warm peach sunset at the central vanishing point and lavender-blue atmosphere above. Tasteful violet-blue and amber contrasts with realistic global illumination, architectural visualization, editorial color grade, strong horizontal composition. Full bleed, 16:9 landscape, important details centered so it crops to 2.55:1. No text, no labels, no frames, no typography, no logos, no watermarks.
