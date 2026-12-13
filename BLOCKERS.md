# Blockers and oddities

## Waiting on Seif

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
- **The first full Claude run was not good enough.** Haiku read 856 articles for $0.20 and kept 151
  entries, but many were wrong: a handbag, company deals, a charity visit and decades-old jobs.
  The quote check stops invented quotes, not bad judgement. The rules were tightened, and those
  results were discarded.
- **Haiku misses real news.** On 30 of the articles, with the tighter rules, it missed Sabrina
  Carpenter x Dior, Kaia Gerber x Re/Done and Kendall Jenner x FWRD. Sonnet found all three but
  costs about 15 times more ($0.0076 an article against $0.0005).
- **Daily Front Row sometimes sends only a teaser**, so its roundups can name no talent.
