"""
Restaurant Lead Pipeline
========================
Workflow:
  1. Ensure HubSpot is connected via Scalekit OAuth
  2. Search Google Maps for restaurants in a given location
     using the Apify compass/crawler-google-places actor
  3. For each place:
       a. Create the company in HubSpot (name, phone, website, city, state)
       b. Log a note on the company with the Google rating + review count
"""

import webbrowser
from datetime import datetime, timezone

from apify_client import ApifyClient
from scalekit.client import ScalekitClient
from config import cfg

# ---------------------------------------------------------------------------
# Clients — credentials and config come from config.py (validated at startup)
# ---------------------------------------------------------------------------
scalekit_client = ScalekitClient(
    env_url=cfg.SCALEKIT_ENVIRONMENT_URL,
    client_id=cfg.SCALEKIT_CLIENT_ID,
    client_secret=cfg.SCALEKIT_CLIENT_SECRET,
)
actions      = scalekit_client.actions
apify_client = ApifyClient(token=cfg.APIFY_TOKEN)


# ===========================================================================
# SECTION 1 — Scalekit / HubSpot helpers
# ===========================================================================

def ensure_hubspot_connected() -> str:
    """
    Ensures the user has an active HubSpot connected account via Scalekit.

    - Calls get_or_create_connected_account; Scalekit creates the record
      in PENDING state if it doesn't exist yet.
    - If not ACTIVE (first run, token expired, or revoked), generates an
      OAuth URL and opens it in the browser. Scalekit handles the callback
      and token storage — no redirect code needed on our side.
    - Waits for the user to finish, then re-checks the status.

    Returns the connected_account_id once ACTIVE.
    """
    response = actions.get_or_create_connected_account(
        connection_name=cfg.SCALEKIT_CONNECTION_NAME,
        identifier=cfg.SCALEKIT_USER_IDENTIFIER,
    )
    account = response.connected_account
    print(f"[Scalekit] Connected account ID : {account.id}")
    print(f"[Scalekit] Status               : {account.status}")

    if account.status != "ACTIVE":
        # Generate a one-time OAuth link for the user to authorise HubSpot
        link_response = actions.get_authorization_link(
            connection_name=cfg.SCALEKIT_CONNECTION_NAME,
            identifier=cfg.SCALEKIT_USER_IDENTIFIER,
        )
        auth_url = link_response.link
        print(f"\n[Scalekit] HubSpot not connected. Opening auth URL in browser...")
        print(f"[Scalekit] If the browser does not open, visit:\n  {auth_url}\n")
        webbrowser.open(auth_url)

        input("Complete HubSpot authorization in the browser, then press Enter...")

        # Re-fetch to confirm the account is now active
        response = actions.get_or_create_connected_account(
            connection_name=cfg.SCALEKIT_CONNECTION_NAME,
            identifier=cfg.SCALEKIT_USER_IDENTIFIER,
        )
        account = response.connected_account
        print(f"[Scalekit] Status after auth: {account.status}")

        if account.status != "ACTIVE":
            raise RuntimeError(
                f"HubSpot account still not active (status: {account.status}). "
                "Ensure you completed the OAuth flow."
            )

    print("[Scalekit] HubSpot connection is active.\n")
    return account.id


def hubspot_tool(tool_name: str, tool_input: dict) -> dict:
    """
    Executes a HubSpot tool via Scalekit Actions and returns the result data.

    Scalekit automatically injects the stored OAuth token and handles
    token refresh — no manual token management needed.

    Returns result.data (a plain dict) so callers can do result.get('id') etc.
    """
    result = actions.execute_tool(
        connection_name=cfg.SCALEKIT_CONNECTION_NAME,
        identifier=cfg.SCALEKIT_USER_IDENTIFIER,
        tool_name=tool_name,
        tool_input=tool_input,
    )
    return result.data


# ===========================================================================
# SECTION 2 — Apify / Google Maps helpers
# ===========================================================================

def search_google_maps(query: str, location: str, max_results: int) -> list[dict]:
    """
    Searches Google Maps for places matching the query + location using Apify.

    Args:
        query:       Search term, e.g. "restaurant"
        location:    Location string, e.g. "San Francisco, USA"
        max_results: Max number of places to return

    Returns a list of raw place dicts from the actor's output dataset.
    """
    print(f"[Apify] Searching Google Maps for '{query}' in '{location}' (max {max_results})...")

    run = apify_client.actor(cfg.APIFY_GOOGLE_MAPS_ACTOR).call(
        run_input={
            "searchStringsArray": [query],
            "locationQuery": location,
            "maxCrawledPlacesPerSearch": max_results,
            "language": "en",
            # Skip permanently closed places — not useful as leads
            "skipClosedPlaces": True,
            # Include all places regardless of whether they have a website
            "website": "allPlaces",
            # Number of reviews to fetch per place (from env, default 2 for testing)
            "maxReviews": cfg.MAX_REVIEWS,
            "reviewsSort": "newest",
        }
    )

    places = list(apify_client.dataset(run["defaultDatasetId"]).iterate_items())
    print(f"[Apify] Found {len(places)} places.\n")
    return places


