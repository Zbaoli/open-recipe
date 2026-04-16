"""ReAct Agent — tool-use 循环 + 流式输出。

Agent 循环:
    User Input → LLM → tool_call? → 执行工具 → LLM → ... → 流式回答
"""

import json
from collections.abc import AsyncGenerator
from typing import Any

from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_function
from litellm import acompletion
from loguru import logger

from open_recipe.agent.prompts import SYSTEM_PROMPT
from open_recipe.config import settings
from open_recipe.tools.get_recipe import get_recipe
from open_recipe.tools.search_recipes import search_recipes

# ── Tool 注册 ────────────────────────────────────────────────────────

TOOL_INSTANCES: list[BaseTool] = [search_recipes, get_recipe]
TOOL_MAP: dict[str, BaseTool] = {t.name: t for t in TOOL_INSTANCES}
TOOLS = [
    {"type": "function", "function": convert_to_openai_function(t)}
    for t in TOOL_INSTANCES
]

MAX_ITERATIONS = 5


# ── LLM 调用 ─────────────────────────────────────────────────────────

def _build_llm_kwargs(messages: list[dict]) -> dict:
    """构建 litellm 调用参数。"""
    kwargs: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "tools": TOOLS,
        "stream": True,
        "timeout": 30,
    }
    if settings.llm_api_key:
        kwargs["api_key"] = settings.llm_api_key
    if settings.llm_api_base:
        kwargs["api_base"] = settings.llm_api_base
    return kwargs


async def _stream_response(response) -> AsyncGenerator[str | dict, None]:
    """流式处理 LLM 响应，逐个 yield 文本 token 或最终返回 tool_calls 列表。

    yield str        → 文本 token，可直接推送给前端
    yield {"__tool_calls__": [...]} → 本轮是 tool call，需要执行工具
    """
    tool_calls: list[dict] = []
    current_tc: dict | None = None
    has_tool_calls = False

    async for chunk in response:
        delta = chunk.choices[0].delta if chunk.choices else None
        if delta is None:
            continue

        if delta.content:
            yield delta.content

        if delta.tool_calls:
            has_tool_calls = True
            for tc in delta.tool_calls:
                if tc.id:
                    if current_tc:
                        tool_calls.append(current_tc)
                    current_tc = {"id": tc.id, "name": tc.function.name or "", "arguments": tc.function.arguments or ""}
                elif current_tc:
                    if tc.function and tc.function.arguments:
                        current_tc["arguments"] += tc.function.arguments
                    if tc.function and tc.function.name:
                        current_tc["name"] += tc.function.name

    if current_tc:
        tool_calls.append(current_tc)

    if has_tool_calls:
        yield {"__tool_calls__": tool_calls}


# ── Tool 执行 ─────────────────────────────────────────────────────────

def _execute_tools(messages: list[dict], tool_calls: list[dict]) -> None:
    """执行 tool calls 并将结果追加到 messages（原地修改）。"""
    # 先追加 assistant 消息
    messages.append({
        "role": "assistant",
        "content": "".join([]),  # tool-call 轮次无文本
        "tool_calls": [
            {"id": tc["id"], "type": "function", "function": {"name": tc["name"], "arguments": tc["arguments"]}}
            for tc in tool_calls
        ],
    })

    for tc in tool_calls:
        try:
            args = json.loads(tc["arguments"])
        except json.JSONDecodeError:
            args = {}
            logger.warning(f"Tool call 参数解析失败: {tc['arguments']}")

        logger.info(f"执行工具: {tc['name']}({args})")
        try:
            tool_instance = TOOL_MAP.get(tc["name"])
            result = tool_instance.invoke(args) if tool_instance else json.dumps({"error": f"未知工具: {tc['name']}"})
        except Exception as e:
            logger.error(f"工具执行失败: {tc['name']}({args}) -> {e}")
            result = json.dumps({"error": f"工具执行失败: {type(e).__name__}: {e}"})

        messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result})


# ── 流式对话接口 ──────────────────────────────────────────────────────

async def chat_stream(
    user_message: str,
    history: list[dict[str, str]] | None = None,
) -> AsyncGenerator[str, None]:
    """处理用户消息并流式返回 Agent 回复。"""
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend({"role": m["role"], "content": m["content"]} for m in history)
    messages.append({"role": "user", "content": user_message})

    for iteration in range(MAX_ITERATIONS):
        logger.debug(f"Agent 迭代 {iteration + 1}, 消息数: {len(messages)}")

        try:
            response = await acompletion(**_build_llm_kwargs(messages))
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            yield f"抱歉，AI 服务暂时不可用，请稍后重试。(错误: {type(e).__name__})"
            return

        tool_calls: list[dict] = []
        async for item in _stream_response(response):
            if isinstance(item, dict):
                # 收到 tool_calls，本轮需要执行工具
                tool_calls = item["__tool_calls__"]
            else:
                # 文本 token，实时推送
                yield item

        if not tool_calls:
            # 没有工具调用，纯文本回复已流式输出完毕
            return

        # 通知前端工具调用开始
        for tc in tool_calls:
            try:
                args = json.loads(tc["arguments"])
            except json.JSONDecodeError:
                args = {}
            yield json.dumps({"__tool_start__": True, "name": tc["name"], "arguments": args}, ensure_ascii=False)

        _execute_tools(messages, tool_calls)

        # 通知前端工具调用结果
        for tc in tool_calls:
            tool_msg = next(
                (m for m in reversed(messages) if m.get("role") == "tool" and m.get("tool_call_id") == tc["id"]),
                None,
            )
            if tool_msg:
                yield json.dumps({"__tool_result__": True, "name": tc["name"], "content": tool_msg["content"]}, ensure_ascii=False)

    logger.warning("Agent 达到最大迭代次数")
    yield "\n(已达到最大工具调用次数)"
