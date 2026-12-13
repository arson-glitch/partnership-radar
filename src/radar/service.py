"""The radar's steps as web addresses, so that n8n can run them on a schedule.

It has no login, so it must only be reachable from n8n. compose.yaml keeps it off the network.
"""

from datetime import UTC, datetime, timedelta
from threading import Lock

import anthropic
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from notion_client import APIResponseError, Client

from radar import apify_fetch, config, costs, db, extract, notion, robots
from radar.ingest import ingest

app = FastAPI(title="Partnership Radar", docs_url=None, redoc_url=None)
_busy = Lock()


def one_at_a_time():
    """Refuse a second step while one is running, so no article is paid for twice."""
    if not _busy.acquire(blocking=False):
        raise HTTPException(409, "Another step is still running")
    try:
        yield
    finally:
        _busy.release()


def key(name: str) -> str:
    try:
        return config.secret(name)
    except SystemExit as error:
        raise HTTPException(500, str(error)) from error


@app.exception_handler(apify_fetch.ApifyError)
@app.exception_handler(costs.BudgetExceeded)
@app.exception_handler(anthropic.APIError)
@app.exception_handler(APIResponseError)
def step_failed(_: Request, error: Exception) -> JSONResponse:
    """Answer with a failure, so the n8n run turns red and shows the reason."""
    return JSONResponse({"detail": f"{type(error).__name__}: {error}"}, status_code=502)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/ingest", dependencies=[Depends(one_at_a_time)])
def run_ingest(days: int = 14) -> dict:
    token = key("APIFY_TOKEN")
    reports, result = ingest(
        db.connect(config.DB_FILE),
        config.load_feeds(),
        datetime.now(UTC) - timedelta(days=days),
        fetch=lambda urls: apify_fetch.fetch(urls, token),
        robots_check=robots.check,
    )
    working = [r for r in reports if r.status in ("ok", "partial")]
    return {
        "sources": len(reports),
        "sources_working": len(working),
        "share_working": round(len(working) / len(reports), 2) if reports else 0,
        "problems": [f"{r.source_id}: {r.status}, {r.detail}" for r in reports if r.status != "ok"],
        "apify_cost_usd": result.cost_usd if result else None,
    }


@app.post("/extract", dependencies=[Depends(one_at_a_time)])
def run_extract(max_usd: float = 1.0) -> dict:
    conn = db.connect(config.DB_FILE)
    before = costs.spent(conn)
    client = anthropic.Anthropic(api_key=key("ANTHROPIC_API_KEY"))
    counts = extract.extract_pending(conn, client, max_usd)
    return {**counts, "claude_cost_usd": round(costs.spent(conn) - before, 4)}


@app.post("/publish", dependencies=[Depends(one_at_a_time)])
def run_publish(days: int = 7) -> dict:
    client = Client(auth=key("NOTION_TOKEN"))
    parent = key("NOTION_PARENT_PAGE_ID")
    return notion.publish(db.connect(config.DB_FILE), client, parent, datetime.now(UTC), days)
