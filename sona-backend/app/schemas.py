from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

MAX_MESSAGE_CHARS = 4000
MAX_MESSAGES = 24
MAX_TOTAL_CHARS = 16000


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=MAX_MESSAGES)
    mode: Literal["voice", "chat"] = "chat"
    owner_name: str | None = Field(default=None, max_length=40)
    language: str | None = Field(default=None, max_length=16)


class ChatResponse(BaseModel):
    reply: str
    model: str
