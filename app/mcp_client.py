from claude_agent_sdk import ClaudeAgentOptions

from app.config import settings

from app.model_router import choose_model

# Tools only administrators may use. Hidden from everyone else; the service checks the role as well.
ADMIN_TOOLS = ["mcp__order__list_all_orders"]


def mcp_servers() -> dict[str, str]:
    """name -> URL. The name becomes part of the tool names the model sees: mcp__<name>__<tool>."""
    return {
        "catalog": settings.catalog_mcp_url,
        "customer": settings.customer_mcp_url,
        "cart": settings.cart_mcp_url,
        "order": settings.order_mcp_url,
    }


def build_options(jwt: str, is_admin: bool = False) -> ClaudeAgentOptions:
    headers = {"Authorization": f"Bearer {jwt}"}
    servers = mcp_servers()
    return ClaudeAgentOptions(
        model=choose_model(),
        mcp_servers={name: {"type": "http", "url": url, "headers": headers} for name, url in servers.items()},
        strict_mcp_config=True,   # only these servers, none of your personal connectors
        setting_sources=[],       # ignore your local Claude Code settings
        tools=[],                 # no built-in file or shell tools
        allowed_tools=[f"mcp__{name}__*" for name in servers],
        disallowed_tools=[] if is_admin else ADMIN_TOOLS,
    )