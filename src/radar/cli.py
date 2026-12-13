"""Command line: check-sources, ingest, extract, digest, publish, gold, evaluate."""

import argparse
import json
from datetime import UTC, datetime, timedelta

import anthropic
from notion_client import APIResponseError, Client

from radar import apify_fetch, config, costs, db, digest, evaluate, extract, gold, notion, robots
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


def run_extract(args: argparse.Namespace) -> None:
    conn = db.connect(config.DB_FILE)
    client = anthropic.Anthropic(api_key=config.secret("ANTHROPIC_API_KEY"))
    print(extract.extract_pending(conn, client, args.max_usd))
    print(f"Claude spend so far: ${costs.spent(conn):.4f}")


def run_digest(args: argparse.Namespace) -> None:
    conn = db.connect(config.DB_FILE)
    print(digest.build(conn, datetime.now(UTC), days=args.days))


def run_publish(args: argparse.Namespace) -> None:
    client = Client(auth=config.secret("NOTION_TOKEN"))
    parent = config.secret("NOTION_PARENT_PAGE_ID")
    result = notion.publish(
        db.connect(config.DB_FILE), client, parent, datetime.now(UTC), args.days
    )
    print(f"Partnerships: {result['partnerships']}\nDigest {result['digest']}")


def run_gold(args: argparse.Namespace) -> None:
    conn = db.connect(config.DB_FILE)
    if args.action == "sample":
        if gold.SAMPLE_FILE.exists():
            raise SystemExit(f"{gold.SAMPLE_FILE} already exists; delete it to choose again")
        gold.SAMPLE_FILE.write_text(json.dumps(gold.choose_sample(conn), indent=2) + "\n")
    elif args.action == "label":
        client = anthropic.Anthropic(api_key=config.secret("ANTHROPIC_API_KEY"))
        print("Problems:", gold.label(conn, client, args.limit) or "none")
        print(f"Claude spend so far: ${costs.spent(conn):.4f}")
    else:
        sheet = gold.audit_sheet(conn, json.loads(gold.GOLD_FILE.read_text()))
        gold.AUDIT_FILE.write_text(sheet)
        print(f"Open {gold.AUDIT_FILE}")


def run_evaluate(args: argparse.Namespace) -> None:
    if args.refresh:
        ids = [g["id"] for g in json.loads(gold.GOLD_FILE.read_text())]
        found = evaluate.export_predictions(db.connect(config.DB_FILE), ids)
        evaluate.PREDICTIONS_FILE.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n")
    print(evaluate.results_table())


def main() -> None:
    parser = argparse.ArgumentParser(prog="radar", description=__doc__)
    commands = parser.add_subparsers(required=True)
    commands.add_parser("check-sources", help="check every source's robots.txt").set_defaults(
        run=check_sources
    )
    ingest_parser = commands.add_parser("ingest", help="collect recent articles through Apify")
    ingest_parser.add_argument("--days", type=int, default=7)
    ingest_parser.set_defaults(run=run_ingest)
    extract_parser = commands.add_parser("extract", help="read new articles with Claude")
    extract_parser.add_argument("--max-usd", type=float, default=1.0, help="stop this run here")
    extract_parser.set_defaults(run=run_extract)
    digest_parser = commands.add_parser("digest", help="print the digest as Markdown")
    digest_parser.add_argument("--days", type=int, default=7)
    digest_parser.set_defaults(run=run_digest)
    publish_parser = commands.add_parser("publish", help="put results and a draft digest in Notion")
    publish_parser.add_argument("--days", type=int, default=7)
    publish_parser.set_defaults(run=run_publish)
    gold_parser = commands.add_parser("gold", help="build the answer key for the evaluation")
    gold_parser.add_argument("action", choices=["sample", "label", "audit"])
    gold_parser.add_argument("--limit", type=int, default=20, help="articles to label this time")
    gold_parser.set_defaults(run=run_gold)
    evaluate_parser = commands.add_parser("evaluate", help="score the extractor")
    evaluate_parser.add_argument(
        "--refresh",
        action="store_true",
        help="first copy the extractor's answers from the database",
    )
    evaluate_parser.set_defaults(run=run_evaluate)
    args = parser.parse_args()
    try:
        args.run(args)
    except (apify_fetch.ApifyError, costs.BudgetExceeded, APIResponseError) as error:
        raise SystemExit(str(error)) from error
