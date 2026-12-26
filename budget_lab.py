"""Offline reference lab for synthetic integer-minor-unit budget buckets."""
import argparse
import json
from pathlib import Path

CURRENCIES = frozenset({"EUR", "CHF"})
KINDS = frozenset({"one_time", "monthly"})
MAX_AMOUNT = 10**9
MAX_ROWS = 1000


def estimate(rows, years):
    """Return independent currency buckets and unknown entry counts."""
    if type(years) is not int or years not in (1, 3):
        raise ValueError("years must be 1 or 3")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError("rows must be a list of at most 1000 items")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"currency", "kind", "minor"}:
            raise ValueError("invalid row fields")
        currency, kind, amount = row["currency"], row["kind"], row["minor"]
        if not isinstance(currency, str) or currency not in CURRENCIES:
            raise ValueError("unsupported currency")
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError("unsupported cost kind")
        if amount is not None and (type(amount) is not int or not 0 <= amount <= MAX_AMOUNT):
            raise ValueError("minor units must be a bounded nonnegative integer or null")
        bucket = result.setdefault(currency, {
            "known_one_time_minor": 0, "known_monthly_minor": 0,
            "unknown_one_time": 0, "unknown_monthly": 0,
        })
        if amount is None:
            bucket["unknown_" + kind] += 1
        else:
            bucket["known_" + kind + "_minor"] += amount
    for bucket in result.values():
        bucket["known_total_minor"] = (
            bucket["known_one_time_minor"] + years * 12 * bucket["known_monthly_minor"]
        )
        bucket["complete"] = not (bucket["unknown_one_time"] or bucket["unknown_monthly"])
    return {"years": years, "currencies": dict(sorted(result.items()))}


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--years", type=int, choices=(1, 3), default=1)
    args = parser.parse_args()
    try:
        with args.fixture.open("rb") as f:
            raw = f.read(256 * 1024 + 1)
        if len(raw) > 256 * 1024:
            raise ValueError("fixture too large")
        rows = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        output = estimate(rows, args.years)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Invalid fixture: {exc}\n")
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
