from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from radar import costs
from radar.db import connect
from radar.digest import build, find_signals, load_deals
from radar.extract import Extraction, Partnership, extract_pending, rejection

NOW = datetime(2026, 12, 12, tzinfo=UTC)
TEXT = "Maison Éxample names Jane Doe as its new global ambassador."


def claim(**changes) -> Partnership:
    base = dict(
        brand="Maison Éxample",
        talent="Jane Doe",
        talent_kind="person",
        type="ambassador",
        category="beauty",
        stage="new",
        agency=None,
        evidence="names Jane Doe as its new global ambassador",
    )
    return Partnership(**(base | changes))


def add_article(db, n, date="2026-12-10"):
    db.execute(
        "INSERT INTO articles (id, source_id, source_name, url, title, text, published_at)"
        " VALUES (?, 's', ?, ?, 'Title', ?, ?)",
        (f"a{n}", f"Paper {n}", f"https://example.com/{n}", TEXT, f"{date}T00:00:00+00:00"),
    )


def add_mention(db, n, item, date="2026-12-10", rejected=None):
    add_article(db, n, date)
    db.execute(
        "INSERT INTO mentions (article_id, brand, talent, type, category, stage, agency,"
        " evidence, rejected_because) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (f"a{n}", *item.model_dump(exclude={"talent_kind"}).values(), rejected),
    )


def fake_client(*items, stop="end_turn"):
    response = SimpleNamespace(
        usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=100_000),
        stop_reason=stop,
        parsed_output=Extraction(partnerships=list(items)),
    )
    return SimpleNamespace(messages=SimpleNamespace(parse=lambda **_: response))


def test_supported_claim_passes_and_ignores_accents():
    assert rejection(claim(brand="Maison Example"), TEXT) is None


@pytest.mark.parametrize(
    "change",
    [
        {"evidence": "Jane Doe signed"},
        {"evidence": ""},
        {"talent": "Jan"},
        {"brand": "Dior"},
        {"talent_kind": "product"},
        {"talent_kind": "company"},
        {"type": "other"},
        {"evidence": "its new global ambassador"},
    ],
)
def test_unsupported_claims_are_rejected(change):
    assert rejection(claim(**change), TEXT)


def test_rejected_claims_never_reach_the_digest_and_cost_is_logged():
    db = connect(":memory:")
    add_article(db, 1)
    counts = extract_pending(db, fake_client(claim(), claim(brand="Invented")))
    assert (counts["kept"], counts["rejected"]) == (1, 1)
    assert "Invented" not in build(db, NOW)
    assert costs.spent(db) == pytest.approx(0.15)
    assert extract_pending(db, fake_client())["articles"] == 0


def test_cut_off_answer_is_marked_failed_and_retried():
    db = connect(":memory:")
    add_article(db, 1)
    assert extract_pending(db, fake_client(claim(), stop="max_tokens"))["failed"] == 1
    assert extract_pending(db, fake_client(claim()))["kept"] == 1


def test_spending_stops_at_the_budget(monkeypatch):
    db = connect(":memory:")
    add_article(db, 1)
    monkeypatch.setattr(costs, "BUDGET_USD", 0)
    with pytest.raises(costs.BudgetExceeded):
        extract_pending(db, fake_client())


def test_same_news_in_two_papers_becomes_one_line_with_both_links():
    db = connect(":memory:")
    add_mention(db, 1, claim())
    add_mention(db, 2, claim(brand="Maison Example Beauty"))
    text = build(db, NOW)
    assert text.count("×") == 1
    assert "https://example.com/1" in text and "https://example.com/2" in text


def test_signals():
    db = connect(":memory:")
    add_mention(db, 1, claim(agency="Agency Z"))
    add_mention(db, 2, claim(talent="John Roe", agency="Agency Z"))
    add_mention(db, 3, claim(brand="Other House"))
    add_mention(db, 4, claim(brand="Third House", talent="Ann Poe", stage="ending"))
    signals = find_signals(load_deals(db, datetime(2026, 11, 14, tzinfo=UTC), NOW))
    assert len(signals) == 4
    assert all("https://example.com/" in s for s in signals)


def test_old_and_ongoing_partnerships_are_not_listed_as_new():
    db = connect(":memory:")
    add_mention(db, 1, claim(), date="2026-11-20")
    add_mention(db, 2, claim(talent="John Roe", stage="ongoing"))
    assert "No new partnerships" in build(db, NOW)


def test_an_agency_the_article_does_not_name_is_dropped():
    db = connect(":memory:")
    add_article(db, 1)
    extract_pending(db, fake_client(claim(agency="Agency Z")))
    assert db.execute("SELECT agency FROM mentions").fetchone()[0] is None


def test_one_campaign_with_a_large_cast_is_not_a_signal():
    db = connect(":memory:")
    add_mention(db, 1, claim())
    db.execute(
        "INSERT INTO mentions (article_id, brand, talent, type, category, stage, evidence)"
        " SELECT article_id, brand, 'John Roe', type, category, stage, evidence FROM mentions"
    )
    assert find_signals(load_deals(db, datetime(2026, 11, 14, tzinfo=UTC), NOW)) == []
