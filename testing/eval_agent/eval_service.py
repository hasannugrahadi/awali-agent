from __future__ import annotations

from typing import Any, Sequence, cast

from langchain.agents import create_agent
from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.messages import SystemMessage

from backend.agent.prompts import build_system_prompt
from backend.agent.client import get_llm
from testing.eval_agent.eval_context import EvalUserContext
from testing.eval_agent.eval_tools import get_tools_for_role


class DynamicSystemPromptMiddleware(AgentMiddleware):

    def wrap_model_call(self, request, handler):
        user_context = request.runtime.context if request.runtime else None
        if user_context:
            request = request.override(
                system_message=SystemMessage(content=build_system_prompt(user_context))
            )
        return handler(request)

    async def awrap_model_call(self, request, handler):
        user_context = request.runtime.context if request.runtime else None
        if user_context:
            request = request.override(
                system_message=SystemMessage(content=build_system_prompt(user_context))
            )
        return await handler(request)


class ToolCallingDebugMiddleware(AgentMiddleware):

    def wrap_model_call(self, request, handler):
        if request.tools and request.tool_choice is None:
            request = request.override(tool_choice="auto")
        return handler(request)

    async def awrap_model_call(self, request, handler):
        if request.tools and request.tool_choice is None:
            request = request.override(tool_choice="auto")
        return await handler(request)

MiddlewareType = AgentMiddleware[Any, EvalUserContext | None, Any]

def create_eval_agent(role: str, custom_tools: list | None = None):
    llm = get_llm()
    
    tools = custom_tools if custom_tools else get_tools_for_role(role)

    middleware: Sequence[MiddlewareType] = [
        cast(MiddlewareType, DynamicSystemPromptMiddleware()),
        cast(MiddlewareType, ToolCallingDebugMiddleware()),
    ]

    return create_agent(
        model=llm,
        tools=tools,
        middleware=middleware,
        context_schema=EvalUserContext,
    )


def pick_first_tool_name(agent, query: str, user_context: EvalUserContext) -> str:
    """Ambil tool pertama yang dipilih model dari stream updates.
    Return 'no_tools' jika model tidak memanggil tool.
    """
    for chunk in agent.stream(
        {"messages": [{"role": "user", "content": query}]},
        context=user_context,
        stream_mode=["updates", "messages"],
        version="v2",
    ):
        if not isinstance(chunk, dict):
            continue

        chunk_type = chunk.get("type")
        chunk_data = chunk.get("data")

        if (
            chunk_type == "messages"
            and isinstance(chunk_data, tuple)
            and len(chunk_data) == 2
        ):
            msg, _meta = chunk_data
            for tool_call in getattr(msg, "tool_calls", []) or []:
                name = tool_call.get("name") if isinstance(tool_call, dict) else None
                if isinstance(name, str) and name:
                    return name

        if chunk_type == "updates" and isinstance(chunk_data, dict):
            model_update = chunk_data.get("model")
            if isinstance(model_update, dict):
                for msg in model_update.get("messages", []) or []:
                    for tool_call in getattr(msg, "tool_calls", []) or []:
                        name = (
                            tool_call.get("name")
                            if isinstance(tool_call, dict)
                            else None
                        )
                        if isinstance(name, str) and name:
                            return name

    return "no_tools"