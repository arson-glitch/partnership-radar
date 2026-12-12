"""The gate every source passes before each run. It fails closed.

Stricter than robots.txt requires: a site is skipped if it blocks us, if it bars AI crawlers
(the text is later read by an AI model), or if its rules cannot be read.
"""

import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from urllib.robotparser import RobotFileParser

USER_AGENT = "PartnershipRadar/0.1 (independent research prototype)"
AI_CRAWLERS = ("ClaudeBot", "anthropic-ai", "Claude-Web", "GPTBot", "CCBot", "Google-Extended")


def fetch_robots(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    request = urllib.request.Request(
        f"{parts.scheme}://{parts.netloc}/robots.txt", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8", "replace")


def check(url: str, fetch: Callable[[str], str] = fetch_robots) -> tuple[bool, str]:
    """Return (allowed, reason)."""
    try:
        text = fetch(url)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        return False, f"robots.txt could not be read ({getattr(error, 'code', None) or error})"
    if "<html" in text[:500].lower():
        return False, "robots.txt could not be read (got a web page instead)"
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    if not parser.can_fetch("PartnershipRadar", url):
        return False, "robots.txt disallows this address"
    barred = [bot for bot in AI_CRAWLERS if not parser.can_fetch(bot, url)]
    if barred:
        return False, f"robots.txt bars AI crawlers ({', '.join(barred)})"
    return True, "allowed"
