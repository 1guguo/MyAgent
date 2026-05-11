"""FastAPI routes for the agent system."""

import asyncio
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse

from server.config import SESSIONS_DIR
from server.core.agent import Agent, StreamEvent
from server.models import ChatRequest, SessionInfo, SessionDetail, ToolInfo, ToolTestRequest

router = APIRouter()


def _ensure_sessions_dir():
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def _session_file(session_id: str) -> Path:
    return SESSIONS_DIR / f"{session_id}.json"


def _list_sessions() -> list[SessionInfo]:
    _ensure_sessions_dir()
    sessions = []
    for fname in sorted(SESSIONS_DIR.glob("*.json")):
        try:
            with open(fname, "r", encoding="utf-8") as f:
                data = json.load(f)
            sessions.append(SessionInfo(
                id=data["id"],
                title=data.get("title", "Untitled"),
                created_at=data.get("created_at", ""),
                updated_at=data.get("updated_at", ""),
                message_count=data.get("message_count", 0)
            ))
        except Exception:
            continue
    return sessions


def _load_session(session_id: str) -> dict | None:
    filepath = _session_file(session_id)
    if not filepath.exists():
        return None
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_session(session_id: str, data: dict) -> None:
    _ensure_sessions_dir()
    with open(_session_file(session_id), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ============================================================
# Session endpoints
# ============================================================

@router.get("/sessions")
async def list_sessions():
    """List all sessions."""
    return _list_sessions()


@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get session details."""
    data = _load_session(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionDetail(
        id=data["id"],
        title=data.get("title", "Untitled"),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
        messages=data.get("messages", []),
        token_usage=data.get("token_usage", {})
    )


@router.post("/sessions")
async def create_session():
    """Create a new session."""
    session_id = str(uuid.uuid4())[:12]
    now = datetime.now().isoformat()
    data = {
        "id": session_id,
        "title": "Untitled",
        "created_at": now,
        "updated_at": now,
        "messages": [],
        "message_count": 0,
        "token_usage": {"prompt": 0, "completion": 0, "total": 0}
    }
    _save_session(session_id, data)
    return {"id": session_id, "title": "Untitled", "created_at": now}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session."""
    filepath = _session_file(session_id)
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="Session not found")
    filepath.unlink()
    return {"deleted": session_id}


# ============================================================
# Chat endpoint (SSE streaming)
# ============================================================

@router.post("/sessions/{session_id}/chat")
async def chat(session_id: str, request: ChatRequest):
    """Send a message and get SSE streaming response."""
    data = _load_session(session_id)
    if not data:
        raise HTTPException(status_code=404, detail="Session not found")

    # Build agent for this session
    from server.config import get_config
    from server.tools.registry import ToolRegistry
    from server.tools.builtin import register_builtins, register_placeholders, register_memory_tools

    config = get_config()
    registry = ToolRegistry()
    register_builtins(registry)
    register_placeholders(registry)
    register_memory_tools(registry)

    agent = Agent(config, registry)
    agent.messages = data.get("messages", [])
    agent.total_prompt_tokens = data.get("token_usage", {}).get("prompt", 0)
    agent.total_completion_tokens = data.get("token_usage", {}).get("completion", 0)

    # Attach memory store
    from server.memory.store import MemoryStore
    memory_store = MemoryStore()
    memory_store.load()
    agent.load_memory(memory_store)

    # Apply optional parameters from request
    if request.options:
        if "max_iterations" in request.options:
            agent.max_iterations = request.options["max_iterations"]
        if "temperature" in request.options:
            agent.temperature = request.options["temperature"]
        if "max_tokens" in request.options:
            agent.max_tokens = request.options["max_tokens"]

    # Build attachments from request
    attachments = []
    for att in request.attachments:
        attachments.append({
            "type": att.type,
            "data": att.data,
            "mime": att.mime,
            "name": att.name
        })

    # SSE event generator with real-time streaming via asyncio.Queue
    queue: asyncio.Queue = asyncio.Queue()

    def stream_callback(event_type: str, event_data: dict):
        queue.put_nowait((event_type, event_data))

    agent.set_stream_callback(stream_callback)

    def run_agent():
        """Run the synchronous agent.chat in a background thread."""
        response_text = ""
        try:
            response_text = agent.chat(request.message, attachments if attachments else None)
        except Exception as e:
            queue.put_nowait(("error", {"error": str(e)}))
        finally:
            # Save session state
            data["messages"] = agent.get_history()
            data["token_usage"] = agent.get_token_stats()
            data["updated_at"] = datetime.now().isoformat()
            if data.get("title") == "Untitled":
                data["title"] = agent.generate_title()
            data["message_count"] = sum(
                1 for m in agent.messages
                if m.get("role") == "assistant" and "tool_calls" not in m
            )
            _save_session(session_id, data)

            # Best-effort reflection after chat
            if response_text:
                try:
                    agent.reflect_and_save_memories(request.message, response_text)
                except Exception:
                    pass

            queue.put_nowait(("__done__", None))

    async def event_generator():
        task = asyncio.create_task(asyncio.to_thread(run_agent))

        # Stream events in real-time as they arrive
        while True:
            event_type, event_data = await queue.get()
            if event_type == "__done__":
                break
            yield {"event": event_type, "data": json.dumps(event_data)}

    return EventSourceResponse(event_generator())


# ============================================================
# Tool endpoints
# ============================================================

@router.get("/tools")
async def list_tools():
    """List all available tools."""
    from server.config import get_config
    from server.tools.registry import ToolRegistry
    from server.tools.builtin import register_builtins, register_placeholders, register_memory_tools

    config = get_config()
    registry = ToolRegistry()
    register_builtins(registry)
    register_placeholders(registry)
    register_memory_tools(registry)

    return registry.get_tool_info()


@router.post("/tools/{tool_name}/test")
async def test_tool(tool_name: str, request: ToolTestRequest):
    """Test execute a tool."""
    from server.config import get_config
    from server.tools.registry import ToolRegistry
    from server.tools.builtin import register_builtins, register_placeholders, register_memory_tools

    config = get_config()
    registry = ToolRegistry()
    register_builtins(registry)
    register_placeholders(registry)
    register_memory_tools(registry)

    result = registry.execute(tool_name, request.arguments)
    return {"tool": tool_name, "result": result}


# ============================================================
# Memory endpoints (debug/inspection)
# ============================================================

@router.get("/memories")
async def list_memories(type: str | None = None):
    """List all stored memories, optionally filtered by type."""
    from server.memory.store import MemoryStore
    from server.memory.models import MemoryType

    store = MemoryStore()
    store.load()

    mem_type = type if type in ("user", "feedback", "skills", "project", "reflection") else None
    entries = store.list_all(mem_type=mem_type)  # type: ignore[arg-type]
    return [
        {
            "id": e.id,
            "type": e.type,
            "title": e.title,
            "importance": e.importance,
            "created_at": e.created_at,
            "keywords": e.keywords,
        }
        for e in entries
    ]


@router.get("/memories/{entry_id}")
async def get_memory(entry_id: str):
    """Get a single memory entry by ID."""
    from server.memory.store import MemoryStore

    store = MemoryStore()
    store.load()
    entry = store.get(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {
        "id": entry.id,
        "type": entry.type,
        "title": entry.title,
        "content": entry.content,
        "importance": entry.importance,
        "created_at": entry.created_at,
        "updated_at": entry.updated_at,
        "keywords": entry.keywords,
    }
