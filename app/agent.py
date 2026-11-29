import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

from claude_agent_sdk import (
    AssistantMessage, ClaudeSDKClient, ResultMessage,
    ToolResultBlock, ToolUseBlock, UserMessage,
)

from app.mcp_client import MCP_SERVER_NAME, build_options

TOOL_PREFIX = f"mcp__{MCP_SERVER_NAME}__"

ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "items": {"type": "array", "items": {"type": "object"}},
    },
    "required": ["summary", "items"],
}


class AssistantError(Exception):
    pass


def system_prompt(timezone: str) -> str:
    today = datetime.now(ZoneInfo(timezone)).strftime("%A, %Y-%m-%d")
    return (
        "You are the Roam & Frame shop assistant. You can only read data, never change it. "
        f"Today is {today}. The customer's timezone is {timezone}; pass it to tools that accept a timezone. "
        "Answer only from tool results. If you cannot find something, say so. "
        "This is a single question with a single answer, so do not ask follow-up questions. "
        "In summary, write one or two plain sentences without Markdown. "
        "In items, put one object per order or product with clearly named fields; "
        "use an empty list if there is nothing to list."
    )


async def wait_for_mcp(client: ClaudeSDKClient) -> None:
    for _ in range(20):
        server = (await client.get_mcp_status())["mcpServers"][0]
        if server["status"] != "pending":
            break
        await asyncio.sleep(0.5)
    if server["status"] != "connected":
        raise AssistantError(f"MCP server is {server['status']}")


async def ask(text: str, timezone: str, jwt: str) -> dict:
    options = build_options(jwt)
    options.system_prompt = system_prompt(timezone)
    options.max_turns = 8
    options.output_format = {"type": "json_schema", "schema": ANSWER_SCHEMA}

    calls = {}  # tool_use_id -> record, kept in call order
    answer = None

    async with ClaudeSDKClient(options=options) as client:
        await wait_for_mcp(client)
        await client.query(text)
        async for message in client.receive_response():
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, ToolUseBlock) and block.name.startswith(TOOL_PREFIX):
                        calls[block.id] = {
                            "name": block.name.removeprefix(TOOL_PREFIX),
                            "arguments": block.input,
                            "isError": False,
                        }
            elif isinstance(message, UserMessage) and isinstance(message.content, list):
                for block in message.content:
                    if isinstance(block, ToolResultBlock) and block.tool_use_id in calls:
                        calls[block.tool_use_id]["isError"] = bool(block.is_error)
            elif isinstance(message, ResultMessage):
                if message.is_error:
                    raise AssistantError(f"Agent failed: {message.subtype}")
                answer = message.structured_output

    if answer is None:
        raise AssistantError("No answer received")
    return {"answer": answer, "toolCalls": list(calls.values())}