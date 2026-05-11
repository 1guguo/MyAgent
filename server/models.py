"""Pydantic models for request/response."""

from typing import Any
from pydantic import BaseModel, Field


class Attachment(BaseModel):
    """File attachment in a message."""
    type: str = Field(..., description="Type: image, file, etc.")
    data: str = Field(..., description="Base64 encoded content")
    mime: str = Field(..., description="MIME type")
    name: str = Field(..., description="Filename")


class ChatRequest(BaseModel):
    """Chat request body."""
    message: str = Field(..., description="User message text")
    attachments: list[Attachment] = Field(default_factory=list, description="Optional file attachments")
    options: dict[str, Any] | None = Field(default=None, description="Optional chat parameters")


class SessionInfo(BaseModel):
    """Session list item."""
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int


class SessionDetail(BaseModel):
    """Full session data."""
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: list[dict[str, Any]]
    token_usage: dict[str, int] = Field(default_factory=lambda: {"prompt": 0, "completion": 0, "total": 0})


class ToolInfo(BaseModel):
    """Tool metadata."""
    name: str
    description: str
    parameters: dict[str, Any]


class ToolTestRequest(BaseModel):
    """Tool test execution request."""
    arguments: dict[str, Any] = Field(default_factory=dict)
