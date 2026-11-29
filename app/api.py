import asyncio
import logging
from typing import Any
from zoneinfo import ZoneInfo

from claude_agent_sdk import ClaudeSDKError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.agent import AssistantError, ask
from app.auth import verified_token
from app.config import settings

router = APIRouter(prefix="/api/v1/assistant")
log = logging.getLogger(__name__)


class AskRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    timezone: str = "UTC"

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except Exception:
            raise ValueError("Unknown timezone, use an IANA name such as Europe/Kyiv")
        return value


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any]
    isError: bool

class Answer(BaseModel):
    summary: str
    items: list[dict[str, Any]]

class AskResponse(BaseModel):
    answer: Answer
    toolCalls: list[ToolCall]


@router.post("/ask", response_model=AskResponse)
async def ask_assistant(request: AskRequest, token: str = Depends(verified_token)):
    try:
        return await asyncio.wait_for(
            ask(request.text, request.timezone, token),
            settings.request_timeout_seconds,
        )
    except asyncio.TimeoutError:
        raise HTTPException(504, "The assistant took too long")
    except (AssistantError, ClaudeSDKError):
        log.exception("Assistant request failed")
        raise HTTPException(502, "The assistant is unavailable")