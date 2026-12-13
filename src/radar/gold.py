"""Build the answer key used to measure the extractor.

A stronger model labels a sample of articles from its own written guide. It is given only the
article text: never the extractor's answers, its prompt, or why the article was chosen.
A person then checks a random ten.
"""

import html
import json
import random
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from typing import Literal

import anthropic
from pydantic import BaseModel

from radar import costs
from radar.config import ROOT

LABEL_MODEL = "claude-opus-5-5"
MAX_TOKENS = 3500  # caps what one label can cost
GUIDE = ROOT / "eval" / "labelling-guide.md"
SAMPLE_FILE = ROOT / "eval" / "sample.json"
GOLD_FILE = ROOT / "eval" / "gold.json"
BATCH_FILE = ROOT / "data" / "gold-batch.txt"  # a paid batch we have not collected yet
AUDIT_FILE = ROOT / "data" / "audit.html"  # holds full article text, so it stays out of git

# How many articles to take from each outcome of the pipeline. Rejected articles are included so
# that misses can be measured.
PLAN = {"kept": 16, "read_nothing_kept": 10, "screened_out": 14}
BEAUTY_SOURCES = {
    "theindustry-beauty",
    "cosmetics-business",
    "premium-beauty-news",
    "moodie-davitt",
    "now-smell-this",
    "black-beauty-hair",
}


class Label(BaseModel):
    brand: str
    talent: str
    type: Literal["ambassador", "campaign", "collaboration", "sponsorship"]
    category: Literal["beauty", "fashion", "watches_jewellery", "sport", "other"]
    evidence: str


class ArticleLabels(BaseModel):
    partnerships: list[Label]
    unsure: bool
    note: str


