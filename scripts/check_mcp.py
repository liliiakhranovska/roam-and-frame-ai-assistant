import asyncio
import os

from claude_agent_sdk import ClaudeSDKClient

from app.mcp_client import build_options


async def main():
    async with ClaudeSDKClient(options=build_options(os.environ["TEST_JWT"])) as client:
        for _ in range(20):
            server = (await client.get_mcp_status())["mcpServers"][0]
            if server["status"] != "pending":
                break
            await asyncio.sleep(0.5)

        print("status:", server["status"], server.get("error", ""))
        for tool in server.get("tools", []):
            print(" -", tool["name"])


asyncio.run(main())