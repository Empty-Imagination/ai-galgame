<div align="center">

# 🌌 星海恋曲 · Stellar Romance

**AI 驱动的微信小程序恋爱模拟游戏（Galgame）**

4 个世界观 · 3 位女主 · 好感度分支 · DeepSeek 实时生成剧情

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![WeChat MiniProgram](https://img.shields.io/badge/WeChat-MiniProgram-07C160?style=flat-square&logo=wechat&logoColor=white)](https://developers.weixin.qq.com/miniprogram/dev/framework/)
[![DeepSeek](https://img.shields.io/badge/LLM-DeepSeek-4D6BFE?style=flat-square)](https://api-docs.deepseek.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](LICENSE)

[效果预览](#效果预览) · [快速开始](#快速开始) · [架构设计](#架构设计) · [部署指南](docs/部署指南.md)

</div>

---

## 项目简介

**星海恋曲**是一个完整的 AI 视觉小说游戏：微信小程序负责前端演出，FastAPI 后端编排剧情与好感度，DeepSeek 大模型负责生成故事骨架、章节、对白和选项。

和常见的"一次生成一大段文本"的 Demo 不同，这个项目把 LLM 输出约束成**结构化 JSON**（故事框架 → 章节 → 场景 → 选项），再由本地状态机驱动逐句播放、立绘切换、好感度结算和结局判定。即使断网或没有 API Key，`DEBUG=true` 下也能用内置剧本完整跑通流程。

> 课程/个人项目，非商业发行。角色立绘与背景图为项目内素材，未使用任何商业作品资源。

## 效果预览

<div align="center">

| 主菜单 | 剧情演出 | 好感度面板 |
| :---: | :---: | :---: |
| ![menu](docs/images/preview-menu.png) | ![game](docs/images/preview-game.png) | ![status](docs/images/preview-status.png) |

</div>

> 截图来自仓库内的 `preview.html`（浏览器预览版），小程序端布局一致。也可以直接打开本地文件体验：`preview.html`。

## 核心特性

- **4 套完整世界观** —— 校园青春 / 古风仙侠 / 科幻未来 / 都市悬疑，每套 3 位女主、6 个章节
- **预生成 + 实时生成双模式** —— 预生成故事秒开，`/api/game/new` 可让 LLM 现场生成新故事
- **结构化剧情引擎** —— 强制模型返回合法 JSON，解析失败自动重试，避免"一句话崩掉整个游戏"
- **好感度系统** —— 8 级关系里程碑（陌路 → 羁绊）、吃醋扣分、好感度 ≥ 70 触发角色隐藏设定
- **逐句对话演出** —— 打字机效果、说话人立绘切换、场景过渡动画、对话日志
- **存档 / 读档 / 断线重连** —— 会话以 JSON 落盘，`GET /api/game/state/{id}` 恢复进度
- **三种结局** —— 根据最终好感度与选择路径判定结局类型
- **零配置可跑** —— `DEBUG=true` 时使用内置 mock 剧本，不需要 API Key

## 架构设计

```mermaid
flowchart LR
    subgraph MP["微信小程序"]
        A[首页 / 选故事] --> B[游戏页]
        B --> C[好感度面板]
        B --> D[存档 / 日志]
    end

    subgraph API["FastAPI 后端"]
        E[/api/game/stories/]
        F[/api/game/new-from-story/]
        G[/api/game/choose/]
        H[/api/game/state/:id/]
    end

    subgraph CORE["游戏核心"]
        I[GameManager<br/>会话编排]
        J[StoryEngine<br/>LLM 交互]
        K[AffectionSystem<br/>好感度 / 里程碑]
    end

    L[(stories/*.json<br/>预生成剧本)]
    M[(saved_sessions/*.json<br/>存档)]
    N[DeepSeek API]

    MP --> API
    API --> I
    I --> J
    I --> K
    I --> L
    I --> M
    J --> N
```

**请求流程**：玩家选择 → `POST /api/game/choose` → `AffectionSystem` 结算好感度与事件 → `GameManager` 推进章节 → 返回下一场景、立绘、选项和状态快照。

## 目录结构

```text
ai-galgame/
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── api/game.py       # 游戏路由
│   │   ├── models/game.py    # Pydantic 数据模型
│   │   ├── services/
│   │   │   ├── story_engine.py      # LLM 调用与 JSON 解析
│   │   │   ├── game_manager.py      # 会话、存档、章节推进
│   │   │   └── affection_system.py  # 好感度 / 吃醋 / 秘密揭示
│   │   ├── config.py
│   │   └── main.py
│   ├── stories/              # 4 套预生成剧本
│   ├── requirements.txt
│   ├── Dockerfile
│   └── start.sh
├── miniprogram/              # 微信小程序前端
│   ├── pages/
│   │   ├── index/            # 主菜单、故事选择、名字输入
│   │   ├── game/             # 对话演出、选项、存档
│   │   └── status/           # 好感度与角色情报
│   ├── utils/api.js
│   └── images/               # 背景与立绘
├── preview.html              # 浏览器预览版（无需小程序环境）
├── convert_stories.py        # 剧本格式转换工具
└── docs/部署指南.md
```

## 快速开始

### 1. 启动后端

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # 填入 DEEPSEEK_API_KEY（不填则走 DEBUG mock）
uvicorn app.main:app --reload --port 8000
```

打开 <http://localhost:8000/docs> 可以看到自动生成的 Swagger 文档。

### 2. 运行小程序

1. 用**微信开发者工具**导入仓库根目录（`project.config.json` 已配置）
2. 在 `miniprogram/app.js` 中确认 `apiBase` 指向后端：

```js
apiBase: 'http://localhost:8000'
```

3. 编译运行。真机调试需要 HTTPS，部署方式见 [docs/部署指南.md](docs/部署指南.md)

### 3. 不装环境，直接看效果

双击打开 `preview.html`，这是纯前端的浏览器预览版，包含完整的菜单、对话和好感度界面。

### Docker

```bash
cd backend
docker build -t ai-galgame .
docker run -p 8000:8000 -e DEEPSEEK_API_KEY=sk-xxx ai-galgame
```

## 配置

所有配置通过环境变量注入（见 `backend/.env.example`）：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | 空 | DeepSeek API Key；为空时自动使用 mock 剧本 |
| `PORT` | `8000` | 服务端口 |
| `DEBUG` | `true` | `true` 时使用内置剧本，不调用 LLM |

模型参数在 `backend/app/config.py` 中集中管理：`MODEL`、`MAX_TOKENS`、`TEMPERATURE`、`MAX_CHAPTERS`、`HEROINE_COUNT`、`CHOICES_PER_SCENE`。

## API 一览

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/api/game/stories` | 预生成故事列表 |
| `POST` | `/api/game/new-from-story` | 按 `story_id` 秒开一局 |
| `POST` | `/api/game/new` | 让 LLM 现场生成新故事 |
| `POST` | `/api/game/choose` | 提交选项，推进剧情 |
| `GET` | `/api/game/state/{session_id}` | 断线重连 / 读取状态 |
| `GET` | `/api/game/sessions` | 列出活跃会话 |

## 设计取舍

- **为什么预生成剧本？** LLM 现场生成一整套故事需要 20–60 秒，玩家等不起。预生成把"开局面"压到毫秒级，实时生成作为"无限模式"的扩展。
- **为什么强制 JSON？** 自由文本无法驱动状态机。`StoryEngine` 用固定 system prompt + 解析失败重试，换取前端可预测的数据结构。
- **为什么把好感度放在后端？** 前端只做演出，改包/改本地存储都刷不出好感度，结局判定也更可信。
- **为什么用 JSON 文件存会话？** 个人项目规模下，SQLite/文件比引入数据库更轻；接口层已经抽象好，要换存储只改 `game_manager.py`。

## Roadmap

- [ ] 微信小程序正式版发布（需备案域名 + HTTPS）
- [ ] 剧情流式输出（SSE），进一步降低首字延迟
- [ ] 多结局 CG 与成就系统
- [ ] 把会话存储换成 SQLite / Redis
- [ ] 支持用户自定义世界观

## License

[MIT](LICENSE) © 2026 Justin Wen
