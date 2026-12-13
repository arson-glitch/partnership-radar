import json
from types import SimpleNamespace

import pytest

from radar import gold
from radar.db import connect


@pytest.fixture
def db():
    conn = connect(":memory:")
    for n in range(60):
        status = "screened_out" if n % 3 == 0 else "done"
        conn.execute(
            "INSERT INTO articles (id, source_id, source_name, url, title, text, published_at)"
            " VALUES (?, 'demo', 'Demo', ?, ?, '<b>Body</b>', '2026-12-01T00:00:00')",
            (f"a{n}", f"https://example.com/{n}", f"Title {n}"),
        )
        conn.execute("INSERT INTO extractions VALUES (?, ?, 'EXTRACTOR DETAIL')", (f"a{n}", status))
        if n % 3 == 1:
            conn.execute(
                "INSERT INTO mentions (article_id, brand, talent, type, category, stage, evidence)"
                " VALUES (?, 'SECRET BRAND', 'SECRET TALENT', 'campaign', 'beauty', 'new', 'x')",
                (f"a{n}",),
            )
    return conn


def test_sample_covers_every_outcome_and_skips_tuning_articles(db):
    db.execute(
        "INSERT INTO api_calls (step, article_id, model, input_tokens, output_tokens, cost_usd)"
        " VALUES ('trial', 'a1', 'm', 1, 1, 0)"
    )
    sample = gold.choose_sample(db)
    assert "a1" not in {s["id"] for s in sample}
    assert {o: sum(s["outcome"] == o for s in sample) for o in gold.PLAN} == gold.PLAN
    assert sample == gold.choose_sample(db)


def test_labeller_never_sees_extractor_output(db):
    article = db.execute("SELECT * FROM articles WHERE id = 'a1'").fetchone()
    sent = json.dumps(gold.request_for(article))
    assert "Title 1" in sent
    assert "SECRET" not in sent and "EXTRACTOR" not in sent


def test_labels_are_saved_and_an_unfinished_batch_is_not_paid_for_twice(db, tmp_path, monkeypatch):
    for name in ("SAMPLE_FILE", "GOLD_FILE", "BATCH_FILE"):
        monkeypatch.setattr(gold, name, tmp_path / name)
    gold.SAMPLE_FILE.write_text(json.dumps([{"id": "a1"}, {"id": "a2"}]))
    gold.BATCH_FILE.write_text("already-paid")
    answer = '{"partnerships": [], "unsure": false, "note": ""}'

    def result(article_id, stop_reason):
        message = SimpleNamespace(
            usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=0),
            stop_reason=stop_reason,
            content=[SimpleNamespace(type="text", text=answer)],
        )
        return SimpleNamespace(
            custom_id=article_id, result=SimpleNamespace(type="succeeded", message=message)
        )

    batches = SimpleNamespace(  # no create(): paying again would raise AttributeError
        retrieve=lambda _: SimpleNamespace(processing_status="ended"),
        results=lambda _: [result("a1", "end_turn"), result("a2", "max_tokens")],
    )
    client = SimpleNamespace(messages=SimpleNamespace(batches=batches))
    assert gold.label(db, client, limit=2) == ["a2: stopped: max_tokens"]
    assert [g["id"] for g in json.loads(gold.GOLD_FILE.read_text())] == ["a1"]
    assert not gold.BATCH_FILE.exists()
    assert db.execute("SELECT SUM(cost_usd) FROM api_calls").fetchone()[0] == 4.0  # half price


def test_audit_sheet_escapes_article_text(db):
    entry = {"id": "a1", "title": "T", "source": "S", "url": "https://example.com", "date": "d"}
    page = gold.audit_sheet(db, [{**entry, "partnerships": [], "unsure": False, "note": ""}])
    assert "&lt;b&gt;Body&lt;/b&gt;" in page
    assert "No partnership in this article" in page
