import json
from collections.abc import Sequence
from zoneinfo import ZoneInfo

from app.models import Message

import logging

log = logging.getLogger(__name__)

def _turn(question: Message, reply: Message, zone: ZoneInfo) -> dict:
    return {
        "date": question.created_at.astimezone(zone).date().isoformat(),
        "question": question.content,
        "summary": reply.content,
        "items": reply.items or [],
        "toolCalls": [{"name": c["name"], "arguments": c["arguments"]} for c in reply.tool_calls or []],
    }


def _render(turns: list[dict]) -> str:
    # "<" is escaped so that stored text cannot close the surrounding tag
    return json.dumps(turns, ensure_ascii=False).replace("<", "\\u003c")


def build_prompt(text: str, messages: Sequence[Message], timezone: str, max_turns: int, max_chars: int) -> str:
    zone = ZoneInfo(timezone)
    # messages are stored in pairs: a question, then its answer
    turns = [_turn(q, r, zone) for q, r in zip(messages[::2], messages[1::2])]
    turns = turns[-max_turns:] if max_turns > 0 else []
    while turns and len(_render(turns)) > max_chars:
        turns.pop(0)
    if not turns:
        prompt = text
    else:
        prompt = (
            f"<conversation_history>\n{_render(turns)}\n</conversation_history>\n\n"
            f"<new_question>\n{text}\n</new_question>"
        )
    log.debug("Prompt for the model:\n%s", prompt)
    return prompt