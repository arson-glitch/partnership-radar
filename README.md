# Partnership Radar

**Who is working with whom in luxury, beauty, fashion and sport, with a source behind every line.**

Partnership Radar reads public press, finds announcements such as "Dior names a new global
ambassador", turns them into structured records, and drafts a weekly digest in Notion for a person
to approve.

> An independent prototype by Seif Omara. It is not affiliated with, endorsed by, or built for any
> company named in it.

**Status: working prototype.**

## How accurate is it?

On 40 test articles, all 18 partnerships it kept were right, and it found 18 of the 23 in the
answer key (78%). What it missed was mostly background detail rather than the main news. Reading
an article costs about $0.0017.

The answer key was **drafted by a stronger model and spot-checked by a person**, who checked 10 of
the 40 articles and agreed with 9. The test is small, so these are early numbers. The
[evaluation report](eval/REPORT.md) lists every miss and error, and what the numbers can't show.

## Where the information comes from

Only public news feeds and brand press rooms. Before a source is added, its `robots.txt` and its
published terms are both checked. The decision and the reason for it are recorded in
[SOURCES.md](SOURCES.md), including for the sources that were turned down.

### A deliberate trade-off: narrower coverage, clean sourcing

Coverage could have been broader by ignoring scraping rules. Google News search and trade titles
such as WWD and Luxury Daily would have surfaced more announcements, and the scraping tools to
collect them are easy to get. Their rules don't permit it, so they are not used here.

In practice this means the radar will miss some announcements that only those outlets carried. For
a company that uses this commercially, the right way to close that gap is a licence or a paid news
API, not a workaround.

## What you see in Notion

- **Partnerships:** one row for each brand and person, with the category, type, date first reported,
  the sentence that supports it, and links to every source. Each row starts as "To review".
- **Weekly digests:** one page a week, saved as a draft. It lists who is working with whom, then
  prospecting signals, each with its sources.

To set it up, create a Notion integration and an empty page, connect the integration to the page,
and put the token and page ID in `.env`.

## The weekly schedule

[n8n](https://n8n.io) runs the whole process every Monday and stops with a clear error if a step
fails or too few sources respond. The workflow and its setup steps are in [n8n/](n8n/README.md).

## What it does not do

- It does not read Instagram or any other social network.
- It does not send anything. The digest is saved in Notion as a draft and waits for a person.
- It does not overwrite people's edits. Publishing again adds new rows and refreshes only the stage
  and sources of existing ones. A partnership marked "Wrong" is left out of later digests.

## Running it

You need [uv](https://docs.astral.sh/uv/) and an [Apify](https://console.apify.com) token.

```bash
uv sync
cp .env.example .env          # then paste your token into .env
uv run radar check-sources    # re-check every source's robots.txt
uv run radar ingest --days 28 # collect the last four weeks
uv run radar extract          # read new articles with Claude (needs ANTHROPIC_API_KEY)
uv run radar digest           # print this week's digest
uv run radar publish          # put the partnerships and a draft digest in Notion
uv run radar evaluate         # score the extractor; needs no keys
uv run pytest                 # run the tests
```
