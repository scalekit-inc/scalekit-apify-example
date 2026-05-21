"""
Restaurant Lead Pipeline — Full Demo
=====================================
Runs the complete demo in two phases:

  Phase 1 — Pipeline (main.py)
    Scrape restaurants from Google Maps via Apify and push them to HubSpot.

  Phase 2 — Chat Agent (agent.py)
    Interactive CLI agent to explore the data using natural language.

Usage:
    uv run demo.py
"""

from main import main as run_pipeline
from agent import build_agent, chat


if __name__ == "__main__":
    # Phase 1: scrape + push to HubSpot
    run_pipeline()

    # Phase 2: interactive chat agent
    chat(build_agent())