def extract_place_data(place: dict) -> dict:
    """
    Extracts and normalises the fields we care about from a raw Google Maps result.

    Uses .get() throughout since not every place has every field populated.
    """
    return {
        "name":          place.get("title", ""),
        "phone":         place.get("phone", ""),
        # 'website' on Google Maps is the business's own site
        "website":       place.get("website", ""),
        "city":          place.get("city", ""),
        "state":         place.get("state", ""),
        "address":       place.get("address", ""),
        "category":      place.get("categoryName", ""),
        # Rating out of 5 and total review count — useful sales context
        "rating":        place.get("totalScore"),
        "review_count":  place.get("reviewsCount", 0),
        # Google Maps URL for reference
        "maps_url":      place.get("url", ""),
        # Last 10 reviews — each item has 'text', 'stars', 'name', 'publishAt'
        "reviews":       place.get("reviews", []),
    }


# ===========================================================================
# SECTION 3 — HubSpot push logic
# ===========================================================================

def clean_domain(url: str) -> str:
    """
    Extracts just the hostname from a URL.
    Google Maps website URLs can be very long (redirects, tracking params)
    which causes gRPC metadata to exceed the 16KB server limit.
    e.g. "https://www.example.com/path?utm=..." → "www.example.com"
    """
    url = url.replace("https://", "").replace("http://", "")
    # Drop everything after the first slash (path, query params)
    return url.split("/")[0].split("?")[0]


def build_company_input(data: dict) -> dict:
    """
    Builds the HubSpot company tool_input dict with only non-empty fields.
    Filtering out empty strings prevents unnecessary bloat in the gRPC payload.
    """
    fields = {
        "name":   data["name"],
        "phone":  data["phone"],
        "domain": clean_domain(data["website"]) if data["website"] else "",
        "city":   data["city"],
        "state":  data["state"],
        # Note: HubSpot 'industry' is a strict enum — Google Maps category strings
        # (e.g. "Cocktail bar") are not valid values and cause a HubSpot API error.
        # We include the category in the note body instead.
    }
    # Only send fields that have a non-empty value
    return {k: v for k, v in fields.items() if v}


def push_place_to_hubspot(data: dict) -> None:
    """
    Pushes a single Google Maps place into HubSpot as a Company + Note.

    Steps:
      1. Create the company with available fields (name, phone, website, etc.)
      2. Log a note on the company with the Google rating and review count
         so sales reps have context when they open the record.
    """
    company_input = build_company_input(data)
    print(f"  [HubSpot] Sending company:")
    for k, v in company_input.items():
        print(f"    {k}: {v}")

    # --- Step A: Create the company ---
    company_result = hubspot_tool(
        "hubspot_company_create",
        company_input,
    )
    company_id = company_result.get("id")
    print(f"  [HubSpot] Company created — ID: {company_id}")

    # --- Step B: Log a note with Google Maps context ---
    if company_id and data["rating"] is not None:
        # HubSpot timestamps must be in milliseconds since epoch
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

        # Build reviews block — each review on its own line with star rating
        reviews_block = ""
        if data["reviews"]:
            lines = []
            for r in data["reviews"]:
                stars   = "★" * int(r.get("stars", 0))
                author  = r.get("name", "Anonymous")
                date    = r.get("publishAt", "")
                text    = (r.get("text") or "").strip()
                lines.append(f"{stars} — {author} ({date})\n{text}")
            reviews_block = "\n\n---\nRECENT REVIEWS\n\n" + "\n\n".join(lines)

        note_body = (
            f"Source: Google Maps\n"
            f"Category: {data['category']}\n"
            f"Rating: {data['rating']} / 5 ({data['review_count']} reviews)\n"
            f"Address: {data['address']}\n"
            f"Maps URL: {data['maps_url']}"
            f"{reviews_block}"
        )

        # Create the note engagement
        note_result = hubspot_tool(
            "hubspot_note_log",
            {
                "hs_note_body": note_body,
                "hs_timestamp": str(now_ms),
            },
        )
        note_id = note_result.get("id")
        print(f"  [HubSpot] Note logged — ID: {note_id}")

        # Associate the note with the company
        if note_id:
            hubspot_tool(
                "hubspot_association_create",
                {
                    "from_object_type": "notes",
                    "from_object_id":   note_id,
                    "to_object_type":   "companies",
                    "to_object_id":     company_id,
                },
            )
            print(f"  [HubSpot] Note associated with company.\n")


# ===========================================================================
# MAIN — orchestrates the full pipeline
# ===========================================================================

def main():
    # -------------------------------------------------------------------------
    # Step 1: Ensure HubSpot is connected via Scalekit OAuth.
    # This is a no-op if already active; prompts browser auth if not.
    # -------------------------------------------------------------------------
    ensure_hubspot_connected()

    # -------------------------------------------------------------------------
    # Step 2: Search Google Maps for restaurants via Apify.
    # SEARCH_QUERY, SEARCH_LOCATION and MAX_RESULTS come from .env
    # -------------------------------------------------------------------------
    places = search_google_maps(
        query=cfg.SEARCH_QUERY,
        location=cfg.SEARCH_LOCATION,
        max_results=cfg.MAX_RESULTS,
    )

    if not places:
        print("No places found. Try a different search query or location.")
        return

    # -------------------------------------------------------------------------
    # Step 3: Push each place into HubSpot via Scalekit tools.
    # -------------------------------------------------------------------------
    print(f"Pushing {len(places)} places to HubSpot...\n")
    for i, raw_place in enumerate(places, start=1):
        data = extract_place_data(raw_place)
        print(f"[{i}/{len(places)}] {data['name']} — {data['category']} — Rating: {data['rating']}")
        push_place_to_hubspot(data)

    print("Done. All places pushed to HubSpot.")


if __name__ == "__main__":
    main()
