import json
import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, AIMessageChunk
from langgraph.types import Command
from pydantic import BaseModel

from backend.agent.service import create_awali_agent
from backend.api.auth import get_user_context_by_id
from backend.core.database import get_connection
from backend.models.schemas import ChatRequest

router = APIRouter(prefix="/chat", tags=["Chat"])
logger = logging.getLogger(__name__)

class ResumeRequest(BaseModel):
    session_id: int
    user_id: int
    tool_call_id: str | None = None
    action: str


class RenameSessionRequest(BaseModel):
    user_id: int
    title: str


def _build_session_title(initial_message: str) -> str:
    return initial_message[:50] + ("..." if len(initial_message) > 50 else "")


def _ensure_chat_session(
    session_id: int | None, user_id: int, initial_message: str
) -> tuple[int, str]:

    now = datetime.now()
    with get_connection() as conn:
        with conn.cursor() as cur:
            if session_id:
                cur.execute(
                    "SELECT id_session, judul_session FROM chat_session WHERE id_session = %s AND id_user = %s",
                    (session_id, user_id),
                )
                row = cur.fetchone()
                if row:
                    return row[0], row[1]
                raise HTTPException(
                    status_code=403, detail="Sesi tidak ditemukan atau akses ditolak."
                )

            # Buat sesi baru
            judul = _build_session_title(initial_message)
            cur.execute(
                """
                INSERT INTO chat_session (judul_session, created_at, updated_at, id_user, last_message_at)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id_session
                """,
                (judul, now, now, user_id, now),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(
                    status_code=500, detail="Gagal membuat sesi chat baru."
                )
            return row[0], judul


def _verify_chat_session_owner(session_id: int, user_id: int) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id_session FROM chat_session WHERE id_session = %s AND id_user = %s",
                (session_id, user_id),
            )
            if not cur.fetchone():
                raise HTTPException(
                    status_code=403, detail="Sesi tidak ditemukan atau akses ditolak."
                )


