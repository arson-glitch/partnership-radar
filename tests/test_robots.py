import urllib.error

import pytest

from radar.robots import check

URL = "https://example.com/feed/"


@pytest.mark.parametrize(
    ("text", "allowed", "reason"),
    [
        ("User-agent: *\nDisallow: /admin/", True, "allowed"),
        ("", True, "allowed"),
        ("User-agent: *\nDisallow: /feed/", False, "disallows this address"),
        ("User-agent: *\nAllow: /\n\nUser-agent: ClaudeBot\nDisallow: /", False, "ClaudeBot"),
        ("<!DOCTYPE html><html>Just a moment...</html>", False, "could not be read"),
    ],
)
def test_rules(text, allowed, reason):
    ok, why = check(URL, fetch=lambda _: text)
    assert ok is allowed
    assert reason in why


def test_unreadable_rules_mean_no():
    def blocked(url):
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    ok, why = check(URL, fetch=blocked)
    assert not ok
    assert "403" in why
