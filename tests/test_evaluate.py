from radar.evaluate import EVAL, interval, results_table, score


def deal(brand="Acme", talent="Jane Doe", type="campaign", category="beauty"):
    return {"brand": brand, "talent": talent, "type": type, "category": category}


def run(gold, found):
    return score([{"id": "a", "partnerships": gold}], {"a": found})


def test_counts_hits_misses_and_inventions():
    s = run([deal(), deal(talent="John Roe")], [deal(), deal("Other", "Someone Else")])
    assert s["precision"] == (1, 2)
    assert s["recall"] == (1, 2)


def test_wrong_brand_is_not_a_hit_and_lowers_brand_accuracy():
    s = run([deal()], [deal(brand="Rival")])
    assert s["precision"] == (0, 1)
    assert s["recall"] == (0, 1)
    assert s["fields"]["brand"] == (0, 1)
    assert s["fields"]["talent"] == (1, 1)
    assert len(s["missed"]) == len(s["false"]) == 1


def test_one_answer_cannot_match_two_labels():
    s = run([deal(type="ambassador"), deal(type="campaign")], [deal(type="campaign")])
    assert s["recall"] == (1, 2)
    assert s["fields"]["type"] == (1, 1)


def test_wrong_type_still_counts_as_found():
    s = run([deal()], [deal(type="ambassador")])
    assert s["recall"] == (1, 1)
    assert s["fields"]["type"] == (0, 1)


def test_interval_stays_wide_for_small_samples():
    low, high = interval(18, 18)
    assert 0.8 < low < 0.85 and high == 1.0


def test_report_quotes_the_current_numbers():
    assert results_table() in (EVAL / "REPORT.md").read_text()
