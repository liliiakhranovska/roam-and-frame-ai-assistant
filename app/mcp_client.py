from claude_agent_sdk import ClaudeAgentOptions

from app.config import settings

from app.model_router import choose_model

MCP_SERVER_NAME = "roam-and-frame"


def build_options(jwt: str) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model=choose_model(),
        mcp_servers={
            MCP_SERVER_NAME: {
                "type": "http",
                "url": settings.mcp_url,
                "headers": {"Authorization": f"Bearer {jwt}"},
            }
        },
        strict_mcp_config=True,   # only this server, none of your personal connectors
        setting_sources=[],       # ignore your local Claude Code settings
        tools=[],                 # no built-in file or shell tools
        allowed_tools=[f"mcp__{MCP_SERVER_NAME}__*"],
    )