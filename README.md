# TripMate · 智能旅游规划 Agent

> 基于 **LangGraph + DeepSeek** 的中文智能旅游规划助手。
> 用户用自然语言说出出发地、目的地、出行天数、偏好，Agent 会自动调用
> 天气 / 地理编码 / 景点 / 路线等工具，整合成一份可随时修改的 Markdown 行程方案。

```
┌──────────────────────────────────────────────┐
│            Streamlit Chat UI（多会话）        │
└──────────────────────────────────────────────┘
                        ↓
┌──────────────────────────────────────────────┐
│   LangGraph StateGraph（手写 ReAct + Memory）  │
│                                              │
│   ┌──────┐  tool_calls?  ┌──────┐            │
│   │agent │ ────yes──────►│tools │            │
│   └──────┘ ◄─────────────└──────┘            │
│      │                                        │
│      ▼ no                                     │
│    [END]                                      │
└──────────────────────────────────────────────┘
                        ↓ (bind_tools)
┌──────────────────────────────────────────────┐
│  5 个自定义工具（@tool 装饰，高德优先）         │
│  geocode · weather · distance · attractions · route │
└──────────────────────────────────────────────┘
```

---

## 1. 功能特性

| 类别 | 能力 |
|---|---|
| 🤖 Agent 框架 | **LangGraph StateGraph 手写 ReAct loop**（不是 prebuilt 的 create_react_agent） |
| 🛠 工具 | 5 个全部**自己实现**：geocode / weather / distance / search_attractions / plan_route |
| 🌐 数据源 | **高德地图**（地理编码 / 天气 / 景点 / 路线），免费源兜底（OSM / Open-Meteo / Wikipedia） |
| 🧠 LLM | **DeepSeek**（`deepseek-chat`，OpenAI 兼容 API） |
| 💬 对话 | Streamlit 多会话切换、重命名、删除 |
| ⌨️ 真·token 流式 | 前端打字机效果：`stream_mode=["messages", "updates"]` 双通道，首字 ~2s 抵达 |
| 💰 Token / 成本统计 | 按轮次 / 按会话累计 `input_tokens` / `output_tokens` / 人民币费用 |
| 🧠 记忆 | LangGraph **SqliteSaver checkpointer**，跨进程续聊 |
| 🔧 可观测 | 工具调用 trace 实时展开（参数 + 返回 JSON） |
| 🔁 上下文修改 | 用户随时改需求（"再加一天"、"去掉博物馆"），Agent 基于历史增量调整 |

---

## 2. 目录结构

```
travel_agent/
├── README.md                    ← 本文
├── requirements.txt
├── .env.example                 ← 环境变量模板
├── .gitignore
├── streamlit_app.py             ← Web UI 入口
│
├── src/
│   ├── config.py                ← pydantic-settings 配置中心
│   ├── llm.py                   ← LLM 工厂（DeepSeek，OpenAI 兼容 API）
│   ├── prompts.py               ← system prompt
│   ├── state.py                 ← LangGraph TravelState
│   ├── usage.py                 ← ⭐ Token 用量 + 成本估算 + 按 thread 持久化
│   ├── agent.py                 ← ⭐ StateGraph 编排 + checkpointer + 双 stream_mode
│   └── tools/                   ← 5 个自定义工具
│       ├── _http.py             统一 HTTP 封装
│       ├── geocode.py           地址 → 经纬度
│       ├── weather.py           高德天气 / Open-Meteo
│       ├── distance.py          haversine + 交通建议
│       ├── attractions.py       高德 POI / Wikipedia geosearch
│       └── route.py             高德 driving / 回退直线
│
├── docs/
│   └── DEEPSEEK_API.md          ← DeepSeek 接口规范
│
└── scripts/
    ├── diagnose.py              ⭐ 一键体检：配置 → LLM → 各工具
    └── chat_cli.py              命令行版对话
```

---

## 3. 快速开始

### 3.1 创建虚拟环境（Python 3.11 推荐）

