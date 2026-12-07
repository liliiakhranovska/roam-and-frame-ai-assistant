import asyncio
import uuid

from app import repository
from app.agent import ask
from app.auth import Caller
from app.config import settings
from app.db import SessionFactory


class ConversationNotFound(Exception):
    pass


async def ask_in_conversation(
        caller: Caller, text: str, timezone: str, conversation_id: uuid.UUID | None
) -> dict:
    history = []
    if conversation_id is not None:
        async with SessionFactory.begin() as session:
            conversation = await repository.get_conversation(session, caller.customer_id, conversation_id)
        if conversation is None:
            raise ConversationNotFound
        history = conversation.messages

    # no database session is open while the agent works
    result = await asyncio.wait_for(
        ask(text, timezone, caller.token, history, caller.is_admin),
        settings.request_timeout_seconds,
    )

    async with SessionFactory.begin() as session:
        saved_id = await repository.save_turn(
            session, caller.customer_id, conversation_id, text, result["answer"], result["toolCalls"])
    if saved_id is None:  # deleted while the agent was working
        raise ConversationNotFound

    return {"conversationId": saved_id, **result}