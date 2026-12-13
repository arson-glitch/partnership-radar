"""Publish to Notion: a table of partnerships, and each digest as a draft for a person to approve.

SQLite stays the source of truth. Publishing adds rows, and refreshes only the stage and the
sources of rows already there, so a person's corrections and review decisions are never overwritten.
"""

import re
import sqlite3
from datetime import UTC, datetime

from notion_client import Client

from radar import digest
from radar.digest import CATEGORIES, Deal

PARTNERSHIPS = "Partnerships"
DIGESTS = "Weekly digests"
ABOUT = (
    "An independent prototype. Everything here comes from public press and links to its source. "
    "Digests start as drafts, and nothing is sent to anyone. Mark a partnership as Wrong and it "
    "is left out of later digests."
)


def _choices(*names: str) -> dict:
    return {"select": {"options": [{"name": n} for n in names]}}


PARTNERSHIP_COLUMNS = {
    "Partnership": {"title": {}},
    "Brand": {"rich_text": {}},
    "Talent": {"rich_text": {}},
    "Category": _choices(*CATEGORIES.values()),
    "Type": _choices("Ambassador", "Campaign", "Collaboration", "Sponsorship"),
    "Stage": _choices("New", "Ongoing", "Ending"),
    "First reported": {"date": {}},
    "Evidence": {"rich_text": {}},
    "Sources": {"rich_text": {}},
    "Review": _choices("To review", "Confirmed", "Wrong"),
}
DIGEST_COLUMNS = {
    "Digest": {"title": {}},
    "Week ending": {"date": {}},
    "Status": _choices("Draft", "Approved"),
}


def text(content: str, link: str | None = None, bold: bool = False) -> dict:
    piece = {"type": "text", "text": {"content": content[:2000]}, "annotations": {"bold": bold}}
    if link:
        piece["text"]["link"] = {"url": link}
    return piece


def inline(markdown: str) -> list[dict]:
    """Turn the digest's bold text and links into Notion text."""
    pieces = []
    for bold, name, url, plain in re.findall(
        r"\*\*(.+?)\*\*|\[([^\]]+)\]\(<([^>]+)>\)|((?:(?!\*\*|\[[^\]]+\]\(<).)+)", markdown
    ):
        pieces.append(text(bold, bold=True) if bold else text(name or plain, link=url or None))
    return pieces


def blocks(markdown: str) -> list[dict]:
    """Turn the digest into Notion blocks. The first heading is skipped: it is the page title."""
    kinds = {"## ": "heading_2", "### ": "heading_3", "- ": "bulleted_list_item"}
    result = []
    for line in markdown.splitlines():
        if not line or line.startswith("# "):
            continue
        mark = next((m for m in kinds if line.startswith(m)), "")
        kind = kinds.get(mark, "paragraph")
        result.append({"type": kind, kind: {"rich_text": inline(line.removeprefix(mark))}})
    return result


def find_or_create(notion: Client, parent: str, title: str, columns: dict) -> str:
    """Return the table's data source id, creating the table the first time."""
    cursor = {}
    while True:
        page = notion.blocks.children.list(parent, **cursor)
        for block in page["results"]:
            if block["type"] == "child_database" and block["child_database"]["title"] == title:
                return notion.databases.retrieve(block["id"])["data_sources"][0]["id"]
        if not page["has_more"]:
            break
        cursor = {"start_cursor": page["next_cursor"]}
    created = notion.databases.create(
        parent={"type": "page_id", "page_id": parent},
        title=[text(title)],
        initial_data_source={"properties": columns},
    )
    return created["data_sources"][0]["id"]


def rows(notion: Client, source: str) -> list[dict]:
    found, cursor = [], {}
    while True:
        page = notion.data_sources.query(source, **cursor)
        found += page["results"]
        if not page["has_more"]:
            return found
        cursor = {"start_cursor": page["next_cursor"]}