def _log_chat_message(session_id: int, role: str, message: str):

    now = datetime.now()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO chat_message (role, isi_chat, created_at, id_session)
                VALUES (%s, %s, %s, %s)
                """,
                (role, message, now, session_id),
            )
            cur.execute(
                "UPDATE chat_session SET last_message_at = %s, updated_at = %s WHERE id_session = %s",
                (now, now, session_id),
            )


def _extract_text_content(msg) -> str:
    text = getattr(msg, "text", None)
    if isinstance(text, str):
        return text
    if callable(text):
        value = text()
        if isinstance(value, str):
            return value

    content_blocks = getattr(msg, "content_blocks", None)
    if isinstance(content_blocks, list):
        parts = []
        for block in content_blocks:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block.get("text", ""))
        if parts:
            return "".join(parts)

    content = getattr(msg, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def _iter_tool_calls_from_message(msg):
    for tool_call in getattr(msg, "tool_calls", []) or []:
        yield tool_call

    for tool_call_chunk in getattr(msg, "tool_call_chunks", []) or []:
        if tool_call_chunk.get("name"):
            yield tool_call_chunk

    content_blocks = getattr(msg, "content_blocks", None)
    if isinstance(content_blocks, list):
        for block in content_blocks:
            if isinstance(block, dict) and block.get("type") in {
                "tool_call",
                "tool_call_chunk",
            }:
                if block.get("name"):
                    yield block


def _serialize_interrupt(interrupt_obj) -> dict:
    value = getattr(interrupt_obj, "value", interrupt_obj)
    action_requests = (
        value.get("action_requests", []) if isinstance(value, dict) else []
    )
    review_configs = value.get("review_configs", []) if isinstance(value, dict) else []
    first_action = action_requests[0] if action_requests else {}
    return {
        "type": "hitl",
        "action_requests": action_requests,
        "review_configs": review_configs,
        "tool_name": first_action.get("name"),
        "args": first_action.get("args", {}),
    }


def _empty_response_fallback() -> str:
    return (
        "Maaf, aku belum berhasil menyusun jawaban dari proses tadi. "
        "Coba ulangi pertanyaan dengan menyebut minat dan semester yang dimaksud secara spesifik."
    )


def _iter_tool_calls_from_update(update_data: dict):
    for node_name, node_update in update_data.items():
        if node_name != "model":
            continue
        if not isinstance(node_update, dict):
            continue
        for msg in node_update.get("messages", []):
            for tool_call in getattr(msg, "tool_calls", []) or []:
                yield tool_call


async def _stream_agent_events(agent, input_data, config, user_context):
    for chunk in agent.stream(
        input_data,
        config=config,
        context=user_context,
        stream_mode=["updates", "messages"],
        version="v2",
    ):
        yield chunk


async def _yield_sse_from_agent(
    agent, input_data, config, user_context, full_ai_response, status_flags
):
    announced_tool_calls = set()
    async for chunk in _stream_agent_events(agent, input_data, config, user_context):
        chunk_type = chunk.get("type") if isinstance(chunk, dict) else None
        chunk_data = chunk.get("data") if isinstance(chunk, dict) else None

        if chunk_type == "messages":
            if not isinstance(chunk_data, tuple) or len(chunk_data) != 2:
                continue
            msg, _metadata = chunk_data
            if isinstance(msg, (AIMessage, AIMessageChunk)):
                for tool_call in _iter_tool_calls_from_message(msg):
                    tool_name = tool_call.get("name")
                    tool_call_id = tool_call.get("id")
                    if (
                        tool_name
                        and tool_call_id
                        and tool_call_id not in announced_tool_calls
                    ):
                        announced_tool_calls.add(tool_call_id)
                content = _extract_text_content(msg)
                if content:
                    full_ai_response.append(content)
                    yield f"data: {json.dumps({'content': content})}\n\n"
        elif chunk_type == "updates" and isinstance(chunk_data, dict):
            interrupts = chunk_data.get("__interrupt__")
            if interrupts:
                interrupt_payload = _serialize_interrupt(interrupts[0])
                yield f"data: {json.dumps(interrupt_payload)}\n\n"
                status_flags["interrupted"] = True
                continue
            for tool_call in _iter_tool_calls_from_update(chunk_data):
                tool_name = tool_call.get("name")
                tool_call_id = tool_call.get("id")
                if (
                    tool_call_id
                    and tool_call_id not in announced_tool_calls
                    and tool_name
                ):
                    announced_tool_calls.add(tool_call_id)


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """Endpoint untuk chat dengan agent menggunakan Server-Sent Events (SSE)."""
    try:
        # 1. Ambil konteks asli dari DB
        try:
            user_context = get_user_context_by_id(request.user_id)
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))

        session_id, session_title = _ensure_chat_session(
            request.session_id, request.user_id, request.message
        )

        _log_chat_message(session_id, "user", request.message)

        agent = create_awali_agent(user_context)
        config = {"configurable": {"thread_id": str(session_id)}}

        async def event_generator():
            try:
                yield f"data: {json.dumps({'session_id': session_id, 'session_title': session_title})}\n\n"

                full_ai_response = []
                status_flags = {"interrupted": False}

                async for chunk in _yield_sse_from_agent(
                    agent,
                    {"messages": [{"role": "user", "content": request.message}]},
                    config,
                    user_context,
                    full_ai_response,
                    status_flags
                ):
                    yield chunk

                if full_ai_response:
                    _log_chat_message(
                        session_id, "assistant", "".join(full_ai_response)
                    )
                elif not status_flags.get("interrupted"): 
                    fallback = _empty_response_fallback()
                    full_ai_response.append(fallback)
                    yield f"data: {json.dumps({'content': fallback})}\n\n"
                    _log_chat_message(session_id, "assistant", fallback)

            except Exception as e:
                logger.error(f"Error during streaming: {e}")
                error_payload = json.dumps({"error": str(e)})
                yield f"data: {error_payload}\n\n"
            finally:
                yield "data: [DONE]\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/resume")
async def chat_resume(request: ResumeRequest):
    try:
        if request.action not in {"approve", "reject"}:
            raise HTTPException(status_code=400, detail="Action harus 'approve' atau 'reject'.")
        
        _verify_chat_session_owner(request.session_id, request.user_id)
        user_context = get_user_context_by_id(request.user_id)
        agent = create_awali_agent(user_context)
        config = {"configurable": {"thread_id": str(request.session_id)}}

        state = agent.get_state(config)
        interrupts = getattr(state, "interrupts", None)
        if not interrupts:
            raise HTTPException(status_code=400, detail="Agen tidak sedang menunggu konfirmasi.")
        
        interrupt_value = getattr(interrupts[0], "value", {})
        action_requests = interrupt_value.get("action_requests", []) if isinstance(interrupt_value, dict) else []
        
        if not action_requests:
            raise HTTPException(status_code=400, detail="Data konfirmasi HITL tidak valid.")

        async def event_generator():
            try:
                full_ai_response = []
                status_flags = {"interrupted": False}

                if request.action == "approve":
                    decisions = [{"type": "approve"} for _ in action_requests]
                    async for chunk in _yield_sse_from_agent(
                        agent,
                        Command(resume={"decisions": decisions}),
                        config,
                        user_context,
                        full_ai_response,
                        status_flags,
                    ):
                        yield chunk
                else:
                    decisions = [
                        {
                            "type": "reject",
                            "message": "User menolak aksi ini. Tool tidak dijalankan."
                        }
                        for _ in action_requests
                    ]
                    # Jalankan agen secara silent
                    async for _ in _stream_agent_events(
                        agent,
                        Command(resume={"decisions": decisions}),
                        config,
                        user_context,
                    ):
                        pass
                        
                    text_batal = "Dibatalkan"
                    full_ai_response.append(text_batal)
                    yield f"data: {json.dumps({'content': text_batal})}\n\n"

                # DI SINI AMAN MENGGUNAKAN `request.session_id`
                if full_ai_response:
                    _log_chat_message(request.session_id, "assistant", "".join(full_ai_response))
                elif not status_flags.get("interrupted"):
                    fallback = _empty_response_fallback()
                    full_ai_response.append(fallback)
                    yield f"data: {json.dumps({'content': fallback})}\n\n"
                    _log_chat_message(request.session_id, "assistant", fallback)

            except Exception as e:
                logger.error(f"Error during resume: {e}")
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            finally:
                yield "data: [DONE]\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resume agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions")
def get_chat_sessions(user_id: int):
    """Ambil daftar sesi chat untuk pengguna tertentu."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_session, judul_session, updated_at
                FROM chat_session
                WHERE id_user = %s
                ORDER BY updated_at DESC
                """,
                (user_id,),
            )
            rows = cur.fetchall()
            return [{"id": r[0], "title": r[1], "updated_at": r[2]} for r in rows]


@router.get("/sessions/{session_id}/messages")
def get_chat_messages(session_id: int, user_id: int):
    """Ambil histori pesan dari sesi tertentu. Pastikan sesi milik user tersebut."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Verifikasi kepemilikan sesi
            cur.execute(
                "SELECT id_session FROM chat_session WHERE id_session = %s AND id_user = %s",
                (session_id, user_id),
            )
            if not cur.fetchone():
                raise HTTPException(
                    status_code=403, detail="Sesi tidak ditemukan atau akses ditolak."
                )

            cur.execute(
                """
                SELECT id_message, role, isi_chat, created_at
                FROM chat_message
                WHERE id_session = %s
                ORDER BY created_at ASC
                """,
                (session_id,),
            )
            rows = cur.fetchall()
            return [
                {"id": r[0], "role": r[1], "content": r[2], "created_at": r[3]}
                for r in rows
            ]


@router.patch("/sessions/{session_id}")
def rename_chat_session(session_id: int, request: RenameSessionRequest):
    title = request.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="Judul chat tidak boleh kosong.")
    if len(title) > 150:
        title = title[:150]

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE chat_session
                SET judul_session = %s, updated_at = %s
                WHERE id_session = %s AND id_user = %s
                RETURNING id_session, judul_session, updated_at
                """,
                (title, datetime.now(), session_id, request.user_id),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(
                    status_code=403, detail="Sesi tidak ditemukan atau akses ditolak."
                )
            return {"id": row[0], "title": row[1], "updated_at": row[2]}


@router.delete("/sessions/{session_id}")
def delete_chat_session(session_id: int, user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id_session FROM chat_session WHERE id_session = %s AND id_user = %s",
                (session_id, user_id),
            )
            if not cur.fetchone():
                raise HTTPException(
                    status_code=403, detail="Sesi tidak ditemukan atau akses ditolak."
                )

            cur.execute("DELETE FROM chat_message WHERE id_session = %s", (session_id,))
            cur.execute(
                "DELETE FROM chat_session WHERE id_session = %s AND id_user = %s",
                (session_id, user_id),
            )
            return {"success": True}
