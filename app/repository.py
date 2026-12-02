import uuid
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Conversation, Message


def _owned(customer_id: uuid.UUID, conversation_id: uuid.UUID):
    return Conversation.id == conversation_id, Conversation.customer_id == customer_id

async def list_conversations(session: AsyncSession, customer_id: uuid.UUID, limit: int = 50) -> list[Conversation]:
    query = (
        select(Conversation)
        .where(Conversation.customer_id == customer_id)
        .order_by(Conversation.updated_at.desc())
        .limit(limit)
    )
    return list(await session.scalars(query))


async def get_conversation(
        session: AsyncSession, customer_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation | None:
    query = (
        select(Conversation)
        .where(*_owned(customer_id, conversation_id))
        .options(selectinload(Conversation.messages))
    )
    return await session.scalar(query)


async def delete_conversation(session: AsyncSession, customer_id: uuid.UUID, conversation_id: uuid.UUID) -> bool:
    statement = delete(Conversation).where(*_owned(customer_id, conversation_id)).returning(Conversation.id)
    return await session.scalar(statement) is not None


async def save_turn(
        session: AsyncSession,
        customer_id: uuid.UUID,
        conversation_id: uuid.UUID | None,
        question: str,
        answer: dict[str, Any],
        tool_calls: list[dict[str, Any]],
) -> uuid.UUID | None:
    """Stores a question and its answer. Returns None if the conversation is not the customer's."""
    if conversation_id is None:
        conversation = Conversation(customer_id=customer_id, title=question[:80])
        session.add(conversation)
        await session.flush()  # sends the INSERT, so that the id is available
        conversation_id = conversation.id
    else:
        statement = (
            update(Conversation)
            .where(*_owned(customer_id, conversation_id))
            .values(updated_at=func.now())
            .returning(Conversation.id)
        )
        if await session.scalar(statement) is None:
            return None

    session.add_all([
        Message(conversation_id=conversation_id, role="user", content=question),
        Message(conversation_id=conversation_id, role="assistant", content=answer["summary"],
                items=answer["items"], tool_calls=tool_calls),
    ])
    return conversation_id