# Blockers and oddities

## Waiting on Seif

- **Apify token.** Paste into `.env` as `APIFY_TOKEN`. Until then no live collection has run, so
  the Apify step is tested only against made-up feeds.
- **Claude API key** (`ANTHROPIC_API_KEY`), needed for extraction and for drafting gold labels.
- **Notion integration token and parent page**, needed for publishing the draft digest.
- **n8n**: not installed. Docker runs through OrbStack, which was stopped when checked.

## Found along the way

- **Google News RSS can't be used.** Its `robots.txt` disallows it, which conflicts with the
  brief's "respect robots.txt". Seif decided on 12 December to keep the rule and accept narrower
  coverage. See [SOURCES.md](SOURCES.md).
- **Coverage risk.** The best sources for these announcements are among those turned down. The
  number of partnerships found in four weeks is unknown until the first live run.
- **Some feeds are short.** Cosmetics Business held about four days of news. Sources that don't
  reach back far enough are reported as `partial`.
