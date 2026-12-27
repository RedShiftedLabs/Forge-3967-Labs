"""Version 2 seeded synthetic cases, independent of either budget engine."""
import json
import random

SEED = 3967
BANKS = 16


def expected_result(rows, years):
    """Filter each currency/kind independently; sum direct line contributions."""
    currencies = {}
    for currency in ("CHF", "EUR"):
        group = [row for row in rows if row["currency"] == currency]
        if not group:
            continue
        one = [row["minor"] for row in group if row["kind"] == "one_time"]
        monthly = [row["minor"] for row in group if row["kind"] == "monthly"]
        known_one = sum(v for v in one if v is not None)
        known_monthly = sum(v for v in monthly if v is not None)
        unknown_one = one.count(None)
        unknown_monthly = monthly.count(None)
        # Expand each known monthly line across months, not the engine's
        # aggregate subtotal formula. No reference or adapter is invoked.
        total = sum(v for v in one if v is not None) + sum(
            v for v in monthly if v is not None for _ in range(12 * years)
        )
        currencies[currency] = {
            "known_one_time_minor": known_one,
            "known_monthly_minor": known_monthly,
            "unknown_one_time": unknown_one,
            "unknown_monthly": unknown_monthly,
            "known_total_minor": total,
            "complete": None not in one and None not in monthly,
        }
    return {"years": years, "currencies": currencies}


def row(currency, kind, minor):
    return {"currency": currency, "kind": kind, "minor": minor}


def seeded_cases():
    """Yield stable ID, raw bytes, duration and exact expected JSON."""
    rng = random.Random(SEED)
    for bank in range(BANKS):
        # Guarantee both currencies, cost kinds, unknown and known zero,
        # even when the random suffix happens to be small.
        rows = [
            row("EUR", "one_time", None), row("CHF", "monthly", None),
            row("EUR", "monthly", 0), row("CHF", "one_time", 0),
            row("EUR", "monthly", 10**9), row("CHF", "one_time", 10**9),
        ]
        for _ in range(rng.randrange(81)):
            rows.append(row(
                rng.choice(("EUR", "CHF")), rng.choice(("one_time", "monthly")),
                rng.choice((None, 0, 1, 10**9, rng.randrange(10**9 + 1))),
            ))
        variants = [
            ("original", rows),
            ("reversed", list(reversed(rows))),
            ("eur-only", [r for r in rows if r["currency"] == "EUR"]),
            ("chf-only", [r for r in rows if r["currency"] == "CHF"]),
            ("unknown-to-zero", [
                dict(r, minor=0) if r["minor"] is None else r for r in rows
            ]),
        ]
        for label, variant in variants:
            raw = json.dumps(variant, separators=(",", ":"), sort_keys=True).encode("utf-8")
            for years in (1, 3):
                yield (f"seed-{bank:02d}-{label}-{years}y", raw, years,
                       expected_result(variant, years))
