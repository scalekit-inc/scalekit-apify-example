"""
HubSpot CLI Chat Agent
======================
A conversational agent that can query and update HubSpot using natural language.
Tools are provided by Scalekit's LangChain integration — all 87 HubSpot tools
are available out of the box (contacts, companies, deals, notes, tasks, etc.)

Usage:
    uv run agent.py

Example prompts:
    "Show me all companies added today"
    "Find notes on Piccolo Forno"
    "Search for restaurants in HubSpot"
    "How many companies do we have?"
"""

import warnings

# Suppress LangGraph deprecation warning for create_react_agent
warnings.filterwarnings("ignore", category=DeprecationWarning, module="langgraph")

from langchain_openai import ChatOpenAI
# from langchain_anthropic import ChatAnthropic  # uncomment to use Claude instead
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import HumanMessage
from scalekit.client import ScalekitClient
from config import cfg

# ---------------------------------------------------------------------------
# Scalekit client — provides HubSpot tools as LangChain-compatible tools
# ---------------------------------------------------------------------------
scalekit_client = ScalekitClient(
    env_url=cfg.SCALEKIT_ENVIRONMENT_URL,
    client_id=cfg.SCALEKIT_CLIENT_ID,
    client_secret=cfg.SCALEKIT_CLIENT_SECRET,
)
actions = scalekit_client.actions

# ---------------------------------------------------------------------------
# Load all HubSpot tools scoped to this user's connected account.
# Scalekit wraps each tool with the OAuth token injection automatically.
# ---------------------------------------------------------------------------
def build_agent():
    """
    Loads all HubSpot tools from Scalekit and builds the LangGraph ReAct agent.
    Called by demo.py or directly when running agent.py standalone.
    """
    print("Loading HubSpot tools from Scalekit...")
    tools = actions.langchain.get_tools(
        identifier=cfg.SCALEKIT_USER_IDENTIFIER,
        connection_names=[cfg.SCALEKIT_CONNECTION_NAME],
        page_size=100,  # fetch all available tools (default is 10)
    )
    print(f"Loaded {len(tools)} tools.\n")

    # Option 1: OpenAI (default)
    model = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    # Option 2: Anthropic — uncomment and comment out the line above to use Claude
    # model = ChatAnthropic(model="claude-haiku-4-5-20251001", temperature=0)

    return create_react_agent(
        model=model,
        tools=tools,
        prompt=(
            "You are a HubSpot CRM assistant for a restaurant lead pipeline. "
            "The pipeline scrapes restaurants from Google Maps and stores them as companies in HubSpot, "
            "along with notes containing Google ratings, reviews, address, and Maps URL.\n\n"
            "You help sales reps explore and act on these leads. "
            "You can search companies, read notes, create tasks, log calls, and more.\n\n"
            "Guidelines:\n"
            "- Be concise and direct.\n"
            "- When listing companies or notes, format them clearly with bullet points.\n"
            "- When a user asks about a restaurant, check both the company record and its notes.\n"
            "- Dates in HubSpot are in ISO format — convert them to readable format when displaying.\n"
            "- If a tool call fails, explain what went wrong in plain English."
        ),
    )


def chat(agent):
    """
    Simple CLI loop — reads user input, runs the agent, prints the response.
    Maintains full conversation history so the agent has context across turns.
    Type 'exit' or 'quit' to stop.
    """
    print("""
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

  Type 'exit' to quit.
""")
    history = []

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        history.append(HumanMessage(content=user_input))
        result   = agent.invoke({"messages": history})
        response = result["messages"][-1]
        print(f"\nAgent: {response.content}\n")
        history  = result["messages"]


if __name__ == "__main__":
    chat(build_agent())
