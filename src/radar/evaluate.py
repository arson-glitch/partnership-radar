"""Score the extractor against the checked answer key. Needs only the files in eval/."""

import json
import math
import sqlite3
from collections.abc import Callable

from radar.config import ROOT
from radar.digest import same_brand, same_person

EVAL = ROOT / "eval"
PREDICTIONS_FILE = EVAL / "predictions.json"


def export_predictions(db: sqlite3.Connection, article_ids: list[str]) -> dict[str, list[dict]]:
    """What the extractor kept for each article in the answer key."""
    return {
        i: [
            dict(row)
            for row in db.execute(
                "SELECT brand, talent, type, category FROM mentions"
                " WHERE article_id = ? AND rejected_because IS NULL ORDER BY id",
                (i,),
            )
        ]
        for i in article_ids
    }


def pair_up(gold: list[dict], found: list[dict]) -> list[tuple[dict | None, dict | None]]:
    """Match each gold partnership to at most one found partnership.

    Best matches go first: same names and type, then same names, then same person only, then
    same brand only. Those last two count as misses, but show which field went wrong.
    """

    def names(g, f):
        return same_brand(g["brand"], f["brand"]) and same_person(g["talent"], f["talent"])

    rules: list[Callable[[dict, dict], bool]] = [
        lambda g, f: names(g, f) and g["type"] == f["type"],
        names,
        lambda g, f: same_person(g["talent"], f["talent"]),
        lambda g, f: same_brand(g["brand"], f["brand"]),
    ]
    gold, found, pairs = list(gold), list(found), []
    for rule in rules:
        for g in list(gold):
            match = next((f for f in found if rule(g, f)), None)
            if match is not None:
                pairs.append((g, match))
                gold.remove(g)
                found.remove(match)
    return pairs + [(g, None) for g in gold] + [(None, f) for f in found]


def interval(hits: int, total: int) -> tuple[float, float]:
    """95% Wilson interval: the range the true rate plausibly lies in, given so few examples."""
    if not total:
        return 0.0, 1.0
    z, p = 1.96, hits / total
    middle = (p + z * z / (2 * total)) / (1 + z * z / total)
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total**2)) / (1 + z * z / total)
    return max(0.0, middle - spread), min(1.0, middle + spread)


def score(gold: list[dict], predictions: dict[str, list[dict]]) -> dict:
    pairs = [
        (entry, g, f)
        for entry in gold
        for g, f in pair_up(entry["partnerships"], predictions[entry["id"]])
    ]
    aligned = [(g, f) for _, g, f in pairs if g and f]
    fields = {
        "brand": [same_brand(g["brand"], f["brand"]) for g, f in aligned],
        "talent": [same_person(g["talent"], f["talent"]) for g, f in aligned],
    }
    right = [pair for pair, b, t in zip(aligned, *fields.values(), strict=True) if b and t]
    for name in ("type", "category"):
        fields[name] = [g[name] == f[name] for g, f in right]
    matched = {id(g) for g, _ in right}
    gold_total = sum(g is not None for _, g, _ in pairs)
    found_total = sum(f is not None for _, _, f in pairs)
    return {
        "precision": (len(right), found_total),
        "recall": (len(right), gold_total),
        "fields": {name: (sum(ok), len(ok)) for name, ok in fields.items()},
        "missed": [(e, g) for e, g, _ in pairs if g and id(g) not in matched],
        "wrong_fields": [
            (g, f, name) for g, f in right for name in ("type", "category") if g[name] != f[name]
        ],
        "false": [(e, f) for e, g, f in pairs if f and (g is None or id(g) not in matched)],
        "articles": {
            (bool(e["partnerships"]), bool(predictions[e["id"]])): sum(
                (bool(x["partnerships"]), bool(predictions[x["id"]]))
                == (bool(e["partnerships"]), bool(predictions[e["id"]]))
                for x in gold
            )
            for e in gold
        },
    }


def _line(name: str, hits: int, total: int) -> str:
    low, high = interval(hits, total)
    return f"| {name} | {hits} of {total} | {hits / total:.0%} | {low:.0%} to {high:.0%} |"


def results_table() -> str:
    """The numbers as Markdown. A test checks that REPORT.md quotes them unchanged."""
    gold = json.loads((EVAL / "gold.json").read_text())
    audit = json.loads((EVAL / "audit.json").read_text())["checks"]
    s = score(gold, json.loads(PREDICTIONS_FILE.read_text()))
    agreed = sum(c["labels"] == "agree" for c in audit)
    dates = sum(c["date"] == "yes" for c in audit)
    rows = [
        "| Measure | Count | Score | Likely range (95%) |",
        "| --- | --- | --- | --- |",
        _line("Precision: kept partnerships that are right", *s["precision"]),
        _line("Recall: real partnerships that were found", *s["recall"]),
        *(_line(f"{name.capitalize()} correct", *v) for name, v in s["fields"].items()),
        _line("Date confirmed by the human check", dates, len(audit)),
        _line("Labels the human check agreed with", agreed, len(audit)),
    ]
    return "\n".join(rows)
