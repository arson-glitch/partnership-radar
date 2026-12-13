"""Turn feed pages into stored articles, and report honestly on what each source gave us."""

import calendar
import hashlib
import html
import re
import sqlite3
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import feedparser

from radar.apify_fetch import FetchResult
from radar.config import Feed

TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|mc_)")


@dataclass(frozen=True)
class Article:
    id: str
    source_id: str
    source_name: str
    url: str
    title: str
    text: str
    published_at: str


@dataclass(frozen=True)
class SourceReport:
    source_id: str
    status: str  # ok, partial, empty, skipped
    detail: str
    items_in_window: int = 0
    oldest_item: str | None = None


def page_urls(feed: Feed) -> list[str]:
    joiner = "&" if "?" in feed.url else "?"
    older = [f"{feed.url}{joiner}paged={n}" for n in range(2, feed.max_pages + 1)]
    return [feed.url, *older]


def canonical_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url.strip())
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if not TRACKING.match(k)]
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc.lower(), parts.path, urllib.parse.urlencode(query), "")
    )


def plain_text(markup: str) -> str:
    markup = re.sub(r"<(script|style)\b.*?</\1>", " ", markup, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def parse_feed(feed: Feed, xml: str) -> list[Article]:
    articles = []
    for entry in feedparser.parse(xml).entries:
        when = entry.get("published_parsed") or entry.get("updated_parsed")
        if not (when and entry.get("link") and entry.get("title")):
            continue  # an undated or unlinked item can never be a sourced claim
        url = canonical_url(entry.link)
        bodies = [c.get("value", "") for c in entry.get("content", [])] + [entry.get("summary", "")]
        articles.append(
            Article(
                id=hashlib.sha256(url.encode()).hexdigest()[:16],
                source_id=feed.id,
                source_name=feed.name,
                url=url,
                title=plain_text(entry.title),
                text=plain_text(max(bodies, key=len)),
                published_at=datetime.fromtimestamp(calendar.timegm(when), UTC).isoformat(),
            )
        )
    return articles


def missing_pages(feed: Feed, pages: dict[str, str]) -> int:
    """Pages that failed although a later page arrived. Missing pages at the end are normal."""
    arrived = [url in pages for url in page_urls(feed)]
    last = max((i for i, ok in enumerate(arrived) if ok), default=-1)
    return arrived[: last + 1].count(False)


def store(db: sqlite3.Connection, articles: list[Article]) -> int:
    before = db.total_changes
    db.executemany(
        "INSERT OR IGNORE INTO articles (id, source_id, source_name, url, title, text,"
        " published_at) VALUES (:id, :source_id, :source_name, :url, :title, :text, :published_at)",
        [vars(a) for a in articles],
    )
    return db.total_changes - before


def ingest(
    db: sqlite3.Connection,
    feeds: list[Feed],
    since: datetime,
    fetch: Callable[[list[str]], FetchResult],
    robots_check: Callable[[str], tuple[bool, str]],
) -> tuple[list[SourceReport], FetchResult | None]:
    verdicts = {feed.id: robots_check(feed.url) for feed in feeds}
    allowed = [feed for feed in feeds if verdicts[feed.id][0]]
    result = fetch([u for feed in allowed for u in page_urls(feed)]) if allowed else None

    reports = []
    for feed in feeds:
        ok, reason = verdicts[feed.id]
        if not ok:
            reports.append(SourceReport(feed.id, "skipped", reason))
            continue
        items = {
            a.id: a
            for url in page_urls(feed)
            if url in result.pages
            for a in parse_feed(feed, result.pages[url])
        }
        if not items:
            reports.append(SourceReport(feed.id, "empty", "no readable items came back"))
            continue
        oldest = min(a.published_at for a in items.values())
        window = [a for a in items.values() if a.published_at >= since.isoformat()]
        new = store(db, window)
        reached = oldest <= since.isoformat()
        gaps = missing_pages(feed, result.pages)
        notes = [f"{new} new"]
        if not reached:
            notes.append(f"feed only reaches back to {oldest[:10]}")
        if gaps:
            notes.append(f"{gaps} page(s) failed in the middle; run again to fill the gap")
        detail = "; ".join(notes)
        status = "ok" if reached and not gaps else "partial"
        reports.append(SourceReport(feed.id, status, detail, len(window), oldest))

    db.executemany(
        "INSERT INTO ingest_runs (source_id, status, detail, items_in_window, oldest_item,"
        " apify_run_id) VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                r.source_id,
                r.status,
                r.detail,
                r.items_in_window,
                r.oldest_item,
                result.run_id if result else None,
            )
            for r in reports
        ],
    )
    db.commit()
    return reports, result