```powershell
cd travel_agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3.2 安装依赖

```powershell
pip install -r requirements.txt
```

### 3.3 配置 API Key

```powershell
copy .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY（必填）和 AMAP_API_KEY（可选但推荐）
```

> - **DeepSeek Key**（必填）：<https://platform.deepseek.com/>
> - **高德 Key**（可选，强烈推荐）：<https://console.amap.com/dev/key/app> → 选 "Web 服务"。
>   不填也能跑，但天气 / 景点 / 路线会 fallback 到海外免费源，国内网络下容易超时。

### 3.4 自检（强烈推荐）

```powershell
python -m scripts.diagnose
```

逐项验证：配置 → DeepSeek LLM → 5 个工具是否都能拿到数据。

### 3.5 启动 Web UI

```powershell
streamlit run streamlit_app.py
```

浏览器打开 <http://localhost:8501>，左侧创建会话，右侧开聊。

### 3.6 命令行版（可选）

```powershell
python -m scripts.chat_cli
```

---

## 4. 使用示例

```
我想 5 月 1 号到 3 号从北京去西安玩，喜欢历史和小吃，预算 2000 元/人
```

Agent 会：
1. 调 `compute_distance` 算北京-西安距离 → 给出"建议高铁"
2. 调 `get_weather_forecast` 查西安 5/1~5/3 天气
3. 调 `search_attractions` 拉西安景点
4. 整合成 3 天的 Markdown 行程

然后你可以追问：

```
第二天太满了，把回民街挪到第一天晚上吧
```

Agent 会基于上下文**修改**之前的行程，而不是重新规划。

---

## 5. 工具一览

| 工具名 | 作用 | 参数 | 主要数据源 |
|---|---|---|---|
| `geocode_address` | 地名 → 经纬度 | `address`, `city?` | 高德优先 → Open-Meteo → OSM |
| `get_weather_forecast` | 未来 1~4 天天气 | `location`, `days` | 高德天气 → Open-Meteo |
| `compute_distance` | 直线距离 + 交通方式建议 | `origin`, `destination` | 纯计算（haversine） |
| `search_attractions` | 城市景点 / POI 搜索 | `city`, `keyword?`, `max_results?` | 高德优先 → Wikipedia |
| `plan_route` | 真实道路路线规划 | `origin`, `destination`, `mode`, `city?` | 高德 driving/walking/transit → 回退 haversine |

每个工具内部都做了 **失败兜底**：永不把异常抛给 Agent，而是返回 `{"error": "..."}`，
让 LLM 自己看到错误后选择换路或如实告诉用户。

---

## 6. 技术栈

| 类别 | 选型 |
|---|---|
| 语言 | Python 3.11 |
| Agent 框架 | LangChain 0.3+ + **LangGraph 0.2+** |
| LLM | DeepSeek（`deepseek-chat`，OpenAI 兼容 API） |
| 工具数据源 | 高德（地理编码/天气/景点/路线）+ Open-Meteo / OSM / Wikipedia |
| 状态 / 记忆 | LangGraph SqliteSaver checkpointer |
| Web UI | Streamlit |
| 配置管理 | pydantic-settings |
| HTTP | requests |

---

## 7. 常见问题

**Q: 没有高德 Key 能用吗？**
A: 能。地理编码、景点、路线都有免费数据源 fallback，但在国内网络下可能超时，
强烈建议申请高德 Key。

**Q: 为什么用 DeepSeek？**
A: DeepSeek 国内可直连、中文效果好、API 与 OpenAI 兼容（可直接用 LangChain 的
`ChatOpenAI` 包装）。想换 OpenAI / Claude，只改 `src/llm.py` 的工厂函数即可。

**Q: 多个会话的数据存在哪？**
A: `data/checkpoints.sqlite`（LangGraph checkpoint）+ `data/sessions.json`（会话元信息）。
删除会话会同时清掉这两边数据。

**Q: Agent 死循环怎么办？**
A: `recursion_limit = MAX_TOOL_ITERATIONS * 2 + 4`，达到上限抛 `GraphRecursionError`。
默认 10 步通常足够，可在 `.env` 调大。

**Q: 想加新工具？**
A:
1. 在 `src/tools/` 新建文件，写一个 `@tool` 装饰的函数；
2. 在 `src/tools/__init__.py` 的 `ALL_TOOLS` 里加上；
3. 重启即可，无需改 Agent 代码。

---

## 8. 许可

本项目采用 [MIT License](./LICENSE)。

> 本项目基于一个开源学习项目二次开发（原项目未附明确许可证，声明"仅作学习用途，欢迎 fork/改造"），
> 特此致谢原作者。第三方库（LangChain / LangGraph / DeepSeek / 高德 等）请遵循它们各自的许可协议。
