# CLAUDE.md

## Project Overview

This is a **hackathon template** that demonstrates Scalekit AgentKit + Apify integration. It scrapes restaurants from Google Maps via Apify, pushes them to HubSpot as companies + notes via Scalekit, and provides a CLI chat agent with ~87 HubSpot tools.

**This project is used as a starter template by many people.** Keep it clean, well-commented, and easy to follow.

## Quick Reference

```bash
uv sync                # Install dependencies
cp .env.example .env   # Create env file (fill in credentials)
uv run demo.py         # Full demo: pipeline + chat agent
uv run main.py         # Pipeline only: scrape + push to HubSpot
uv run agent.py        # Chat agent only: explore HubSpot data
```

## Project Structure

```
main.py         Pipeline: Google Maps scrape → HubSpot push (via Scalekit)
agent.py        LangGraph ReAct chat agent with ~87 HubSpot tools
demo.py         Thin orchestrator — runs pipeline then agent
config.py       Centralized env var loading with validation
.env.example    Template for all environment variables
.env            Actual credentials (git-ignored, never commit)
pyproject.toml  Dependencies managed by uv
architecture.svg  Architecture diagram referenced in README
```

## Architecture

Two data flows, both routing through Scalekit as middleware:

1. **Pipeline** (`main.py`): Google Maps → Apify → App → `actions.execute_tool()` → Scalekit → HubSpot
2. **Chat Agent** (`agent.py`): User → LangGraph ReAct Agent → `actions.langchain.get_tools()` → Scalekit → HubSpot

**The app never calls the HubSpot API directly.** All HubSpot interactions go through Scalekit, which manages OAuth tokens, tool execution, and token refresh.

## Key Patterns

### Scalekit Client Initialization
```python
from scalekit.client import ScalekitClient
client = ScalekitClient(env_url=..., client_id=..., client_secret=...)
actions = client.actions
```

### OAuth Flow (main.py)
```python
actions.get_or_create_connected_account(connection_name=..., identifier=...)
actions.get_authorization_link(connection_name=..., identifier=...)
```

### Tool Execution (main.py)
```python
result = actions.execute_tool(
    connection_name=..., identifier=...,
    tool_name="hubspot_company_create",
    tool_input={"name": "Acme Inc"},
)
data = result.data  # plain dict — use .data, not the raw response
```

### LangChain Tool Loading (agent.py)
```python
tools = actions.langchain.get_tools(
    identifier=...,
    connection_names=[...],  # NOTE: list, not singular
    page_size=100,           # default is 10 — must set higher to get all tools
)
```

### Apify Actor Call (main.py)
```python
from apify_client import ApifyClient
client = ApifyClient(token=...)
run = client.actor("nwua9Gu5YrADL7ZDj").call(run_input={...})
items = list(client.dataset(run["defaultDatasetId"]).iterate_items())
```

## HubSpot Tools Used in Pipeline

- `hubspot_company_create` — creates a company record
- `hubspot_note_log` — logs a note engagement
- `hubspot_association_create` — associates a note with a company

The chat agent has access to all ~87 tools (contacts, companies, deals, notes, tasks, calls, etc.).

## Debugging — Common Issues

### Tool call failures

When a Scalekit tool call fails (e.g. `execute_tool()` or an agent tool invocation returns an error):

1. **Check the tool call logs** in the Scalekit dashboard for the full request/response
2. Ask the user to paste the error response from the logs
3. Common causes:
   - Invalid field values (see HubSpot enum issue below)
   - Missing required fields in `tool_input`
   - OAuth token expired (Scalekit usually auto-refreshes, but check connected account status)

**Docs:** https://docs.scalekit.com/agentkit/quickstart/

### gRPC RESOURCE_EXHAUSTED / metadata size exceeds limit

This happens when the HubSpot API returns a very large error response (>16KB) that overflows gRPC metadata. The most common cause is sending an invalid value for a **strict enum field** like `industry`. HubSpot returns a ~16KB error listing all valid enum values.