def choose_sample(db: sqlite3.Connection, seed: int = 2026) -> list[dict]:
    """Pick articles at random within each outcome, half of them beauty where there are enough.

    Articles used while tuning the prompts are left out.
    """
    rows = db.execute(
        """
        SELECT a.id, a.source_id, e.status,
               (SELECT COUNT(*) FROM mentions m
                 WHERE m.article_id = a.id AND m.rejected_because IS NULL) AS kept,
               (SELECT COUNT(*) FROM mentions m WHERE m.article_id = a.id
                 AND m.rejected_because IS NULL AND m.category = 'beauty') AS beauty
          FROM articles a JOIN extractions e ON e.article_id = a.id
         WHERE e.status IN ('done', 'screened_out')
           AND a.id NOT IN (SELECT article_id FROM api_calls WHERE step = 'trial')
         ORDER BY a.id
        """
    ).fetchall()
    groups: dict[str, tuple[list[str], list[str]]] = {name: ([], []) for name in PLAN}
    for row in rows:
        if row["status"] == "screened_out":
            outcome = "screened_out"
        else:
            outcome = "kept" if row["kept"] else "read_nothing_kept"
        is_beauty = row["beauty"] > 0 if row["kept"] else row["source_id"] in BEAUTY_SOURCES
        groups[outcome][0 if is_beauty else 1].append(row["id"])

    rng = random.Random(seed)
    sample = []
    for outcome, wanted in PLAN.items():
        beauty, other = groups[outcome]
        picked = rng.sample(beauty, min(wanted // 2, len(beauty)))
        rest = other if len(other) >= wanted - len(picked) else other + beauty
        rest = [i for i in rest if i not in picked]
        picked += rng.sample(rest, min(wanted - len(picked), len(rest)))
        size = len(beauty) + len(other)
        sample += [{"id": i, "outcome": outcome, "outcome_size": size} for i in picked]
    rng.shuffle(sample)
    return sample


def request_for(article: sqlite3.Row) -> dict:
    """Everything the labeller sees: the guide, the title and the text."""
    schema = anthropic.transform_schema(ArticleLabels)
    body = f"<article>\n{article['title']}\n\n{article['text']}\n</article>"
    return {
        "custom_id": article["id"],
        "params": {
            "model": LABEL_MODEL,
            "max_tokens": MAX_TOKENS,
            "system": GUIDE.read_text(),
            "messages": [{"role": "user", "content": body}],
            "output_config": {
                "effort": "medium",
                "format": {"type": "json_schema", "schema": schema},
            },
        },
    }


def label(
    db: sqlite3.Connection,
    client: anthropic.Anthropic,
    limit: int,
    wait: Callable[[float], None] = time.sleep,
) -> list[str]:
    """Label up to `limit` sampled articles that have no label yet. Returns any problems."""
    sample = json.loads(SAMPLE_FILE.read_text())
    gold = json.loads(GOLD_FILE.read_text()) if GOLD_FILE.exists() else []
    if not BATCH_FILE.exists():
        have = {g["id"] for g in gold}
        ids = [s["id"] for s in sample if s["id"] not in have][:limit]
        if not ids:
            return []
        costs.ensure_budget(db)
        articles = [db.execute("SELECT * FROM articles WHERE id = ?", (i,)).fetchone() for i in ids]
        batch = client.messages.batches.create(requests=[request_for(a) for a in articles])
        BATCH_FILE.write_text(batch.id)  # so a crash never pays twice

    batch_id = BATCH_FILE.read_text().strip()
    while client.messages.batches.retrieve(batch_id).processing_status != "ended":
        wait(15)

    problems = []
    for item in client.messages.batches.results(batch_id):
        if item.result.type != "succeeded":
            problems.append(f"{item.custom_id}: {item.result.type}")
            continue
        message = item.result.message
        costs.log_call(db, "gold", item.custom_id, LABEL_MODEL, message.usage, batch=True)
        if message.stop_reason != "end_turn":
            problems.append(f"{item.custom_id}: stopped: {message.stop_reason}")
            continue
        answer = next(block.text for block in message.content if block.type == "text")
        article = db.execute("SELECT * FROM articles WHERE id = ?", (item.custom_id,)).fetchone()
        gold.append(
            {
                "id": article["id"],
                "title": article["title"],
                "source": article["source_name"],
                "url": article["url"],
                "date": article["published_at"][:10],
                "labelled_by": LABEL_MODEL,
                **ArticleLabels.model_validate_json(answer).model_dump(),
            }
        )
    order = {s["id"]: n for n, s in enumerate(sample)}
    gold.sort(key=lambda g: order[g["id"]])
    GOLD_FILE.write_text(json.dumps(gold, indent=2, ensure_ascii=False) + "\n")
    BATCH_FILE.unlink()
    return problems


def choose_audit(gold: list[dict], size: int = 10, seed: int = 10) -> list[dict]:
    """A plain random pick, so the agreement rate is fair to the whole set."""
    return random.Random(seed).sample(gold, min(size, len(gold)))


def audit_sheet(db: sqlite3.Connection, gold: list[dict]) -> str:
    """One web page: each article's text beside its labels, with boxes for the reviewer."""
    cards = []
    for number, entry in enumerate(choose_audit(gold), 1):
        row = db.execute("SELECT text FROM articles WHERE id = ?", (entry["id"],)).fetchone()
        cards.append(_card(number, entry, row["text"]))
    template = (Path(__file__).parent / "audit.html").read_text()
    return template.replace("<!-- CARDS -->", "\n".join(cards))


def _card(number: int, entry: dict, text: str) -> str:
    e = html.escape
    labels = "".join(
        f"<li><b>{e(p['brand'])} × {e(p['talent'])}</b><br>{e(p['type'])}, {e(p['category'])}"
        f"<blockquote>{e(p['evidence'])}</blockquote></li>"
        for p in entry["partnerships"]
    )
    found = f"<ol>{labels}</ol>" if labels else "<p><b>No partnership in this article.</b></p>"
    if entry["unsure"]:
        found += f"<p class=unsure>The labeller was unsure: {e(entry['note'])}</p>"
    return f"""<section data-id="{e(entry["id"])}">
<h2>{number}. {e(entry["title"])}</h2>
<p>{e(entry["source"])}, dated {e(entry["date"])}.
<a href="{e(entry["url"])}" target="_blank" rel="noreferrer">Open the original</a></p>
<div class=pair><div class=text>{e(text)}</div><div>{found}
<fieldset><legend>Are these labels right?</legend>
<label><input type=radio name=v{number} value=agree> Yes, all of it</label>
<label><input type=radio name=v{number} value=disagree> No, something is wrong or missing</label>
</fieldset>
<fieldset><legend>Is the date right on the original page?</legend>
<label><input type=radio name=d{number} value=yes> Yes</label>
<label><input type=radio name=d{number} value=no> No</label>
<label><input type=radio name=d{number} value=unclear> Can't tell</label></fieldset>
<label>What should change? <textarea rows=3></textarea></label></div></div></section>"""
