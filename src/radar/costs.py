"""Log what every Claude call costs, and stop before the budget is spent."""

import sqlite3

# US dollars per million tokens (input, output), list prices checked 2026-12-12.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
BUDGET_USD = 4.50  # below the 5 euro ceiling for the whole build


class BudgetExceeded(RuntimeError):
    pass


def spent(db: sqlite3.Connection) -> float:
    return db.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM api_calls").fetchone()[0]


def ensure_budget(db: sqlite3.Connection, stop_at: float = BUDGET_USD) -> None:
    total = spent(db)
    if total >= stop_at:
        raise BudgetExceeded(f"Stopped: ${total:.2f} spent in total, limit is ${stop_at:.2f}")


def log_call(
    db: sqlite3.Connection, step: str, article_id: str, model: str, usage, batch: bool = False
) -> float:
    """Record one call. Batch jobs cost half the list price."""
    price_in, price_out = PRICES[model]
    cost = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000
    if batch:
        cost /= 2
    db.execute(
        "INSERT INTO api_calls (step, article_id, model, input_tokens, output_tokens, cost_usd)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (step, article_id, model, usage.input_tokens, usage.output_tokens, cost),
    )
    db.commit()
    return cost
