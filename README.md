# roam-and-frame-ai-assistant

AI assistant for [roam-and-frame-ms](https://github.com/liliiakhranovska/roam-and-frame-ms). A customer asks a
question and gets an answer, together with every tool call (with its arguments) used to produce it. Questions
belong to conversations, so a follow-up such as "which of those has shipped?" works. Conversations are stored in
the assistant's own Postgres database, and each customer sees only their own.

Built with FastAPI and the Claude Agent SDK, which runs the agent loop and the MCP client. The tools are read-only
and come from the platform's `mcp-server` and from MCP endpoints in the services themselves (customer-service, cart-service and
order-service so far). Replies are not streamed: each request returns one JSON answer.

```
customer -> api-gateway (8080) -> assistant (8091) -> Claude
                                        |
                                        +-> mcp-server (8090) -> platform services
                                        |
                                        +-> customer-service (8085, /mcp)
                                        |
                                        +-> cart-service (8086, /mcp)
                                        |
                                        +-> order-service (8088, /mcp)
                                        |
                                        +-> assistant database (5433)
```

## How a question is answered

1. The customer's token is verified; its `sub` is the customer id. It is never taken from the request body.
2. With a `conversationId`, the conversation is loaded (404 if it is missing or belongs to someone else).
3. The agent runs. The earlier turns of the conversation are put into the prompt as a block of JSON: the date, the
   question, the answer summary, its `items` and the names and arguments of the tools that were called. The tool
   responses are not put into the prompt, so the agent calls the tools again and the data it reports is current.
   No database transaction is open while the agent works.
4. If the agent succeeds, the question and the answer are saved in one transaction, together with the tool calls
   and their responses (these can contain customer data such as the profile). A failed or timed-out question
   is not saved.

Only the prompt is trimmed to the newest `HISTORY_MAX_TURNS` turns and `HISTORY_MAX_CHARS` characters; the database
keeps every message. Two requests sent at the same time to the same conversation do not see each other's answer.

The service runs on a personal Claude subscription, so it is meant for its owner's own use only.

## Prerequisites

- Python 3.10 or newer
- A Claude subscription and a token created with `claude setup-token`
- Docker, for the assistant's own Postgres (`compose.yaml`)
- `roam-and-frame-ms` running locally: discovery server, gateway, `mcp-server` and the services behind the tools
  (customer, catalog, inventory, cart, order, shipping), plus its Postgres
- The public JWT key of that project (`.local/keys/public.b64`, see its README)

## Setup

```sh
python3.13 -m venv .venv
.venv/bin/pip install -e ".[dev]"
docker compose up -d
JWT_PUBLIC_KEY=<the public key> .venv/bin/alembic upgrade head
```

`docker compose up -d` starts Postgres 18 and creates the `assistant` database and its user. It listens on
`127.0.0.1:5433`, because the platform's Postgres uses 5432. Alembic creates the tables; it needs
`JWT_PUBLIC_KEY` only because it reads the same settings as the application. Run `alembic upgrade head` again
after pulling changes that add a migration.

## Database

| Table | Content |
|---|---|
| `conversation` | `id`, `customer_id`, `title` (the first question, cut to 80 characters), `created_at`, `updated_at` |
| `message` | `conversation_id` (deleted together with the conversation), `role` (`user` or `assistant`), `content`, `items` and `tool_calls` (answers only), `created_at` |

The schema is defined in `app/models.py`. After changing a model:

```sh
JWT_PUBLIC_KEY=<the public key> .venv/bin/alembic revision --autogenerate -m "what changed"
```

Read the generated file in `migrations/versions/` before applying it with `alembic upgrade head`.

`docker compose down` keeps the data. `docker compose down -v` also deletes the volume, and with it every
conversation.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | none, required | Subscription token. Must be a real environment variable: a value in `.env` is not enough |
| `JWT_PUBLIC_KEY` | none, required | Single-line base64 public key, used to verify the customer's token |
| `ANTHROPIC_MODEL` | `claude-haiku-5-5` | Model used by the agent |
| `MCP_URL` | `http://localhost:8090/mcp` | MCP server endpoint |
| `CUSTOMER_MCP_URL` | `http://localhost:8085/mcp` | MCP endpoint of customer-service |
| `CART_MCP_URL` | `http://localhost:8086/mcp` | MCP endpoint of cart-service |
| `ORDER_MCP_URL` | `http://localhost:8088/mcp` | MCP endpoint of order-service |
| `SERVER_PORT` | `8091` | Port of the assistant |
| `REQUEST_TIMEOUT_SECONDS` | `60` | Time limit for one question |
| `DATABASE_URL` | `postgresql+asyncpg://assistant_svc:assistant@localhost:5433/assistant` | Assistant database. The default matches `compose.yaml` and is for local use only |
| `HISTORY_MAX_TURNS` | `10` | Most recent turns of a conversation sent to the model |
| `HISTORY_MAX_CHARS` | `20000` | Size limit for the history in the prompt; the oldest turns are dropped first |

