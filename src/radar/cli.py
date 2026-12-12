"""Command line: `radar check-sources` and `radar ingest --days 28`."""

import argparse
from datetime import UTC, datetime, timedelta

from radar import apify_fetch, config, db, robots
from radar.ingest import ingest


def check_sources(_: argparse.Namespace) -> None:
    for feed in config.load_feeds():
        ok, reason = robots.check(feed.url)
        print(f"{'OK  ' if ok else 'SKIP'} {feed.name}: {reason}")


def run_ingest(args: argparse.Namespace) -> None:
    token = config.secret("APIFY_TOKEN")
    since = datetime.now(UTC) - timedelta(days=args.days)
    reports, result = ingest(
        db.connect(config.DB_FILE),
        config.load_feeds(),
        since,
        fetch=lambda urls: apify_fetch.fetch(urls, token),
        robots_check=robots.check,
    )
    for r in reports:
        print(f"{r.status:8} {r.source_id:22} {r.items_in_window:4} articles  {r.detail}")
    if result:
        cost = "unknown" if result.cost_usd is None else f"${result.cost_usd:.4f}"
        print(f"Apify run {result.run_id}, cost {cost}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="radar", description=__doc__)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("check-sources", help="check every source's robots.txt").set_defaults(
        run=check_sources
    )
    ingest_parser = commands.add_parser("ingest", help="collect recent articles through Apify")
    ingest_parser.add_argument("--days", type=int, default=7)
    ingest_parser.set_defaults(run=run_ingest)
    args = parser.parse_args()
    try:
        args.run(args)
    except apify_fetch.ApifyError as error:
        raise SystemExit(str(error)) from error
