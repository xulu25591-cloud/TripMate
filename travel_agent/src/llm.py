"""LLM 工厂：创建 Chat 模型。

本项目默认使用 **DeepSeek 的 OpenAI 兼容 API**：
- 端点：``https://api.deepseek.com``
- 模型：``deepseek-chat``（通用对话 + 工具调用 + 流式）
- 通过 LangChain 的 ``ChatOpenAI`` 包装（DeepSeek 协议与 OpenAI 兼容），
  因此能稳定地同时拿到：真 token 流式 + tool_calls + usage_metadata。

后续想换 OpenAI / Claude / 本地 vLLM 只要在此文件加一个分支即可。
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from .config import assert_llm_ready, settings


def _build_deepseek(streaming: bool, temperature: float) -> Any:
    """走 DeepSeek OpenAI 兼容端点，复用 ChatOpenAI 成熟的 stream+tools 实现。"""
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=settings.LLM_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.LLM_BASE_URL,
        temperature=temperature,
        streaming=streaming,
        # 让流式模式最后一个 chunk 带 usage_metadata，用于 token 统计 / 计费
        stream_usage=True,
    )


@lru_cache(maxsize=4)
def get_llm(streaming: bool = True, temperature: float | None = None):
    """返回一个 Chat 模型实例，跨调用缓存。

    默认 ``streaming=True``：这样 LangGraph 以 ``stream_mode="messages"`` 迭代时，
    会把 LLM token 分片（AIMessageChunk）一边到达一边吐给前端，实现"打字机"效果。
    """
    assert_llm_ready()
    temp = settings.LLM_TEMPERATURE if temperature is None else temperature

    provider = (settings.LLM_PROVIDER or "deepseek").lower()
    if provider in ("deepseek", "openai_compat", "openai", "compat"):
        return _build_deepseek(streaming, temp)
    raise ValueError(
        f"未知 LLM_PROVIDER={settings.LLM_PROVIDER!r}；可选：deepseek"
    )


__all__ = ["get_llm"]
