"""Build memory context for injection into system prompt."""

from server.memory.store import MemoryStore

MEMORY_CONTEXT_TEMPLATE = """
## Relevant Memories
The following memories may be relevant to the current conversation. Use them to inform your response.

{memory_block}
"""

TYPE_TAGS = {
    "user": "[Preference]",
    "feedback": "[Correction]",
    "skills": "[Skill]",
    "project": "[Decision]",
    "reflection": "[Insight]",
}


def build_memory_context(store: MemoryStore, user_message: str, max_entries: int = 8) -> str:
    """Search for memories relevant to the user message and format them."""
    entries = store.search(user_message, top_k=max_entries, min_importance=0.3)
    if not entries:
        return ""

    parts = []
    for e in entries:
        tag = TYPE_TAGS.get(e.type, "[Memory]")
        parts.append(f"{tag} {e.title}: {e.content}")

    block = "\n\n".join(parts)
    return MEMORY_CONTEXT_TEMPLATE.format(memory_block=block)
