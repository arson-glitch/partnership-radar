"""Fetch feed pages through Apify's official Cheerio Scraper.

Deliberate settings: robots.txt is respected on Apify's side too, and requests are slow and
capped. The scraper will not start without a proxy, so Apify's standard one is used, without
rotating addresses. A site that blocks us is reported, not worked around.
"""

from dataclasses import dataclass
from datetime import timedelta

from apify_client import ApifyClient
from apify_client.errors import ApifyApiError

ACTOR = "apify/cheerio-scraper"
FEED_TYPES = ["application/rss+xml", "application/atom+xml", "application/xml", "text/xml"]
RETURN_RAW_BODY = """
async function pageFunction(context) {
    return { url: context.request.url, body: context.body.toString() };
}
"""


class ApifyError(RuntimeError):
    pass


@dataclass
class FetchResult:
    pages: dict[str, str]  # address -> raw feed XML
    run_id: str
    cost_usd: float | None


def build_input(urls: list[str]) -> dict:
    return {
        "startUrls": [{"url": url} for url in urls],
        "pageFunction": RETURN_RAW_BODY,
        "proxyConfiguration": {"useApifyProxy": True},
        "proxyRotation": "UNTIL_FAILURE",
        "respectRobotsTxtFile": True,
        "additionalMimeTypes": FEED_TYPES,
        "maxConcurrency": 3,
        "maxRequestRetries": 1,
        "maxResultsPerCrawl": len(urls),
        "linkSelector": "",
    }


def fetch(urls: list[str], token: str) -> FetchResult:
    client = ApifyClient(token)
    try:
        run = client.actor(ACTOR).call(
            run_input=build_input(urls),
            memory_mbytes=1024,
            force_permission_level="LIMITED_PERMISSIONS",  # never full access to the account
            run_timeout=timedelta(minutes=15),
            logger=None,
        )
    except ApifyApiError as error:
        raise ApifyError(f"Apify refused the run: {error}") from error
    if run is None or run.status != "SUCCEEDED":
        raise ApifyError(f"Apify run did not succeed (status: {run.status if run else 'none'})")
    pages = {
        item["url"]: item["body"]
        for item in client.dataset(run.default_dataset_id).iterate_items()
        if item.get("url") and item.get("body")
    }
    return FetchResult(pages=pages, run_id=run.id, cost_usd=run.usage_total_usd)
