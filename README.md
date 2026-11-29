# roam-and-frame-ai-assistant

AI assistant for [roam-and-frame-ms](https://github.com/liliiakhranovska/roam-and-frame-ms). A customer asks one
question and gets one answer, together with every tool call (with its arguments) used to produce it. There are
no conversations and there is no database.

Built with FastAPI and the Claude Agent SDK, which runs the agent loop and the MCP client. The tools come from
the platform's `mcp-server` and are read-only.

```
customer -> api-gateway (8080) -> assistant (8091) -> Claude
                                        |
                                        +-> mcp-server (8090) -> platform services
```

The service runs on a personal Claude subscription, so it is meant for its owner's own use only.

## Prerequisites

- Python 3.10 or newer
- A Claude subscription and a token created with `claude setup-token`
- `roam-and-frame-ms` running locally: discovery server, gateway, `mcp-server` and the services behind the tools
  (customer, catalog, inventory, cart, order, shipping), plus Postgres
- The public JWT key of that project (`.local/keys/public.b64`, see its README)

## Setup

```sh
python3.13 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | none, required | Subscription token. Must be a real environment variable: a value in `.env` is not enough |
| `JWT_PUBLIC_KEY` | none, required | Single-line base64 public key, used to verify the customer's token |
| `ANTHROPIC_MODEL` | `claude-haiku-5-5` | Model used by the agent |
| `MCP_URL` | `http://localhost:8090/mcp` | MCP server endpoint |
| `SERVER_PORT` | `8091` | Port of the assistant |
| `REQUEST_TIMEOUT_SECONDS` | `60` | Time limit for one question |

All variables except the token can also be set in `.env`. Never commit secrets. Do not set `ANTHROPIC_API_KEY`:
it takes precedence over the subscription token.

## Run

IntelliJ: a Python run configuration with module `app.main`, the repository root as working directory, and the two
required variables.

Terminal, with both required variables exported:

```sh
.venv/bin/python -m app.main
```

Check: `curl localhost:8091/health` returns `{"status":"UP"}`.

## API

`POST /api/v1/assistant/ask`, through the gateway (`localhost:8080`) or directly (`localhost:8091`), with the
customer's token from `POST localhost:8080/api/v1/auth/token`.

```sh
curl -X POST http://localhost:8080/api/v1/assistant/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text": "Find all my orders for this month", "timezone": "Europe/Kyiv"}'
```

| Field | Rules |
|---|---|
| `text` | Required, 1 to 2000 characters |
| `timezone` | IANA name, default `UTC` |

Response (example values):

```json
{
  "answer": {
    "summary": "You have 1 order this month.",
    "items": [
      {"orderId": "00000000-0000-0000-0000-000000000001", "status": "PLACED", "total": 749.00}
    ]
  },
  "toolCalls": [
    {
      "name": "list_orders",
      "arguments": {"createdFrom": "2026-11-01", "createdTo": "2026-11-29", "timezone": "Europe/Kyiv"},
      "isError": false
    }
  ]
}
```

- `answer.items` holds one object per order or product and may be empty. Its field names are chosen by the model
  and can differ between requests.
- `toolCalls` lists the calls in order, including failed ones. `arguments` are what the model sent; defaults applied
  by the MCP server are not shown. It is empty when no tool was needed.

| Status | Meaning |
|---|---|
| 401 | Missing, invalid or expired token |
| 422 | Invalid `text` or `timezone` |
| 502 | The agent or the MCP server failed |
| 504 | The request took longer than `REQUEST_TIMEOUT_SECONDS` |

## Tests

There are no automated tests yet.
