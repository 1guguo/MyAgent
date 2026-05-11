"""Memory tool implementations: save_memory, search_memory, delete_memory."""

import uuid
from datetime import datetime

from server.memory.store import MemoryStore
from server.memory.models import MemoryEntry

_store: MemoryStore | None = None

VALID_TYPES = {"user", "feedback", "skills", "project", "reflection"}


def get_store() -> MemoryStore:
    global _store
    if _store is None:
        _store = MemoryStore()
        _store.load()
    return _store


def save_memory(type: str, title: str, content: str,
                importance: float = 0.5, keywords: list[str] | None = None) -> str:
    """Save a new memory entry."""
    if type not in VALID_TYPES:
        return f"Error: type must be one of {VALID_TYPES}"

    store = get_store()
    entry = MemoryEntry(
        id=MemoryStore.generate_id(),
        type=type,  # type: ignore[arg-type]
        title=title,
        content=content,
        importance=importance,
        created_at=datetime.now().isoformat(),
        updated_at=datetime.now().isoformat(),
        keywords=keywords or [],
    )
    eid = store.add(entry)
    return f"Memory saved: {eid} ({type}) - {title}"


def search_memory(query: str, type: str | None = None, top_k: int = 5) -> str:
    """Search memories by keyword."""
    store = get_store()
    mem_type = type if type in VALID_TYPES else None
    entries = store.search(query, mem_type=mem_type, top_k=top_k)
    if not entries:
        return "No relevant memories found."

    lines = [f"Found {len(entries)} relevant memories:"]
    for e in entries:
        lines.append(f"- [{e.type}] {e.title} (importance: {e.importance})")
        lines.append(f"  {e.content[:200]}")
    return "\n".join(lines)


def delete_memory(entry_id: str) -> str:
    """Delete a memory entry by ID."""
    store = get_store()
    if store.delete(entry_id):
        return f"Memory deleted: {entry_id}"
    return f"Memory not found: {entry_id}"
