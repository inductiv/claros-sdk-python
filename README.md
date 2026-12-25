# ClarOS Python SDK

[![Release](https://github.com/inductiv/claros-sdk-python/actions/workflows/release.yml/badge.svg)](https://github.com/inductiv/claros-sdk-python/actions/workflows/release.yml)
[![Latest Tag](https://img.shields.io/github/v/tag/inductiv/claros-sdk-python?sort=semver&label=latest%20tag)](https://github.com/inductiv/claros-sdk-python/tags)
[![GitHub Release](https://img.shields.io/github/v/release/inductiv/claros-sdk-python?sort=semver&label=release)](https://github.com/inductiv/claros-sdk-python/releases)
[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue)](pyproject.toml)

Python SDK for machine-to-machine (M2M) communication, user authentication, tenant authorization, user-tenant resolution, and inbound real-time event streaming via the ClarOS platform services.

---

## Features

- **FastAPI Route Protection (`ClarOSGuard`)**: Single-line FastAPI dependency for authenticating user tokens and resolving tenant authorization context statelessly.
- **Single-Call Authentication (`authenticate`)**: Authenticates user tokens and resolves tenant context (`user_id`, `tenant_id`, `role`, `permissions`, `license_tier`) in a single unified API method.
- **User & Tenant Resolution (`resolve_user_tenant`)**: Query and retrieve user profile and all associated tenants by email address (`GET /api/v1/platform/users/email`).
- **Automatic OAuth2 M2M Authentication**: Obtains and caches access tokens using the `client_credentials` grant flow (`POST /api/v1/auth/oauth/token`). Supports both standard and wrapped JSON token payloads.
- **Modular Communication Channels**: Send messages and notifications through channel-specific adapters (`client.slack.send()`, `client.email.send()`, `client.discord.send()`, `client.notification.send()`) with scoped bot routing (`client.slack.bot()`).
- **Inbound Real-time Event Streaming (SSE)**: Maintain real-time inbound connection to `/api/v1/comm/inbound/stream` with auto-reconnection, event deduplication, and contextual auto-reply (`event.reply()`).
- **Third-Party Connectors (`client.connectors`)**: Fetch credentials and instantiate official SDK clients (Google, Stripe, ClickHouse, Xero) or call custom HTTP/MCP endpoints with authentication applied and in-memory token caching.
- **AI Agent Sandbox Code Execution (`client.sandbox`)**: Isolated code execution in Python, Bash, and Shell. Supports synchronous execution, asynchronous runs with real-time SSE streaming, stateful multi-step sessions, and standard AI agent tool schemas.
- **Multi-Tenant File Storage (`client.storage`)**: Upload, list, inspect metadata, update `sync_status`, generate pre-signed URLs, download, stream (with HTTP `Range` support), and delete tenant files backed by SeaweedFS.
- **Async API**: Built on `httpx.AsyncClient` for high-performance non-blocking I/O.

---

## Installation

### Via `uv add`

```bash
# Specific release tag (recommended)
uv add "git+https://github.com/inductiv/claros-sdk-python.git@vX.Y.Z"

# With all connectors (Google, Stripe, ClickHouse, Xero, etc.)
uv add "claros-sdk[all] @ git+https://github.com/inductiv/claros-sdk-python.git@vX.Y.Z"

# Individual connector extras:
# uv add "claros-sdk[google] @ git+https://github.com/inductiv/claros-sdk-python.git@vX.Y.Z"
# uv add "claros-sdk[stripe] @ git+https://github.com/inductiv/claros-sdk-python.git@vX.Y.Z"
# uv add "claros-sdk[clickhouse] @ git+https://github.com/inductiv/claros-sdk-python.git@vX.Y.Z"
# uv add "claros-sdk[xero] @ git+https://github.com/inductiv/claros-sdk-python.git@vX.Y.Z"

# Private repo via SSH
uv add "git+ssh://git@github.com/inductiv/claros-sdk-python.git@vX.Y.Z"

# Or latest from main branch
uv add "claros-sdk[all] @ git+https://github.com/inductiv/claros-sdk-python.git"
```

### In `pyproject.toml`

Pinning a release tag using `uv`:

```toml
[project]
dependencies = [
    "claros-sdk[all]>=X.Y.Z",
]

[tool.uv.sources]
claros-sdk = { git = "https://github.com/inductiv/claros-sdk-python.git", tag = "vX.Y.Z" }
```

Replace `X.Y.Z` with [![Latest Tag](https://img.shields.io/github/v/tag/inductiv/claros-sdk-python?sort=semver&label=latest%20tag)](https://github.com/inductiv/claros-sdk-python/tags)

Then synchronize dependencies:

```bash
uv sync
```

---

## Quick Start

### 1. FastAPI Route Protection with `ClarOSGuard`

Use `ClarOSGuard` to protect FastAPI endpoints with a single line of dependency injection (no M2M credentials required for guard/user auth):

```python
from fastapi import FastAPI, Depends
from claros_sdk import ClarOSGuard, ClarOSAuthContext, ClarOSClient

app = FastAPI()

# M2M credentials (client_id/client_secret) are not required when using ClarOSGuard
client = ClarOSClient(base_url="http://localhost:8080")
guard = ClarOSGuard(client)

@app.get("/api/v1/protected")
async def protected_endpoint(auth: ClarOSAuthContext = Depends(guard)):
    return {
        "user_id": auth.user_id,
        "tenant_id": auth.tenant_id,
        "role": auth.role,
        "permissions": auth.permissions,
        "license_tier": auth.license_tier,
    }
```

---

### 2. User Authentication & Authorization (`authenticate`)

Authenticate a user token and resolve tenant context programmatically:

```python
from claros_sdk import ClarOSClient

# client_id and client_secret are optional when verifying user tokens
client = ClarOSClient(base_url="http://localhost:8080")

# Single method call to verify token and resolve tenant context
auth_context = await client.authenticate(
    token="user.jwt.token",
    tenant_id="optional-tenant-uuid",
    workspace_id="optional-workspace-uuid",
)

print(f"User: {auth_context.user_id}")
print(f"Tenant: {auth_context.tenant_id} ({auth_context.tenant_slug})")
print(f"Role: {auth_context.role}")
print(f"Permissions: {auth_context.permissions}")
print(f"Headers Map: {auth_context.headers}")
```

---

### 3. User & Tenant Resolution (`resolve_user_tenant`)

Lookup user details and all associated tenants by user email:

```python
client = ClarOSClient(
    base_url="https://claros-api.inductiv.dev",
    client_id="sa_client_123",
    client_secret="secret_xyz",
)

user_tenant = await client.resolve_user_tenant("finn@user.com")

print(f"User: {user_tenant.payload.first_name} {user_tenant.payload.last_name}")
print(f"Email: {user_tenant.payload.email}")

for tenant in user_tenant.payload.tenants:
    print(f"Tenant: {tenant.name} ({tenant.slug}) - ID: {tenant.id}")
    print(f"Attributes: {tenant.attributes}")
```

---

### 4. Machine-to-Machine (M2M) OAuth2 Authentication (`get_token`)

`client_id` and `client_secret` are required when acquiring M2M OAuth access tokens using the `client_credentials` grant flow (`POST /api/v1/auth/oauth/token`):

```python
from claros_sdk import ClarOSClient

client = ClarOSClient(
    base_url="https://api.claros.ai",
    client_id="sa_client_123",
    client_secret="secret_xyz",
)

# Fetch or return cached M2M access token
token = await client.get_token()
print("M2M Token:", token)

# Force re-fetching from auth service
refreshed_token = await client.get_token(force_refresh=True)
```

---

### 5. Outbound Communication Channels (`email`, `slack`, `discord`, `in-app`)

Send messages and transactional notifications across multiple communication platforms:

```python
client = ClarOSClient(
    base_url="http://localhost:8080",
    client_id="sa_client_123",
    client_secret="secret_xyz",
)

# 1. Send transactional email (`template_name` and `recipient_email` are required)
email_res = await client.email.send(
    recipient_email="john.doe@example.com",
    template_name="monthly-kpi-report",
    recipient_name="John Doe",
    subject="Monthly Financial Overview - August 2026",
    template_data={"Greeting": "Hi John,", "MRR": "$124,500"},
)

# 2. Send Slack message (default webhook or channel)
await client.slack.send(
    channel="C0123456789" or "johndoe@example.com",
    title="Deployment Notice",
    message="Deployment completed successfully.",
)

# 3. Send scoped bot message
support_bot = client.slack.bot("ABC-bot")
await support_bot.send(
    channel="C123456",
    title="Support Ticket",
    message="Ticket #102 opened.",
)

# 4. Send Discord message
await client.discord.send(
    channel="123456789012345678",
    title="Alert",
    message="System alert triggered.",
)

```

#### 5.1 In-App Notification, Targeting & Delivery Rules

```py
await client.notification.send(
    title="Deployment Alert", # required
    message="Service core-platform is now healthy", # required
    user_ids=["usr_123"], # optional
    roles=["admin"], # optional
    initiator_id="usr_actor", # optional

    # Anything else customized data can be sent. For example:
    action_url="https://dashboard.claros.io/deployments/123",
    severity="info",
    metadata={"cluster": "prod-us-east", "version": "v1.4.0"},
)
```

In-app notifications (`client.notification.send`) support recipient targeting via `user_ids` and `roles`, along with sender suppression via `initiator_id`. The backend evaluates delivery using the following rules:

1. **Tenant Broadcast**: If only `tenant_id` is provided (no `user_ids` or `roles`), all members of the tenant receive the notification, except the user identified by `initiator_id` (if specified).
2. **Role Targeting**: If `roles` are provided (e.g. `["admin"]`), only tenant members holding any of those roles receive the notification, excluding `initiator_id`.
3. **User Targeting**: If `user_ids` are provided (e.g. `["user-1", "user-2"]`), only those specified users receive the notification, excluding `initiator_id`.
4. **Union Targeting & Deduplication**: If both `roles` (`["admin"]`) and `user_ids` (`["user-1", "user-2"]`) are specified, delivery targets the union of both sets (all admins plus `user-2`). If `user-1` is already an admin, they are automatically deduplicated so they receive the notification only once, while `initiator_id` is excluded.
5. **Initiator Suppression**: If `initiator_id` matches an otherwise eligible recipient, that user is excluded from delivery so users do not receive their own actions.

---

### 6. Inbound Real-time Event Streaming (SSE)

Receive real-time inbound messages from Slack/Discord over SSE stream (`/api/v1/comm/inbound/stream`):

```python
import asyncio
from claros_sdk import ClarOSClient, InboundMessageEvent

async def main():
    client = ClarOSClient(
        base_url="http://localhost:8080",
        client_id="sa_client_123",
        client_secret="secret_xyz",
    )

    # 1. Global Slack Listener
    @client.slack.on_message
    async def on_slack(event: InboundMessageEvent):
        print(f"Slack message from {event.source.user_id}: {event.message.text}")
        # Contextual auto-reply uses the same bot config_key and channel
        await event.reply(message="Received your message!")

    # 2. Scoped Bot Listener (listens ONLY to ABC-bot events)
    @client.slack.bot("ABC-bot").on_message
    async def on_support(event: InboundMessageEvent):
        print(f"Support bot message: {event.message.text}")

    # 3. Start listening to inbound SSE stream
    await client.listen()

if __name__ == "__main__":
    asyncio.run(main())
```

---

### 7. Third-Party Connectors (`client.connectors`)

Use `client.connectors` to dynamically resolve connection credentials from ClarOS and interact with third-party services and APIs:

#### 7.1 Google Connector (`google`)

Resolves credentials and builds an official `googleapiclient` Resource with OAuth2 Bearer token applied:

```python
# Requires: uv add "claros-sdk[google]"
sheets = await client.connectors.google("sheets")
result = sheets.spreadsheets().values().get(
    spreadsheetId="1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms",
    range="Sheet1!A1:C10",
).execute()
print("Google Sheets rows:", result.get("values", []))

# Custom service and version
drive = await client.connectors.google("my_drive_conn", service="drive", version="v3")
results = drive.files().list().execute()
for file in results.get("files", []):
    print(f"Name: {file['name']} | ID: {file['id']}")
```

#### 7.2 Stripe Connector (`stripe`)

Resolves API key credentials and instantiates an official `stripe.StripeClient`:

```python
# Requires: uv add "claros-sdk[stripe]"
stripe_client = await client.connectors.stripe("stripe")
customers = stripe_client.customers.list(limit=5)
for customer in customers.data:
    print(customer.id, customer.email)
```

#### 7.3 ClickHouse Connector (`clickhouse`)

Resolves credentials and instantiates an official `clickhouse_connect` client:

```python
# Requires: uv add "claros-sdk[clickhouse]"
ch_client = await client.connectors.clickhouse("clickhouse")
query_res = ch_client.query("SELECT 1")
print(query_res.result_rows)
```

#### 7.4 Xero Connector (`xero`)

Resolves OAuth2 credentials and instantiates an official `xero-python` `ApiClient` using the stored user access token with the tenant's connected organization automatically embedded (no client ID, secret, or manual connection selection required):

```python
# Requires: uv add "claros-sdk[xero]"
from xero_python.accounting import AccountingApi

# Builds ApiClient with access token and connected organization xero-tenant-id hard-embedded
xero_client = await client.connectors.xero("xero")

# Access connected organization details directly
print("Connected Org:", xero_client.connected_organization)
print("Xero Tenant ID:", xero_client.tenant_id)

# Call Accounting API directly without manual connection selection:
accounting_api = AccountingApi(xero_client)
invoices = accounting_api.get_invoices(xero_client.tenant_id)
print("Invoices:", invoices)
```

#### 7.5 HTTP / MCP Connector (`http`, `mcp`)

Resolves credentials and applies authentication (`none`, `basic`, `bearer`, `api_key`) and custom headers for any HTTP/REST or MCP endpoint:

```python
# Uses built-in httpx (no extra dependencies required)
http_conn = await client.connectors.http("partner-api")

# GET (returns raw httpx.Response as-is)
resp = await http_conn.get()
print(resp.status_code, resp.json())

# POST with body
resp = await http_conn.post({"action": "sync", "data": [1, 2, 3]})
print(resp.status_code, resp.json())

# Direct one-shot convenience methods
resp = await client.connectors.http_get("partner-api")
resp = await client.connectors.http_post("partner-api", body={"action": "sync"})

# MCP alias (identical behavior)
mcp_conn = await client.connectors.mcp("mcp-server")
mcp_resp = await mcp_conn.post({"jsonrpc": "2.0", "method": "tools/list", "id": 1})
```

---

### 8. AI Agent Sandbox Code Execution (`client.sandbox`)

Safely run isolated code blocks (Python, Bash, Shell) with automatic tenant context resolution, real-time output streaming, stateful sessions, and agent tool bindings:

```python
from claros_sdk import ClarOSClient

async with ClarOSClient(base_url="https://api.claros.ai", tenant_id="tenant-123") as client:
    # 1. Synchronous Execution
    res = await client.sandbox.execute(
        code="print('Hello from ClarOS sandbox!')",
        language="python",
    )
    print(f"Stdout: {res.stdout.strip()} (Exit code: {res.exit_code})")

    # 2. Asynchronous Execution with Real-Time SSE Streaming
    res = await client.sandbox.run(
        code="for i in {1..3}; do echo step $i; sleep 1; done",
        language="bash",
        on_chunk=lambda stream, chunk: print(f"[{stream.upper()}] {chunk}", end=""),
    )

    # 3. Stateful Multi-Step Sessions
    async with client.sandbox.session() as session:
        await session.execute("x = 42")
        calc = await session.execute("print(x * 2)")
        print(f"Result: {calc.stdout.strip()}")  # 84

    # 4. Export OpenAI / Anthropic Tool Schemas
    tools = client.sandbox.get_tools()
    openai_schemas = [t.to_openai_tool() for t in tools]
```

#### Integrating with AI Agent Frameworks (e.g. Agent Fabric)

The sandbox tools conform to agent function calling standards that take a Pydantic `BaseModel` args schema and an async handler.

##### Option A: Bulk Registration from Tool Registry

```python
from agent_fabric import ToolKind, ToolRegistry, tool
from claros_sdk import ClarOSClient

client = ClarOSClient(base_url="https://api.claros.ai", tenant_id="tenant-123")
tools = client.sandbox.get_tools()

registry = ToolRegistry.from_specs([
    tool(
        t.name,
        ToolKind.ACTION,
        t.function,     # Async handler supporting (ctx, args) or (args)
        t.args_schema,  # Pydantic BaseModel class
        description=t.description,
    )
    for t in tools
])
```

##### Option B: Explicit Tool Registration

```python
from agent_fabric import ToolKind, ToolRegistry, tool
from claros_sdk import ClarOSClient
from claros_sdk.sandbox import (
    ExecuteCodeArgs,
    ExecuteCodeAsyncArgs,
    GetExecutionStatusArgs,
    TerminateSessionArgs,
)

client = ClarOSClient(base_url="https://api.claros.ai", tenant_id="tenant-123")
tools = {t.name: t for t in client.sandbox.get_tools()}

registry = ToolRegistry.from_specs([
    tool(
        "execute_code",
        ToolKind.ACTION,
        tools["execute_code"].function,
        ExecuteCodeArgs,
        description="Execute code (Python, Bash, Shell) in an isolated sandbox with tenant scoping.",
    ),
    tool(
        "execute_code_async",
        ToolKind.ACTION,
        tools["execute_code_async"].function,
        ExecuteCodeAsyncArgs,
        description="Enqueue background code execution and receive execution_id for output streaming.",
    ),
    tool(
        "get_execution_status",
        ToolKind.QUERY,
        tools["get_execution_status"].function,
        GetExecutionStatusArgs,
        description="Fetch status and output buffer of an asynchronous execution.",
    ),
    tool(
        "terminate_session",
        ToolKind.ACTION,
        tools["terminate_session"].function,
        TerminateSessionArgs,
        description="Terminate a stateful sandbox session and release its resources.",
    ),
])
```

##### Invocation Calling Conventions

Every tool handler (`tool.function`) automatically unpacks input parameters across standard calling conventions without manual conversion:

1. **Agent Fabric style (`takes_ctx=True`)**: `await tool.function(ctx, args)`
2. **Direct Pydantic style (`takes_ctx=False`)**: `await tool.function(args)`
3. **Keyword style**: `await tool.function(code="print(1)", language="python")`

Tenant headers (`X-Tenant-ID`, `X-Workspace-ID`, `X-User-ID`, `Authorization`) are automatically injected from the `ClarOSClient` instance.

---

### 9. Multi-Tenant File Storage (`client.storage`)

Upload, list, inspect, update sync status, download, stream, and delete tenant files via `/api/v1/platform/storage`:

```python
from pathlib import Path
from claros_sdk import ClarOSClient, StorageSyncStatus

async with ClarOSClient(
    base_url="https://api.claros.ai",
    client_id="sa_client_123",
    client_secret="secret_xyz",
) as client:
    # 1. Upload file (accepts bytes, str/Path, or binary file-like object)
    asset = await client.storage.upload(
        Path("report.csv"),
        category="data",
    )
    print(f"Uploaded {asset.file_name} (ID: {asset.id}, Size: {asset.file_size_bytes}B)")

    # 2. List tenant files (paginated)
    listing = await client.storage.list_files(page=1, limit=20, category="data")
    for item in listing.items:
        print(f"- {item.id}: {item.file_name} ({item.content_type})")

    # 3. Get file metadata
    meta = await client.storage.get_metadata(asset.id)
    print(f"Checksum: {meta.checksum}")

    # 4. Generate pre-signed download URL
    presigned = await client.storage.get_presigned_url(asset.id)
    print(f"Download URL (expires in {presigned.expires_in}s): {presigned.download_url}")

    # 5. Download file bytes directly (for files <= direct streaming limit)
    content = await client.storage.download(asset.id)

    # 6. Stream file chunks (supports optional HTTP Range header)
    async for chunk in client.storage.stream(asset.id, range_header="bytes=0-1023"):
        process_chunk(chunk)

    # 7. Update file sync status (validates against StorageSyncStatus schema)
    updated = await client.storage.update_sync_status(
        asset.id,
        StorageSyncStatus(
            asset_id=asset.id,
            status="synced",
            stage="matching",
            message="Up to date",
            last_synced_at="2026-12-24T18:14:08Z",
            manual_sync_available_at="2026-12-24T18:19:07Z",
            updated_at="2026-12-24T18:14:08Z",
        ),
    )

    # 8. Delete file
    await client.storage.delete(asset.id)
```

---

## API Reference

### Client Class

#### `ClarOSClient(base_url="https://api.claros.ai", client_id=None, client_secret=None, timeout=10.0, httpx_client=None)`

- **Parameters:**
  - `base_url` (`str`): Base URL of the ClarOS service.
  - `client_id` (`str | None`, optional): OAuth2 M2M Client ID. _Required only for M2M operations or calling `get_token()`._
  - `client_secret` (`str | None`, optional): OAuth2 M2M Client Secret. _Required only for M2M operations or calling `get_token()`._
  - `timeout` (`float`, default `10.0`): HTTP request timeout in seconds.
  - `httpx_client` (`httpx.AsyncClient | None`, optional): Custom async HTTP client.

#### Third-Party Connectors:

- **`client.connectors` (`ConnectorsManager`)**:
  - `http(key, force_refresh=False, httpx_client=None, tenant_id=None, **kwargs)` -> `HTTPConnector` with authentication applied.
  - `http_get(key, path="", force_refresh=False, tenant_id=None, **kwargs)` -> Executes GET and returns raw `httpx.Response`.
  - `http_post(key, body=None, path="", force_refresh=False, tenant_id=None, **kwargs)` -> Executes POST and returns raw `httpx.Response`.
  - `mcp(key, ...)` / `mcp_get(...)` / `mcp_post(...)` -> Aliases for `http`, `http_get`, `http_post`.
  - `google(key, service=None, version=None, force_refresh=False, tenant_id=None, **kwargs)` -> Official `googleapiclient` Resource with credentials applied.
  - `stripe(key, force_refresh=False, tenant_id=None, **kwargs)` -> Official `stripe.StripeClient` with ApiKey applied.
  - `clickhouse(key, force_refresh=False, tenant_id=None, **kwargs)` -> Official `clickhouse_connect` client with credentials applied.
  - `xero(key, force_refresh=False, tenant_id=None, **kwargs)` -> Official `xero-python` `ApiClient` with credentials and connected organization `xero-tenant-id` hard-embedded (pass `xero_tenant_id=` to override the Xero org ID).
  - `resolve(key, force_refresh=False, tenant_id=None)` / `get_token(key, force_refresh=False, tenant_id=None)` -> `ConnectorTokenData` (includes `connected_organization`, `credentials`, cached in-memory per `(tenant, key)`, auto-refreshed when expired).
  - `clear_cache(key=None, tenant_id=None)` -> Clears in-memory token cache.

#### User & Tenant Methods:

- **`resolve_user_tenant(email)`** -> `UserTenantResponse`  
  Fetches user details and associated tenant list by email address (`GET /api/v1/platform/users/email`).
- **`authenticate(token, tenant_id=None, workspace_id=None)`** -> `ClarOSAuthContext`  
  Verifies token validity and resolves tenant authorization context in a single call.
- **`verify_token(token)`** -> `TokenVerifyResponse`  
  Verifies access token authenticity and extracts `user_id`.
- **`resolve_tenant_auth_context(token, user_id, tenant_id=None, workspace_id=None)`** -> `TenantAuthContextResponse`  
  Resolves tenant permissions, role, and context headers.
- **`get_token(force_refresh=False)`** -> `str`  
  Fetches or returns cached M2M OAuth2 access token. _(Requires `client_id` and `client_secret`)_

#### Modular Communication Channels:

- **`client.slack` (`SlackChannel`)**:
  - `send(message="", channel=None, title=None, config_key=None, **kwargs)` -> `dict`
  - `bot(config_key)` -> `SlackBot` (scoped bot client)
  - `on_message(handler)` -> Registers a listener for all inbound Slack events
- **`client.email` (`EmailChannel`)**:
  - `send(recipient_email, template_name, recipient_name=None, subject="", template_data=None, **kwargs)` -> `dict`
- **`client.discord` (`DiscordChannel`)**:
  - `send(message="", channel=None, title=None, config_key=None, **kwargs)` -> `dict`
  - `bot(config_key)` -> `DiscordBot` (scoped bot client)
  - `on_message(handler)` -> Registers a listener for all inbound Discord events
- **`client.notification` (`NotificationChannel`)**:
  - `send(title, message, action_url=None, severity=None, metadata=None, **kwargs)` -> `dict`
  - `on_message(handler)` -> Registers a listener for all inbound In-App events
- **`client.channel(channel_type)` (`BaseChannel`)**:
  - Dynamically get or instantiate any communication channel adapter.

#### AI Agent Sandbox Execution:

- **`client.sandbox` (`SandboxManager`)**:
  - `execute(code, language="python", session_id=None, timeout_seconds=None, network_enabled=None, env=None, ...)` -> `ExecuteResponse` (synchronous execution).
  - `execute_async(code, language="python", ...)` -> `AsyncExecuteResponse` (enqueue background execution).
  - `get_execution(execution_id)` -> `ExecuteResponse` (poll status and output buffer).
  - `stream(execution_id)` -> `AsyncIterator[StreamEvent]` (stream SSE output chunks in real time).
  - `run(code, language="python", on_chunk=None, ...)` -> `ExecuteResponse` (convenience runner: dispatches async, streams SSE chunks, and returns completed response).
  - `session(session_id=None)` -> `SandboxSession` (stateful interactive sandbox session with `async with` context manager).
  - `terminate_session(session_id)` -> `bool` (purge stateful session container resources).
  - `get_tools()` -> `list[AgentTool]` (return AI agent tools with JSON Schemas and execution handlers).

#### Multi-Tenant File Storage:

- **`client.storage` (`StorageManager`)**:
  - `upload(file, file_name=None, category="general", content_type=None, subfolder=None, ...)` -> `StorageAsset` (`POST /api/v1/platform/storage/upload`).
  - `list_files(page=1, limit=20, category=None, folder_name=None, ...)` -> `StorageAssetListResponse` (`GET /api/v1/platform/storage/files`).
  - `get_metadata(file_id, ...)` -> `StorageAsset` (`GET /api/v1/platform/storage/files/{id}/metadata`).
  - `update_sync_status(file_id, sync_status, ...)` -> `StorageAsset` (`PUT /api/v1/platform/storage/files/{id}`). Validates `sync_status` against `StorageSyncStatus` (`idle | enqueued | syncing | synced | failed`; optional `stage`: `bronze | silver | matching`; requires `asset_id` and ISO-8601 `updated_at` with timezone).
  - `get_presigned_url(file_id, ...)` -> `PresignedURLResponse` (`GET /api/v1/platform/storage/files/{id}?presign=true`).
  - `download(file_id, ...)` -> `bytes` (`GET /api/v1/platform/storage/files/{id}`).
  - `stream(file_id, range_header=None, chunk_size=65536, ...)` -> `AsyncIterator[bytes]` (`GET /api/v1/platform/storage/files/{id}/stream`).
  - `delete(file_id, ...)` -> `bool` (`DELETE /api/v1/platform/storage/files/{id}`).

#### Inbound SSE Streaming:

- **`listen()`**: Connects and continuously streams inbound SSE events.
- **`start_stream()`**: Connects to the inbound SSE event stream in a background task.
- **`stop_stream()`**: Gracefully stops the active SSE connection.
- **`dispatcher` (`EventEmitter`)**: Custom event dispatcher (`on`, `off`, `emit`).

---

### Models & Dependencies

- **`ClarOSGuard(client_factory)`**:  
  FastAPI dependency callable (`await guard(request)`). Extracts `Authorization: Bearer <token>` or `access_token` cookie along with `X-Tenant-ID` / `X-Workspace-ID` request headers. Sets `request.state.auth_headers` and `request.state.claros_auth_context`.
- **`ClarOSAuthContext`**:
  - `user_id`: `str`
  - `tenant_id`: `str`
  - `tenant_slug`: `str`
  - `role`: `str`
  - `permissions`: `list[str]`
  - `license_tier`: `str`
  - `headers`: `dict[str, str]` (dictionary of `X-*` authorization headers)
- **`ExecuteRequest`**:
  - `code`: `str`, `language`: `Literal["python", "bash", "sh"]`, `session_id`: `str | None`, `timeout_seconds`: `int | None`, `network_enabled`: `bool | None`, `env`: `dict[str, str] | None`
- **`ExecuteResponse`**:
  - `execution_id`: `str | None`, `status`: `str`, `stdout`: `str`, `stderr`: `str`, `exit_code`: `int`, `duration_ms`: `int`, `is_success`: `bool`
- **`AsyncExecuteResponse`**:
  - `execution_id`: `str`, `message`: `str`, `status`: `str`
- **`StreamEvent`**:
  - `event`: `str`, `data`: `str`, `id`: `str | None`, `stream`: `Literal["stdout", "stderr", "system"] | None`
- **`AgentTool`**:
  - `name`: `str`, `description`: `str`, `parameters`: `dict[str, Any]`, `handler`: callable, `to_openai_tool()`: convert to OpenAI schema format
- **`StorageAsset`**:
  - `type`: `Literal["file"]`, `id`: `str`, `tenant_id`: `str`, `user_id`: `str | None`, `category`: `str`, `subfolder`: `str | None`, `file_name`: `str`, `content_type`: `str`, `file_size_bytes`: `int`, `bucket_name`: `str`, `file_key`: `str`, `checksum`: `str | None`, `created_at`: `datetime | str | None`, `updated_at`: `datetime | str | None`
- **`StorageFolder`**:
  - `type`: `Literal["folder"]`, `folder_name`: `str`, `subfolder`: `str`
- **`PresignedURLResponse`**:
  - `id`: `str`, `download_url`: `str`, `expires_at`: `datetime | str | None`, `expires_in`: `int`
- **`StorageAssetListResponse`**:
  - `items`: `list[StorageAsset | StorageFolder]`, `meta`: `StoragePaginationMeta` (`total`, `has_next`, `page`, `limit`)
- **`UserTenantResponse`**:
  - `success`: `bool`
  - `message`: `str`
  - `payload`: `UserTenantPayload` (`id`, `external_id`, `email`, `username`, `first_name`, `last_name`, `status`, `attributes`, `tenants`)
- **`TenantDetail`**:
  - `id`: `str`
  - `name`: `str`
  - `slug`: `str`
  - `status`: `str`
  - `is_system`: `bool`
  - `attributes`: `Any` (Arbitrary type metadata/dict)
  - `parent_tenant_id`: `str | None`
  - `instance_id`: `str | None`
- **`InboundMessageEvent`**:
  - `event_id`: `str`
  - `tenant_id`: `str`
  - `config_key`: `str`
  - `channel_type`: `str`
  - `received_at`: `str`
  - `source`: `InboundEventSource` (`workspace_id`, `channel_id`, `user_id`, `message_id`)
  - `message`: `InboundEventMessage` (`text`, `event_type`, `metadata`)
  - `reply(message, title=None, **kwargs)`: Contextual auto-reply using the event's bot and channel.

---

### Exceptions

- **`ClarOSError`**: Base SDK exception.
- **`ClarOSAuthError`**: Raised on token verification failure or unauthorized access.
- **`ClarOSAPIError`**: Raised on remote service API errors (5xx/4xx responses).
- **`ClarOSSandboxError`**: Raised on sandbox execution or session failures.
- **`ClarOSSandboxTimeoutError`**: Raised when a sandbox execution exceeds its timeout.
