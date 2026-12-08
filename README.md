# Restaurant Lead Pipeline

Scrape restaurants from Google Maps, push them to HubSpot as leads, and chat with your CRM — all powered by **Scalekit**.

## What It Does

1. **Scrapes** restaurant data from Google Maps using [Apify's Google Maps Scraper](https://apify.com/compass/crawler-google-places) — returns name, phone, website, rating, reviews, address, and category.
2. **Pushes** each restaurant into HubSpot as a Company record with an associated Note containing Google Maps context (rating, reviews, address, Maps URL). All HubSpot API calls go through Scalekit, which handles OAuth tokens automatically.
3. **Chat Agent** — a LangGraph ReAct agent with access to all ~87 HubSpot tools lets you explore the data conversationally. Ask _"Show me all companies added today"_ or _"Find notes on Piccolo Forno"_.

## Architecture

![Architecture Diagram](./architecture.svg)

**Two flows, one middleware:**

- **Pipeline Flow** (solid arrows) — `main.py` scrapes Google Maps via Apify, then pushes companies and notes to HubSpot through Scalekit's `execute_tool()`.
- **Agent Flow** (dashed arrows) — `agent.py` loads all ~87 HubSpot tools as LangChain-compatible tools via Scalekit's `get_tools()`, then uses a LangGraph ReAct agent to handle natural language queries.

Both flows route through **Scalekit** — the app never touches the HubSpot API directly.

## How Scalekit Works

Scalekit sits between your app and HubSpot as a middleware layer:

- **OAuth management** — `get_or_create_connected_account()` + `get_authorization_link()` handle the full OAuth flow. No redirect server needed on your side.
- **Token storage & refresh** — Scalekit stores the OAuth token and handles refresh transparently. Your app never sees or manages tokens.
- **Tool execution** — `execute_tool()` injects the stored token and calls the HubSpot API. You just pass the tool name and input.
- **LangChain integration** — `actions.langchain.get_tools()` returns all ~87 HubSpot tools as LangChain-compatible `Tool` objects, ready to drop into any LangChain/LangGraph agent.

## Prerequisites

- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)** package manager
- **[Scalekit](https://docs.scalekit.com/agentkit/quickstart/) account** with AgentKit enabled
- **[Apify](https://console.apify.com/account/integrations) account** with API token
- **HubSpot account** (free tier works) — will be connected via Scalekit OAuth
- **OpenAI API key** (for the chat agent; or Anthropic API key if switching to Claude)

## Setup

### 1. Clone and install

```bash
git clone https://github.com/scalekit-inc/scalekit-apify-example.git
cd scalekit-apify-example
uv sync
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in your credentials:

| Variable | Required | Default | Description |
|---|---|---|---|
| `SCALEKIT_ENVIRONMENT_URL` | Yes | — | Your Scalekit environment URL (e.g. `https://your-env.scalekit.com`) |
| `SCALEKIT_CLIENT_ID` | Yes | — | API client ID from [Scalekit dashboard](https://docs.scalekit.com/agentkit/quickstart/) |
| `SCALEKIT_CLIENT_SECRET` | Yes | — | API client secret from Scalekit dashboard |
| `SCALEKIT_CONNECTION_NAME` | Yes | — | Connection name in AgentKit (e.g. `hubspot`) |
| `SCALEKIT_USER_IDENTIFIER` | Yes | — | Unique user ID for the connected account (e.g. `user_123`) |
| `APIFY_TOKEN` | Yes | — | API token from [Apify console](https://console.apify.com/account/integrations) |
| `OPENAI_API_KEY` | Yes* | — | Required if using OpenAI (default agent model) |
| `ANTHROPIC_API_KEY` | No | — | Required if switching the agent to Claude |
| `SEARCH_QUERY` | No | `restaurant` | Google Maps search term |
| `SEARCH_LOCATION` | No | `San Francisco, USA` | Google Maps search location |
| `MAX_RESULTS` | No | `10` | Number of places to scrape |
| `MAX_REVIEWS` | No | `10` | Number of reviews to fetch per place |
| `APIFY_GOOGLE_MAPS_ACTOR` | No | `nwua9Gu5YrADL7ZDj` | Apify actor ID ([Google Maps Scraper](https://apify.com/compass/crawler-google-places)) |

### 3. Set up Scalekit

1. Create an account at [Scalekit](https://docs.scalekit.com/agentkit/quickstart/)
2. Go to **AgentKit > Connections** and create a new HubSpot connection
3. Note the connection name — it must match `SCALEKIT_CONNECTION_NAME` in your `.env`
4. Copy your API credentials (`SCALEKIT_ENVIRONMENT_URL`, `SCALEKIT_CLIENT_ID`, `SCALEKIT_CLIENT_SECRET`) from the dashboard

### 4. Set up Apify

1. Sign up at [apify.com](https://apify.com)
2. Go to [Account > Integrations](https://console.apify.com/account/integrations)
3. Copy your API token to `APIFY_TOKEN` in `.env`

The pipeline uses the [Google Maps Scraper](https://apify.com/compass/crawler-google-places) actor (`compass/crawler-google-places`) to search for restaurants. You can swap actors by changing `APIFY_GOOGLE_MAPS_ACTOR`.

### 5. Connect HubSpot

On first run, the pipeline automatically detects that HubSpot is not connected and handles the OAuth flow:

1. Opens an authorization URL in your browser
2. You complete the HubSpot OAuth consent screen
3. Press Enter in the terminal to continue

Scalekit stores and manages the token from that point forward — no repeat auth needed.

## Running the App

```bash
# Full demo: scrape restaurants + push to HubSpot + launch chat agent
uv run demo.py

# Pipeline only: scrape and push to HubSpot
uv run main.py

# Chat agent only: explore existing HubSpot data via natural language
uv run agent.py
```

## Example Output

### Pipeline

```
[Scalekit] Connected account ID : ca_xxxxx
[Scalekit] Status               : ACTIVE
[Scalekit] HubSpot connection is active.

[Apify] Searching Google Maps for 'restaurant' in 'San Francisco, USA' (max 10)...
[Apify] Found 10 places.

Pushing 10 places to HubSpot...

[1/10] Piccolo Forno — Italian restaurant — Rating: 4.5
  [HubSpot] Sending company:
    name: Piccolo Forno
    phone: +1 415-xxx-xxxx
    domain: www.piccoloforno.com
    city: San Francisco
    state: California
  [HubSpot] Company created — ID: 12345678
  [HubSpot] Note logged — ID: 87654321
  [HubSpot] Note associated with company.

[2/10] Tartine Bakery — Bakery — Rating: 4.6
  ...

Done. All places pushed to HubSpot.
```

### Chat Agent

```
  ██╗  ██╗██╗   ██╗██████╗ ███████╗██████╗  ██████╗ ████████╗
  ██║  ██║██║   ██║██╔══██╗██╔════╝██╔══██╗██╔═══██╗╚══██╔══╝
  ███████║██║   ██║██████╔╝███████╗██████╔╝██║   ██║   ██║
  ██╔══██║██║   ██║██╔══██╗╚════██║██╔═══╝ ██║   ██║   ██║
  ██║  ██║╚██████╔╝██████╔╝███████║██║     ╚██████╔╝   ██║
  ╚═╝  ╚═╝ ╚═════╝ ╚═════╝ ╚══════╝╚═╝      ╚═════╝    ╚═╝

  █████╗  ██████╗ ███████╗███╗   ██╗████████╗
  ██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝
  ███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║
  ██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║
  ██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║
  ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝

  Powered by Scalekit + Apify

  Ask anything about your companies, e.g:
  "What are the companies in my HubSpot?"

You: What companies were added today?

Agent: Here are the companies added today:
  • Piccolo Forno — Italian restaurant, 4.5/5 rating
  • Tartine Bakery — Bakery, 4.6/5 rating
  • Burma Superstar — Burmese restaurant, 4.3/5 rating
  ...

You: Show me the notes for Piccolo Forno

Agent: Here are the notes for Piccolo Forno:
  Source: Google Maps
  Category: Italian restaurant
  Rating: 4.5 / 5 (1,234 reviews)
  Address: 725 Columbus Ave, San Francisco, CA
  ...
```

## Project Structure

| File | Description |
|---|---|
| `demo.py` | Entry point — runs pipeline then launches the chat agent |
| `main.py` | Pipeline: scrape Google Maps via Apify, push to HubSpot via Scalekit |
| `agent.py` | LangGraph ReAct chat agent with ~87 HubSpot tools from Scalekit |
| `config.py` | Centralized env var loading with validation and sensible defaults |
| `.env.example` | Template for all environment variables |
| `pyproject.toml` | Project metadata and dependencies (managed by uv) |
| `architecture.svg` | Architecture diagram |

## Tech Stack

| Technology | Role |
|---|---|
| [Scalekit SDK](https://docs.scalekit.com/agentkit/quickstart/) (`scalekit-sdk-python`) | OAuth management, tool execution, LangChain integration |
| [Apify Client](https://apify.com/compass/crawler-google-places) (`apify-client`) | Google Maps scraping via `compass/crawler-google-places` actor |
| [LangGraph](https://langchain-ai.github.io/langgraph/) (`langgraph`) | ReAct agent framework |
| [LangChain](https://python.langchain.com/) (`langchain`, `langchain-openai`) | LLM abstraction and tool interface |
| [uv](https://docs.astral.sh/uv/) | Python package manager |

## Links

- [Scalekit Quickstart](https://docs.scalekit.com/agentkit/quickstart/)
- [Scalekit Connected Accounts](https://docs.scalekit.com/agentkit/connected-accounts/)
- [Scalekit Tools](https://docs.scalekit.com/agentkit/tools/scalekit-optimized-tools/)
- [Apify Console](https://console.apify.com)
- [Google Maps Scraper Actor](https://apify.com/compass/crawler-google-places)
- [HubSpot](https://www.hubspot.com)
