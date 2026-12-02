import asyncio
import logging
import uuid
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from claude_agent_sdk import ClaudeSDKError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app import repository
from app.agent import AssistantError
from app.auth import Caller, current_caller
from app.service import ConversationNotFound, ask_in_conversation
from app.db import SessionFactory
from app.models import Conversation

router = APIRouter(prefix="/api/v1/assistant")
log = logging.getLogger(__name__)


class AskRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    timezone: str = "UTC"
    conversationId: uuid.UUID | None = None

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
    response: Any = None
    isError: bool

class Answer(BaseModel):
    summary: str
    items: list[dict[str, Any]]

class AskResponse(BaseModel):
    conversationId: uuid.UUID
    answer: Answer
    toolCalls: list[ToolCall]

class ConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    createdAt: datetime
    updatedAt: datetime

class MessageView(BaseModel):
    role: str
    text: str
    items: list[dict[str, Any]] | None
    toolCalls: list[ToolCall] | None
    createdAt: datetime

class ConversationDetail(ConversationSummary):
    messages: list[MessageView]


def summary_of(conversation: Conversation) -> ConversationSummary:
    return ConversationSummary(
        id=conversation.id,
        title=conversation.title,
        createdAt=conversation.created_at,
        updatedAt=conversation.updated_at,
    )


def not_found() -> HTTPException:
    return HTTPException(404, "Conversation not found")

@router.post("/ask", response_model=AskResponse)
async def ask_assistant(request: AskRequest, caller: Caller = Depends(current_caller)):
    try:
        return await ask_in_conversation(caller, request.text, request.timezone, request.conversationId)
    except ConversationNotFound:
        raise not_found()
    except asyncio.TimeoutError:
        raise HTTPException(504, "The assistant took too long")
    except (AssistantError, ClaudeSDKError):
        log.exception("Assistant request failed")
        raise HTTPException(502, "The assistant is unavailable")

@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations(caller: Caller = Depends(current_caller)):
    async with SessionFactory.begin() as session:
        found = await repository.list_conversations(session, caller.customer_id)
    return [summary_of(conversation) for conversation in found]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: uuid.UUID, caller: Caller = Depends(current_caller)):
    async with SessionFactory.begin() as session:
        conversation = await repository.get_conversation(session, caller.customer_id, conversation_id)
    if conversation is None:
        raise not_found()
    return ConversationDetail(
        **summary_of(conversation).model_dump(),
        messages=[
            MessageView(role=m.role, text=m.content, items=m.items,
                        toolCalls=m.tool_calls, createdAt=m.created_at)
            for m in conversation.messages
        ],
    )


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: uuid.UUID, caller: Caller = Depends(current_caller)):
    async with SessionFactory.begin() as session:
        deleted = await repository.delete_conversation(session, caller.customer_id, conversation_id)
    if not deleted:
        raise not_found()