All variables except the token can also be set in `.env`. Never commit secrets. Do not set `ANTHROPIC_API_KEY`:
it takes precedence over the subscription token.

## Run

With the database running (`docker compose up -d`) and migrated.

IntelliJ: a Python run configuration with module `app.main`, the repository root as working directory, and the two
required variables.

Terminal, with both required variables exported:

```sh
.venv/bin/python -m app.main
```

Check: `curl localhost:8091/health` returns `{"status":"UP"}`.

## API

All endpoints are under `/api/v1/assistant`, through the gateway (`localhost:8080`) or directly
(`localhost:8091`), with the customer's token from `POST localhost:8080/api/v1/auth/token`.

| Endpoint | Purpose |
|---|---|
| `POST /ask` | Ask a question, in a new or an existing conversation |
| `GET /conversations` | The customer's conversations, most recently used first, at most 50 |
| `GET /conversations/{id}` | One conversation with all its messages |
| `DELETE /conversations/{id}` | Delete a conversation and its messages (204) |

### Ask

```sh
curl -X POST http://localhost:8080/api/v1/assistant/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text": "Find all my orders for this month", "timezone": "Europe/Kyiv"}'
```

A follow-up repeats the `conversationId` from the previous response:

```sh
curl -X POST http://localhost:8080/api/v1/assistant/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"conversationId": "<id>", "text": "Which of those has shipped?", "timezone": "Europe/Kyiv"}'
```

| Field | Rules |
|---|---|
| `conversationId` | Optional. Missing or `null` starts a new conversation |
| `text` | Required, 1 to 2000 characters |
| `timezone` | IANA name, default `UTC` |

If a question is too ambiguous, the assistant may ask a clarifying question in `answer.summary`, with empty `items`.

Response (example values):

```json
{
  "conversationId": "7f3c5d0e-5b1a-4c55-9a0e-3f6f6f1c2a10",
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
      "response": {"items": [{"orderId": "00000000-0000-0000-0000-000000000001", "status": "PLACED", "total": 749.00}], "total": 1, "truncated": false, "note": null},
      "isError": false
    }
  ]
}
```

- `answer.items` holds one object per order or product and may be empty. Its field names are chosen by the model
  and can differ between requests.
- `toolCalls` lists the calls in order, including failed ones. `arguments` are what the model sent; defaults applied
  by the MCP server are not shown. `response` is what the tool returned: parsed JSON when it is JSON, otherwise
  plain text such as an error message (then `isError` is `true`). `toolCalls` is empty when no tool was needed.

### Conversations

`GET /conversations` returns a list of `id`, `title`, `createdAt` and `updatedAt`. `GET /conversations/{id}` returns
the same fields plus `messages`, oldest first:

```json
{
  "id": "7f3c5d0e-5b1a-4c55-9a0e-3f6f6f1c2a10",
  "title": "Find all my orders for this month",
  "createdAt": "2026-12-01T17:50:00Z",
  "updatedAt": "2026-12-01T17:51:00Z",
  "messages": [
    {"role": "user", "text": "Find all my orders for this month", "items": null, "toolCalls": null, "createdAt": "2026-12-01T17:50:00Z"},
    {"role": "assistant", "text": "You have 1 order this month.", "items": [{"orderId": "…"}],
     "toolCalls": [{"name": "list_orders", "arguments": {}, "response": {"items": []}, "isError": false}], "createdAt": "2026-12-01T17:50:00Z"}
  ]
}
```

A conversation that does not exist and one that belongs to another customer both give 404.

### Errors

| Status | Meaning |
|---|---|
| 401 | Missing, invalid or expired token, or a token whose `sub` is not a UUID |
| 404 | Conversation not found, someone else's, or deleted while the question was being answered |
| 422 | Invalid `text`, `timezone` or conversation id |
| 502 | The agent or an MCP server failed (if any MCP server is down, the whole request fails) |
| 504 | The request took longer than `REQUEST_TIMEOUT_SECONDS` |

## Tests

There are no automated tests yet.
