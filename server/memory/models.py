"""Memory data models."""

from typing import Literal

from pydantic import BaseModel, Field

MemoryType = Literal["user", "feedback", "skills", "project", "reflection"]


class MemoryEntry(BaseModel):
    """A single memory entry stored as a markdown file."""
    id: str
    type: MemoryType
    title: str
    content: str
    importance: float = Field(ge=0.0, le=1.0, default=0.5)
    created_at: str
    updated_at: str
    keywords: list[str] = Field(default_factory=list)
