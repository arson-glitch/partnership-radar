from datetime import UTC, datetime

from radar.apify_fetch import FetchResult, build_input
from radar.config import Feed, load_feeds
from radar.db import connect
from radar.ingest import canonical_url, ingest, page_urls, parse_feed

FEED = Feed("demo", "Demo Press", "https://example.com/feed/", max_pages=2)
SINCE = datetime(2026, 11, 14, tzinfo=UTC)


def rss(*items: str) -> str:
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{"".join(items)}</channel></rss>'


def item(slug: str, date: str, title: str = "Maison Example names Jane Doe ambassador") -> str:
    return (
        f"<item><title>{title}</title><link>https://example.com/{slug}/?utm_source=rss</link>"
        f"<pubDate>{date}</pubDate>"
        "<description>&lt;p&gt;A &amp;amp; B&lt;/p&gt;</description></item>"
    )


NEW = item("new", "Mon, 30 Nov 2026 10:00:00 +0200")
OLD = item("old", "Sun, 01 Nov 2026 10:00:00 +0000")


def run(db, pages, allowed=(True, "allowed"), feeds=(FEED,)):
    asked = []

    def fetch(urls):
        asked.extend(urls)
        return FetchResult(pages=pages, run_id="run1", cost_usd=0.01)

    reports, _ = ingest(db, list(feeds), SINCE, fetch, lambda _: allowed)
    return reports, asked


def test_parse_keeps_link_date_and_clean_text():
    (article,) = parse_feed(FEED, rss(NEW))
    assert article.url == "https://example.com/new/"
    assert article.published_at == "2026-11-30T08:00:00+00:00"
    assert article.text == "A & B"


def test_undated_items_are_dropped():
    assert parse_feed(FEED, rss("<item><title>x</title><link>https://e.com/x</link></item>")) == []


def test_only_articles_in_the_window_are_stored_once():
    db = connect(":memory:")
    pages = {FEED.url: rss(NEW), f"{FEED.url}?paged=2": rss(NEW, OLD)}
    (report,), _ = run(db, pages)
    assert (report.status, report.items_in_window) == ("ok", 1)
    run(db, pages)
    assert db.execute("SELECT COUNT(*) FROM articles").fetchone()[0] == 1


def test_a_feed_that_stops_short_is_reported_as_partial():
    (report,), _ = run(connect(":memory:"), {FEED.url: rss(NEW)})
    assert report.status == "partial"
    assert "2026-11-30" in report.detail


def test_a_dead_feed_is_reported_not_hidden():
    db = connect(":memory:")
    (report,), _ = run(db, {})
    assert report.status == "empty"
    assert db.execute("SELECT status FROM ingest_runs").fetchone()[0] == "empty"


def test_blocked_sources_are_never_sent_to_apify():
    (report,), asked = run(connect(":memory:"), {}, allowed=(False, "robots.txt disallows"))
    assert report.status == "skipped"
    assert asked == []


def test_apify_is_told_to_respect_robots_and_not_rotate_addresses():
    settings = build_input(["https://example.com/feed/"])
    assert settings["respectRobotsTxtFile"] is True
    assert settings["proxyRotation"] == "UNTIL_FAILURE"


def test_helpers():
    assert page_urls(Feed("a", "A", "https://e.com/r?x=1", 2))[1] == "https://e.com/r?x=1&paged=2"
    assert canonical_url("https://E.com/a?utm_medium=x&id=2#top") == "https://e.com/a?id=2"


def test_real_source_list_loads():
    assert len(load_feeds()) >= 10


def test_a_page_that_fails_in_the_middle_is_reported():
    feed = Feed("demo", "Demo Press", FEED.url, max_pages=3)
    pages = {FEED.url: rss(NEW), f"{FEED.url}?paged=3": rss(OLD)}
    (report,), _ = run(connect(":memory:"), pages, feeds=(feed,))
    assert report.status == "partial"
    assert "1 page(s) failed" in report.detail