**Fix:** Don't pass free-text values to HubSpot enum fields. The `industry` field is intentionally excluded from `build_company_input()` in main.py for this reason. Google Maps category strings (e.g. "Cocktail bar") are not valid HubSpot industry values.

### `connection_names` vs `connection_name`

- `actions.execute_tool()` takes `connection_name` (singular string)
- `actions.langchain.get_tools()` takes `connection_names` (list of strings)

Mixing these up causes confusing errors.

### Only 10 tools loaded

`get_tools()` defaults to `page_size=10`. Set `page_size=100` to load all ~87 HubSpot tools.

### apify-client version

Must use `apify-client>=1.0.0,<2.0.0`. Version 3.x has Pydantic validation errors due to API response schema mismatches.

### `NoneType` has no attribute `strip` in reviews

Google Maps review text can be `None` even when the key exists. Always use `(r.get("text") or "").strip()` instead of `r.get("text", "").strip()`.

### `result.data` vs raw response

`actions.execute_tool()` returns an `ExecuteToolResponse` object. Use `result.data` to get the plain dict. Calling `.get("id")` on the raw response object will fail.

## Configuration

All env vars are loaded in `config.py` via the `Config` class. Import as:
```python
from config import cfg
```

Required vars raise `EnvironmentError` with a clear message if missing. Optional vars have sensible defaults. See `.env.example` for the full list.

### Required Variables
- `SCALEKIT_ENV_URL`, `SCALEKIT_CLIENT_ID`, `SCALEKIT_CLIENT_SECRET`
- `SCALEKIT_CONNECTION_NAME`, `SCALEKIT_USER_IDENTIFIER`
- `APIFY_TOKEN`

### Optional Variables (with defaults)
- `SEARCH_QUERY` → `restaurant`
- `SEARCH_LOCATION` → `San Francisco, USA`
- `MAX_RESULTS` → `10`
- `MAX_REVIEWS` → `10`
- `APIFY_GOOGLE_MAPS_ACTOR` → `nwua9Gu5YrADL7ZDj`

## Documentation Links

- **Scalekit AgentKit Quickstart:** https://docs.scalekit.com/agentkit/quickstart/
- **Scalekit Connected Accounts:** https://docs.scalekit.com/agentkit/connected-accounts/
- **Scalekit Tools Reference:** https://docs.scalekit.com/agentkit/tools/scalekit-optimized-tools/
- **Apify Google Maps Scraper:** https://apify.com/compass/crawler-google-places
- **LangGraph ReAct Agent:** https://langchain-ai.github.io/langgraph/
- **HubSpot API:** https://developers.hubspot.com/docs/api/overview

## Style Guidelines

- All config access goes through `from config import cfg` — never use `os.environ` directly
- Keep functions well-commented — this is a demo/template project
- Print progress to console (e.g. `[Scalekit]`, `[Apify]`, `[HubSpot]` prefixes) so users can follow what's happening
- Filter out empty strings before sending to Scalekit tools to avoid gRPC payload bloat
- Use `clean_domain()` on URLs before passing to HubSpot — long redirect URLs cause gRPC overflow

## Modifying the Pipeline

To scrape a different type of business:
1. Change `SEARCH_QUERY` in `.env` (e.g. `coffee shop`, `dentist`)
2. Optionally change `SEARCH_LOCATION`
3. Re-run `uv run main.py`

To swap the Apify actor:
1. Set `APIFY_GOOGLE_MAPS_ACTOR` in `.env` to the new actor ID
2. Update `search_google_maps()` in main.py if the actor's input/output schema differs

To switch the agent LLM from OpenAI to Anthropic:
1. Set `ANTHROPIC_API_KEY` in `.env`
2. In `agent.py`, uncomment the `ChatAnthropic` import and model line, comment out the `ChatOpenAI` one
