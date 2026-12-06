# DeepSeek 接口规范（本项目接入说明）

本项目 LLM 通过 DeepSeek 的 **OpenAI 兼容 API** 接入，底层用 LangChain 的
`ChatOpenAI` 包装（见 `src/llm.py`）。下面是与本项目相关的接口要点。

---

## 1. 基本信息

| 项 | 值 |
|---|---|
| Base URL | `https://api.deepseek.com`（也接受 `https://api.deepseek.com/v1`，SDK 兼容用） |
| 认证方式 | HTTP Header：`Authorization: Bearer <DEEPSEEK_API_KEY>` |
| 协议 | OpenAI Chat Completions 兼容 |
| API Key 申请 | <https://platform.deepseek.com/> |
| 官方文档 | <https://api-docs.deepseek.com/> |

## 2. 模型

| 模型 ID | 说明 | 工具调用 | 流式 |
|---|---|---|---|
| `deepseek-chat` | 通用对话（DeepSeek-V3） | ✅ | ✅ |
| `deepseek-reasoner` | 推理模型（DeepSeek-R1），额外返回 `reasoning_content` | ⚠️ 受限 | ✅ |

> 本项目（旅游规划 Agent）需要 **工具调用 + 流式**，因此默认使用 `deepseek-chat`。

## 3. 请求 / 响应

端点：`POST {base_url}/chat/completions`

请求体（OpenAI 格式）：

```json
{
  "model": "deepseek-chat",
  "messages": [
    {"role": "system", "content": "你是一名旅游规划师..."},
    {"role": "user", "content": "帮我规划从北京去西安的行程"}
  ],
  "temperature": 0.7,
  "stream": true,
  "tools": [
    {"type": "function", "function": {"name": "get_weather_forecast", "parameters": {}}}
  ],
  "stream_options": {"include_usage": true}
}
```

非流式响应：

```json
{
  "id": "chatcmpl-...",
  "object": "chat.completion",
  "model": "deepseek-chat",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "...",
        "tool_calls": [{"id": "call_...", "type": "function", "function": {"name": "...", "arguments": "{}"}}]
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {"prompt_tokens": 120, "completion_tokens": 340, "total_tokens": 460}
}
```

## 4. 流式（SSE）

`stream=true` 时服务端返回 SSE，每行 `data: {...}`，结束发送 `data: [DONE]`。
开启 `stream_options.include_usage` 后，最后一个 chunk 会带上 `usage` 字段。

## 5. 工具调用（Function Calling）

`deepseek-chat` 支持 OpenAI 的 `tools` / `tool_choice` / `tool_calls` 协议。
Agent 里的 6 个工具通过 `ChatOpenAI.bind_tools(...)` 自动序列化成 `tools` 字段，
LLM 返回的 `tool_calls` 会被 LangGraph 的 `ToolNode` 执行。

## 6. 定价（示例，以官方为准）

DeepSeek 价格会调整，接入前请以官方为准：
<https://api-docs.deepseek.com/zh-cn/quick_start/pricing>

本项目成本估算在 `src/usage.py` 的 `PRICING` 字典，单位：**元 / 1K tokens**。
当前为示例值，正式使用前请核对官方定价并更新该表。

## 7. 代码 ↔ 环境变量映射

| `src/config.py` 字段 | `.env` 变量 | 默认值 |
|---|---|---|
| `DEEPSEEK_API_KEY` | `DEEPSEEK_API_KEY` | （必填） |
| `LLM_MODEL` | `LLM_MODEL` | `deepseek-chat` |
| `LLM_BASE_URL` | `LLM_BASE_URL` | `https://api.deepseek.com` |
| `LLM_PROVIDER` | `LLM_PROVIDER` | `deepseek` |
| `LLM_TEMPERATURE` | `LLM_TEMPERATURE` | `0.7` |
