# What went wrong, and what was done

A record of problems met while building this, kept so that nothing was worked around silently.

## Sources

- **Google News can't be used.** Its `robots.txt` disallows it. Seif chose to keep the rule and
  accept narrower coverage. [SOURCES.md](SOURCES.md) has the full list.
- **The first 11 sources weren't enough.** They missed Sabrina Carpenter x Dior and had little
  beauty news. Six more permitted sources brought it in, along with Wu Lei x Burberry Beauty and
  Jisoo x Dior Backstage.
- **Feed pages can fail silently.** Grazia once returned 88 articles instead of 138 and still looked
  healthy. A page that fails in the middle is now reported. A weekly run can still miss those
  articles; running it again the same day may fill the gap.
- **Some feeds are short.** Cosmetics Business holds only a few days of news, and Daily Front Row
  sometimes sends only a teaser.
- **Premium Beauty News is skipped since 13 December.** It answers requests for `robots.txt` with a
  redirect back to itself, which looks like a bot check. Its rules can't be read, so it is left out.
- **Apify's scraper asks for full account access.** It runs with limited permissions instead. It
  also won't start without a proxy, so the standard one is used, without rotating addresses.

## Reading the articles

- **One cheap model wasn't good enough.** Claude Haiku alone kept 151 entries from 856 articles,
  many of them wrong: a handbag, company deals, a charity visit, decades-old jobs. Checking quotes
  stops invented ones, not bad judgement. Those results were thrown away. Haiku now only screens,
  and Claude Sonnet reads the likely articles.
- **A false signal was caught by hand.** Loose name matching joined James of CORTIS, James Norton
  and Lauren James into one person. Matching people is now strict, with tests.
- **Two people appear twice as a result.** One outlet writes "James" and "Martin", another "CORTIS
  JAMES" and "CORTIS MARTIN". A repeated row is safer than joining two different people.

## Measuring accuracy

- **The answer key had grey areas.** The model that drafted it was unsure about 13 of 40 articles.
  Seif settled two rules: a partnership that is only hinted at doesn't count, and neither does a
  list of past work. The second was made after scoring and raised recall from 67% to 78%.
- **Claude Code, used to build this, saw the labels beside the extractor's answers** while checking
  that labelling had worked. Since then, only the human check has changed a label.
- **One date is disputed.** The human check marked a date as wrong, but the page shows the date that
  was stored.

## Running it

- **Renaming or deleting a row in Notion brings it back,** because rows are recognised by title. Use
  the Review column instead.
- **The spending limit covers the whole project, not each month.** Once Claude has cost $4.50 in
  total, runs stop with an error until `BUDGET_USD` is raised.
