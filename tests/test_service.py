import pytest
from fastapi.testclient import TestClient

from radar import config, service
from radar.apify_fetch import ApifyError, FetchResult
from radar.config import Feed


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_FILE", tmp_path / "radar.db")
    monkeypatch.setattr(config, "load_feeds", lambda: [Feed("demo", "Demo", "https://e.com/f")])
    monkeypatch.setattr(config, "secret", lambda name: "x")
    monkeypatch.setattr(service.robots, "check", lambda url: (True, "allowed"))
    return TestClient(service.app)


def test_a_source_that_returns_nothing_is_reported(client, monkeypatch):
    monkeypatch.setattr(service.apify_fetch, "fetch", lambda *_: FetchResult({}, "run", 0.01))
    body = client.post("/ingest").json()
    assert body["share_working"] == 0
    assert body["problems"] == ["demo: empty, no readable items came back"]


def test_a_failed_step_is_an_error_not_a_quiet_success(client, monkeypatch):
    def refuse(*_):
        raise ApifyError("Apify refused the run")

    monkeypatch.setattr(service.apify_fetch, "fetch", refuse)
    answer = client.post("/ingest")
    assert answer.status_code == 502
    assert "Apify refused" in answer.json()["detail"]
    assert not service._busy.locked()


def test_a_missing_key_is_named(client, monkeypatch):
    def missing(name):
        raise SystemExit(f"{name} is empty")

    monkeypatch.setattr(config, "secret", missing)
    answer = client.post("/publish")
    assert answer.status_code == 500
    assert "NOTION_TOKEN is empty" in answer.json()["detail"]


def test_two_steps_never_run_at_once(client):
    with service._busy:
        assert client.post("/extract").status_code == 409
