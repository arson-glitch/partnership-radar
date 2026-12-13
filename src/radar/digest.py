"""Merge repeated coverage, find prospecting signals, and write the digest.

No model writes any of this text, so nothing can be invented at this stage.
"""

import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from rapidfuzz import fuzz

from radar.extract import normalise

CATEGORIES = {
    "beauty": "Beauty",
    "fashion": "Fashion",
    "watches_jewellery": "Watches and jewellery",
    "sport": "Sport",
    "other": "Other",
}
SIGNAL_DAYS = 28


@dataclass
class Deal:
    brand: str
    talent: str
    type: str
    category: str
    stage: str
    evidence: str
    date: str  # date of the earliest article, not necessarily the signing date
    agencies: set[str] = field(default_factory=set)
    sources: dict[str, str] = field(default_factory=dict)  # link -> publisher


def same_brand(a: str, b: str) -> bool:
    """True for 'Dior' and 'Dior Beauty', or 'Saint Laurent' and 'Yves Saint Laurent'."""
    return fuzz.token_set_ratio(normalise(a), normalise(b)) >= 92


def same_person(a: str, b: str) -> bool:
    """Strict on purpose: joining two people called James would invent a claim.

    Small spelling differences match. A shorter name matches a longer one only if it has at
    least two words, so 'Joan Collins' matches 'Dame Joan Collins' but 'James' never matches
    'James Norton'.
    """
    a, b = normalise(a), normalise(b)
    if fuzz.ratio(a, b) >= 94:
        return True
    words_a, words_b = set(a.split()), set(b.split())
    return min(len(words_a), len(words_b)) >= 2 and (words_a <= words_b or words_b <= words_a)


def load_deals(db: sqlite3.Connection, start: datetime, end: datetime) -> list[Deal]:
    rows = db.execute(
        "SELECT m.*, a.url, a.source_name, a.published_at FROM mentions m"
        " JOIN articles a ON a.id = m.article_id WHERE m.rejected_because IS NULL"
        " AND a.published_at >= ? AND a.published_at <= ? ORDER BY a.published_at, m.id",
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    deals: list[Deal] = []
    for row in rows:
        ending = row["stage"] == "ending"
        deal = next(
            (
                d
                for d in deals
                if (d.stage == "ending") == ending
                and same_brand(d.brand, row["brand"])
                and same_person(d.talent, row["talent"])
            ),
            None,
        )
        if deal is None:
            deal = Deal(
                *(row[k] for k in ("brand", "talent", "type", "category", "stage", "evidence")),
                date=row["published_at"][:10],
            )
            deals.append(deal)
        elif row["stage"] == "new":
            deal.stage = "new"
        deal.sources[row["url"]] = row["source_name"]
        if row["agency"]:
            deal.agencies.add(row["agency"])
    return deals


def links(deals: list[Deal]) -> str:
    sources = {url: name for deal in deals for url, name in deal.sources.items()}
    return ", ".join(f"[{name}](<{url}>)" for url, name in sources.items())


def find_signals(deals: list[Deal]) -> list[str]:
    signals = [
        f"**{d.brand} and {d.talent}** may be parting ways, which could leave an opening on "
        f"both sides. {links([d])}"
        for d in deals
        if d.stage == "ending"
    ]
    active = [d for d in deals if d.stage != "ending"]
    launches = [d for d in active if d.stage == "new"]
    for group in clusters([(d.brand, d) for d in launches], same_brand):
        names = ", ".join(d.talent for _, d in group)
        signals.append(
            f"**{group[0][0]}** is investing in talent: new partnerships with {names} in "
            f"{SIGNAL_DAYS} days. {links([d for _, d in group])}"
        )
    for group in clusters([(d.talent, d) for d in active], same_person):
        names = ", ".join(d.brand for _, d in group)
        signals.append(
            f"**{group[0][0]}** is in demand: linked to {names} in the press in {SIGNAL_DAYS} "
            f"days. {links([d for _, d in group])}"
        )
    by_agency = [(agency, d) for d in active for agency in sorted(d.agencies)]
    for group in clusters(by_agency, same_brand):
        signals.append(
            f"**{group[0][0]}** is credited on several partnerships in {SIGNAL_DAYS} days. "
            f"{links([d for _, d in group])}"
        )
    return signals


def clusters(
    named: list[tuple[str, Deal]], same: Callable[[str, str], bool]
) -> list[list[tuple[str, Deal]]]:
    """Group deals by name, keeping only groups that cover two or more separate stories."""
    groups: list[list[tuple[str, Deal]]] = []
    for name, deal in named:
        home = next((g for g in groups if same(g[0][0], name)), None)
        if home is None:
            groups.append([(name, deal)])
        else:
            home.append((name, deal))
    return [g for g in groups if separate_stories([d for _, d in g]) > 1]


def separate_stories(deals: list[Deal]) -> int:
    """Deals that share an article are one story: a campaign with a large cast is one event."""
    stories: list[set[str]] = []
    for deal in deals:
        links_here = set(deal.sources)
        for story in [s for s in stories if s & links_here]:
            links_here |= story
            stories.remove(story)
        stories.append(links_here)
    return len(stories)


def build(
    db: sqlite3.Connection,
    now: datetime,
    days: int = 7,
    wrong: Sequence[tuple[str, str]] = (),
) -> str:
    """Write the digest, leaving out any (brand, talent) a person has marked as wrong."""

    def deals_since(days_back: int) -> list[Deal]:
        return [
            d
            for d in load_deals(db, now - timedelta(days=days_back), now)
            if not any(same_brand(d.brand, b) and same_person(d.talent, t) for b, t in wrong)
        ]

    week = [d for d in deals_since(days) if d.stage == "new"]
    signals = find_signals(deals_since(SIGNAL_DAYS))
    out = [
        f"# Partnership Radar: {days} days to {now:%d %B %Y}",
        "**Draft for human review.** Dates are when the press reported it.",
        "## Who's working with whom",
    ]
    for key, label in CATEGORIES.items():
        group = [d for d in week if d.category == key]
        if group:
            out.append(f"### {label}")
            out.append(
                "\n".join(
                    f"- **{d.brand} × {d.talent}** ({d.type}), {d.date}. {links([d])}"
                    for d in group
                )
            )
    if not week:
        out.append("No new partnerships were found in this period.")
    out.append("## Prospecting signals")
    out.append("\n".join(f"- {s}" for s in signals) or "No signals in this period.")
    return "\n\n".join(out) + "\n"
