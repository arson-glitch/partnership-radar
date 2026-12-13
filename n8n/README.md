# The weekly workflow in n8n

Every Monday at 08:00, n8n runs the radar and leaves a draft digest in Notion for a person to
approve. It sends nothing to anyone.

1. **Collect press articles** from the last 14 days. The extra week fills gaps from pages that
   failed the time before. Articles already stored are skipped.
2. **At least half the sources working?** If not, the run stops with an error that names the
   failing sources, because a digest built from a few sources would be misleading.
3. **Read articles with Claude.** Each run stops at $1.
4. **Save draft digest in Notion.** A digest that already exists is left alone.
5. **Summary of this run** shows the digest link, new rows, cost and any source problems.

n8n decides when things run and what happens if they fail. The work itself is done by a small
Python service in its own container. Only that container has the API keys.

## Set it up

You need Docker (or OrbStack) running, and a filled-in `.env` file.

```bash
docker compose up -d --build
```

```bash
docker compose exec n8n n8n import:workflow --input=/workflows/weekly-digest.json
```

Then open <http://localhost:5678>. The first time, n8n asks you to create an account, which stays
on this computer. Open "Partnership Radar: weekly digest" and run it once by hand to test it. To
turn the Monday schedule on, publish the workflow. Until then it only runs by hand.

You can also import `weekly-digest.json` from n8n's own menu. It needs the `radar` service from
`compose.yaml` running beside it.

## Good to know

- The computer and Docker must be on at 08:00 on Monday, or that run is missed.
- The time zone is Europe/Madrid. To change it, add a line such as `TIMEZONE=Asia/Dubai` to `.env`.
- All Claude spending together stops at $4.50, the limit for building this prototype. For regular
  use, raise `BUDGET_USD` in `src/radar/costs.py`.
- To stop everything, run `docker compose down`. Your data and n8n account are kept.
