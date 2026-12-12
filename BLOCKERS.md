# Blockers and oddities

## Waiting on Seif

- **Claude API key** (`ANTHROPIC_API_KEY`), needed for extraction and for drafting gold labels.
- **Notion integration token and parent page**, needed for publishing the draft digest.
- **n8n**: not installed. Docker runs through OrbStack, which was stopped when checked.

## Found along the way

- **Google News RSS can't be used.** Its `robots.txt` disallows it, which conflicts with the
  brief's "respect robots.txt". Seif decided on 12 December to keep the rule and accept narrower
  coverage. See [SOURCES.md](SOURCES.md).
- **Coverage risk.** The best sources for these announcements are among those turned down. The
  number of partnerships found in four weeks is unknown until the first live run.
- **Two feeds are short.** Cosmetics Business and Premium Beauty News hold only a few days of
  news, so a four-week run misses their older stories. They are reported as `partial`. Running
  weekly narrows the gap but may not close it.
- **Apify's scraper asks for full account access.** It is run with limited permissions instead,
  which works.
- **Apify's scraper needs a proxy to start.** The standard one is used without rotating addresses.
