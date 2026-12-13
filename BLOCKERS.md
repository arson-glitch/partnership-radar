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
- **The first full Claude run was not good enough.** Haiku alone read 856 articles for $0.20 and
  kept 151 entries, many of them wrong: a handbag, company deals, a charity visit and decades-old
  jobs. The quote check stops invented quotes, not bad judgement. Those results were discarded.
- **Two steps work better.** Haiku now screens every article and Sonnet reads only the likely ones
  (193 of 856). That run cost $1.46, about $0.0017 an article. A keyword search of the 663
  screened-out articles found no missed partnership. The evaluation will measure this properly.
- **A false signal was caught by hand.** Loose name matching joined James of CORTIS, James Norton
  and Lauren James into one person. Matching people is now strict, with tests.
- **Coverage depends on finding the right permitted sources.** The first 11 sources missed
  Sabrina Carpenter x Dior and had little beauty news. Six sources added on 13 December brought
  it in, along with Wu Lei x Burberry Beauty and Jisoo x Dior Backstage.
- **Feed pages can fail silently.** Grazia once returned 88 articles instead of 138 and still
  looked healthy. A page that fails in the middle is now reported as `partial`.
- **Daily Front Row sometimes sends only a teaser**, so its round-ups can name no talent.
- **The answer key had grey areas.** The labeller marked 13 of 40 articles as unsure. Seif settled
  two rules: a partnership that is only hinted at doesn't count, and neither does a list of past
  work. The second was made after scoring and moved recall from 67% to 78%; `eval/REPORT.md` says so.
- **One date is disputed.** The human check marked the date of TheIndustry.fashion's November
  review as wrong, but the page shows the date we stored, 30 November 2026.
- **Claude Code saw the labels next to the extractor's answers** while checking the labelling run
  had worked. The labels, guide, sample and extractor must not be changed because of that; only
  the human check may change a label.
- **Two people appear twice in Notion.** One outlet calls the CORTIS members "James" and "Martin",
  another "CORTIS JAMES" and "CORTIS MARTIN". Matching single first names caused a false signal
  before, so these stay separate. Mark the extra rows as "Wrong" in Notion.
- **Renaming a row in Notion makes it come back.** Publishing recognises rows by their title, so a
  renamed or deleted row is added again. Use the Review column instead.
- **Premium Beauty News is skipped since 13 December.** It now answers requests for `robots.txt`
  with a redirect back to itself, which looks like a bot check. The rules can't be read, so the
  source is skipped until they can.
- **Feed pages still fail now and then.** In the first n8n run, Grazia lost four pages and
  Fashionotography two. Runs cover one week, so articles on a failed page can be missed. The run's
  summary names the source; running the workflow again the same day may fill the gap.
- **The spending limit covers the life of the project, not each month.** Once Claude has cost $4.50
  in total, weekly runs stop with an error until `BUDGET_USD` is raised.