def plain(row: dict, column: str) -> str:
    value = row["properties"][column]
    return "".join(t["plain_text"] for t in value[value["type"]])


def review(row: dict) -> str:
    return (row["properties"]["Review"]["select"] or {}).get("name", "")


def row_title(deal: Deal) -> str:
    return f"{deal.brand} × {deal.talent}" + (" (ending)" if deal.stage == "ending" else "")


def source_links(deal: Deal) -> list[dict]:
    pieces = []
    for url, name in list(deal.sources.items())[:50]:  # Notion allows 100 pieces of text
        pieces += [text(name, link=url), text(", ")]
    return pieces[:-1]


def publish_partnerships(notion: Client, source: str, deals: list[Deal]) -> dict[str, int]:
    existing = {plain(r, "Partnership"): r for r in rows(notion, source)}
    counts = {"added": 0, "updated": 0, "unchanged": 0}
    for deal in deals:
        stage = {"select": {"name": deal.stage.capitalize()}}
        links = {"rich_text": source_links(deal)}
        row = existing.get(row_title(deal))
        if row is None:
            notion.pages.create(
                parent={"type": "data_source_id", "data_source_id": source},
                properties={
                    "Partnership": {"title": [text(row_title(deal))]},
                    "Brand": {"rich_text": [text(deal.brand)]},
                    "Talent": {"rich_text": [text(deal.talent)]},
                    "Category": {"select": {"name": CATEGORIES[deal.category]}},
                    "Type": {"select": {"name": deal.type.capitalize()}},
                    "Stage": stage,
                    "First reported": {"date": {"start": deal.date}},
                    "Evidence": {"rich_text": [text(deal.evidence)]},
                    "Sources": links,
                    "Review": {"select": {"name": "To review"}},
                },
            )
            counts["added"] += 1
        elif plain(row, "Sources") != "".join(p["text"]["content"] for p in links["rich_text"]):
            notion.pages.update(row["id"], properties={"Stage": stage, "Sources": links})
            counts["updated"] += 1
        else:
            counts["unchanged"] += 1
    return counts


def publish_digest(notion: Client, source: str, markdown: str, week_ending: str) -> str:
    """Create the digest as a Draft. A digest already there is left alone, whatever its status."""
    title = markdown.splitlines()[0].removeprefix("# ")
    for row in rows(notion, source):
        if plain(row, "Digest") == title:
            return f"already there, left unchanged: {row['url']}"
    content = blocks(markdown)
    page = notion.pages.create(
        parent={"type": "data_source_id", "data_source_id": source},
        properties={
            "Digest": {"title": [text(title)]},
            "Week ending": {"date": {"start": week_ending}},
            "Status": {"select": {"name": "Draft"}},
        },
        children=content[:100],
    )
    for start in range(100, len(content), 100):
        notion.blocks.children.append(page["id"], children=content[start : start + 100])
    return f"created as a draft: {page['url']}"


def publish(db: sqlite3.Connection, notion: Client, parent: str, now: datetime, days: int) -> dict:
    on_page = notion.blocks.children.list(parent)["results"]
    if not any(block["type"] == "child_database" for block in on_page):  # first time here
        notion.blocks.children.append(parent, children=blocks(ABOUT))
    partnerships = find_or_create(notion, parent, PARTNERSHIPS, PARTNERSHIP_COLUMNS)
    digests = find_or_create(notion, parent, DIGESTS, DIGEST_COLUMNS)
    deals = digest.load_deals(db, datetime(2000, 1, 1, tzinfo=UTC), now)
    counts = publish_partnerships(notion, partnerships, deals)
    wrong = [
        (plain(r, "Brand"), plain(r, "Talent"))
        for r in rows(notion, partnerships)
        if review(r) == "Wrong"
    ]
    markdown = digest.build(db, now, days, wrong)
    return {
        "partnerships": counts,
        "digest": publish_digest(notion, digests, markdown, f"{now:%Y-%m-%d}"),
    }
