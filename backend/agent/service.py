from __future__ import annotations

from typing import Any, Sequence, cast

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver

from backend.agent.client import get_llm
from backend.agent.context import UserContext
from backend.agent.prompts import build_system_prompt
from backend.agent.tools import get_tools_for_role
from backend.agent.tools.rag_tool import init_rag_embedding
from backend.core.logger import log_step

_checkpointer = InMemorySaver()
_cached_agents = {}

MiddlewareType = AgentMiddleware[Any, UserContext | None, Any]

_HITL_TOOLS: dict[str, Any] = {
    "buat_pengumuman": {
        "allowed_decisions": ["approve", "reject"],
        "description": "Tinjau pengumuman sebelum dikirim ke mahasiswa bimbingan.",
    },
    "buat_jadwal_perwalian": {
        "allowed_decisions": ["approve", "reject"],
        "description": "Tinjau jadwal perwalian sebelum slot dibuat.",
    },
    "booking_perwalian": {
        "allowed_decisions": ["approve", "reject"],
        "description": "Tinjau pengajuan booking perwalian sebelum disimpan.",
    },
    "kelola_booking_mahasiswa": {
        "allowed_decisions": ["approve", "reject"],
        "description": "Tinjau perubahan status booking mahasiswa sebelum disimpan.",
        "when": lambda req: req.tool_call["args"].get("aksi") != "lihat",
    },
}


class DynamicSystemPromptMiddleware(AgentMiddleware):
    def wrap_model_call(self, request, handler):
        user_context = request.runtime.context if request.runtime else None
        if user_context:
            system_prompt_str = build_system_prompt(user_context)
            new_system_message = SystemMessage(content=system_prompt_str)
            request = request.override(system_message=new_system_message)
        return handler(request)

    async def awrap_model_call(self, request, handler):
        user_context = request.runtime.context if request.runtime else None
        if user_context:
            system_prompt_str = build_system_prompt(user_context)
            new_system_message = SystemMessage(content=system_prompt_str)
            request = request.override(system_message=new_system_message)
        return await handler(request)


class ToolCallingDebugMiddleware(AgentMiddleware):

    def wrap_model_call(self, request, handler):
        if request.tools and request.tool_choice is None:
            request = request.override(tool_choice="auto")

        response = handler(request)
        self._log_tool_calls(response)
        return response

    async def awrap_model_call(self, request, handler):
        if request.tools and request.tool_choice is None:
            request = request.override(tool_choice="auto")

        response = await handler(request)
        self._log_tool_calls(response)
        return response

    def _log_tool_calls(self, response) -> None:
        for message in getattr(response, "result", []) or []:
            tool_calls = getattr(message, "tool_calls", []) or []
            for tool_call in tool_calls:
                log_step(
                    "AgentService: model meminta tool "
                    f"{tool_call.get('name')} dengan args={tool_call.get('args')}"
                )


def initialize_agent_service():
    global _cached_agents

    log_step("AgentService: Memulai inisialisasi Agent Service...")

    log_step("AgentService: Memuat LLM wrapper...")
    llm = get_llm()
    log_step("AgentService: LLM wrapper siap.")

    log_step("AgentService: Memuat embedding model...")
    init_rag_embedding()
    log_step("AgentService: Embedding model siap.")

    for role in ["mahasiswa", "dosen_wali"]:
        log_step(f"AgentService: Inisialisasi agent untuk role '{role}'...")
        tools = get_tools_for_role(role)
        tool_names = [t.name for t in tools]
        log_step(f"AgentService: tools untuk '{role}' = {tool_names}")

        middleware: Sequence[MiddlewareType] = [
            cast(MiddlewareType, DynamicSystemPromptMiddleware()),
            cast(MiddlewareType, ToolCallingDebugMiddleware()),
            cast(
                MiddlewareType,
                HumanInTheLoopMiddleware(
                    interrupt_on=_HITL_TOOLS,
                    description_prefix="Aksi ini membutuhkan persetujuan pengguna",
                ),
            ),
        ]

        agent = create_agent(
            model=llm,
            tools=tools,
            middleware=middleware,
            context_schema=UserContext,
            checkpointer=_checkpointer,
        )
        _cached_agents[role] = agent
        log_step(f"AgentService: Agent untuk role '{role}' berhasil dibuat.")

    log_step("AgentService: Seluruh Agent Service berhasil diinisialisasi.")


def create_awali_agent(user_context: UserContext):
    """Mengambil agent yang sudah dicache berdasarkan role pengguna."""
    role = user_context.role
    agent = _cached_agents.get(role)
    if not agent:
        log_step(
            f"AgentService WARNING: Agent untuk role '{role}' belum diinisialisasi di cache. Melakukan inisialisasi on-demand..."
        )
        initialize_agent_service()
        agent = _cached_agents.get(role)
        if not agent:
            raise ValueError(f"Agent untuk role '{role}' tidak ditemukan.")

    log_step(f"AgentService: Mengambil cached agent untuk {role} '{user_context.nama}'")
    return agent