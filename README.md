# Partnership Radar

**Who is working with whom in luxury, beauty, fashion and sport, with a source behind every line.**

Every week, brands announce new ambassadors, campaign faces and collaborations across dozens of
publications. For anyone who pairs talent with brands, each one is a clue: who is spending, who is
in demand, and who may be open to a conversation. Keeping track by hand is slow, and it is easy to
miss something.

Partnership Radar reads the public press, records each partnership with its source, and drafts a
weekly digest in Notion for a person to check and approve.

> An independent prototype by Seif Omara. It is not affiliated with, endorsed by, or built for any
> company named in it.

## What it produces

So far it has gone through 1,368 articles from 17 sources, covering four weeks, and recorded **124
partnerships**. A digest has two parts. These lines are from the week to 13 December 2026:

**Who's working with whom**

- **Burberry Beauty × Wu Lei** (ambassador), 8 December.
  [Fashionotography](https://fashionotography.com/wu-lei-burberry-beauty-brand-ambassador/)
- **Bottega Veneta × Jing Boran** (ambassador), 6 December.
  [Fashionotography](https://fashionotography.com/jing-boran-bottega-veneta-brand-ambassador/)
- **Mackage × Luka Modrić** (campaign), 7 December.
  [MMSCENE](https://www.malemodelscene.net/menswear/mackage-and-luka-modric-fw26/)

**Prospecting signals**

- **Hyunjin** is in demand: linked to GUESS and Dior in the press in 28 days.
  [MMSCENE](https://www.malemodelscene.net/menswear/stray-kids-hyunjin-guess-holiday-2026/),
  [MMSCENE](https://www.malemodelscene.net/brands/dior-homme/hyunjin-dior-ambassador/)

Notion also holds a table of every partnership, with the sentence that supports it and links to its
sources.

## How it works

```mermaid
flowchart LR
    A[Public press feeds] --> B[Check each site's<br>rules and collect]
    B --> C[A quick AI model sets aside<br>irrelevant articles]
    C --> D[A stronger AI model<br>reads the rest]
    D --> E[Plain code checks each<br>claim against the article]
    E --> F[Draft digest<br>in Notion]
    F --> G[A person<br>approves]
```

- **AI suggests, code decides.** A partnership is kept only if its supporting quote is word for word
  in the article and both names appear there. No AI writes the digest, so nothing can be made up at
  that stage.
- **A person has the last word.** Digests are saved as drafts and nothing is sent to anyone. A
  partnership marked "Wrong" in Notion is left out of later digests.
- **It runs on a schedule.** [n8n](n8n/README.md) starts it every Monday. If a step fails or too few
  sources respond, it stops and says why.

![The weekly workflow in n8n: collect press articles, check that at least half the sources work, read articles with Claude, save a draft digest in Notion, and summarise the run.](docs/n8n-workflow.png)

## How accurate is it?

| On 40 test articles | Result |
| --- | --- |
| Partnerships it kept that were right | 18 of 18 |
| Partnerships in the answer key that it found | 18 of 23 (78%) |
| Cost to read an article | $0.0017 |

The answer key was **drafted by a stronger AI model and spot-checked by a person**, who checked 10
of the 40 articles and agreed with 9. After the first scoring, the person ruled that old career
credits don't count as partnerships, which raised the second figure from 67%.

The test is small, so these are early numbers, and 18 out of 18 does not mean it never makes a
mistake. The [evaluation report](eval/REPORT.md) lists every miss and error.

## Limits

- **It misses things.** About one in five partnerships in the test was missed, mostly passing
  mentions. Partnerships that its sources never reported can't appear at all.
- **Coverage is narrower than it could be, on purpose.** Google News and trade titles such as WWD
  and Luxury Daily would have added more, and tools to collect them are easy to get. Their rules
  don't permit it, so they are not used. [SOURCES.md](SOURCES.md) lists every source that was
  accepted or turned down, and why.
- **Commercial use would need permission.** Several sources allow only personal or non-commercial
  use. A business should use licensed news or a paid news API.
- **Fashion is better covered than beauty**, because many beauty titles don't allow collection.
- **It does not read Instagram** or any other social network.
- **Some feed pages fail at random**, so a weekly run can miss articles. Each run reports this.

[BLOCKERS.md](BLOCKERS.md) records what went wrong along the way and what was done about it.

## What I'd build next with HubSpot

1. **Match the news to existing relationships.** When a brand or person in the digest is already in
   HubSpot, show who looks after them and when they last spoke.
2. **Turn approved signals into tasks.** Once someone approves a signal in Notion, create a HubSpot
   task for the right person, with the reason and the source links. Nothing is created without that
   approval.
3. **Learn which signals are useful.** Record which ones led to a conversation or a deal, and rank
   future signals by what has worked.

## Run it yourself

The accuracy test needs no accounts or keys, only [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run radar evaluate   # score the saved results against the answer key
uv run pytest           # run the tests
```

The full system also needs accounts for [Apify](https://console.apify.com), the
[Claude API](https://platform.claude.com) and Notion. In Notion, create an integration and an empty
page, and connect the two. Copy `.env.example` to `.env` and fill in the keys. Then:

```bash
uv run radar check-sources     # re-check every source's robots.txt
uv run radar ingest --days 28  # collect the last four weeks
uv run radar extract           # read new articles with Claude
uv run radar publish           # put the partnerships and a draft digest in Notion
```

To run it every week, follow the [n8n setup](n8n/README.md).
