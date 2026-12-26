"""Version 1 synthetic byte-level cases for the Python budget CLI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "budget_lab.py"
MAX_BYTES = 256 * 1024
ROW = b'{"currency":"EUR","kind":"monthly","minor":1}'
# Fixed version 1 inventory, independent of the generator below.
EXPECTED_IDS = (
    "empty", "exact-byte-limit", "over-byte-limit", "duplicate-key",
    "invalid-utf8", "utf8-bom", "malformed-json", "decimal-integer",
    "exponent-integer", "boolean-amount", "string-amount", "null-amount",
    "zero-amount", "extra-field", "missing-field", "unsupported-currency",
    "unsupported-kind", "non-array", "non-object-row", "negative-amount",
    "over-amount-limit", "max-rows-and-amount-1y", "max-rows-and-amount-3y",
    "over-row-limit", "currency-and-unknown-1y", "currency-and-unknown-3y",
)


def rows(*items):
    return b"[" + b",".join(items) + b"]"


def bucket(one_time, monthly, unknown_one_time, unknown_monthly, total, complete):
    # All expected values (including totals and completeness) are explicit.
    return {
        "known_one_time_minor": one_time,
        "known_monthly_minor": monthly,
        "unknown_one_time": unknown_one_time,
        "unknown_monthly": unknown_monthly,
        "known_total_minor": total,
        "complete": complete,
    }


def output(years, **currencies):
    return {"years": years, "currencies": currencies}


def cases():
    """Yield (stable ID, raw bytes, duration, expected JSON or None for rejection)."""
    valid = rows(ROW)
    known = output(1, EUR=bucket(0, 1, 0, 0, 12, True))
    yield "empty", b"[]", 1, output(1)
    yield "exact-byte-limit", valid.ljust(MAX_BYTES, b" "), 1, known
    yield "over-byte-limit", valid.ljust(MAX_BYTES + 1, b" "), 1, None
    yield "duplicate-key", rows(ROW.replace(b'"minor":1', b'"minor":1,"minor":2')), 1, None
    yield "invalid-utf8", b"[\xff]", 1, None
    yield "utf8-bom", b"\xef\xbb\xbf" + valid, 1, None
    yield "malformed-json", b"[{", 1, None
    yield "decimal-integer", valid.replace(b":1}", b":1.0}"), 1, None
    yield "exponent-integer", valid.replace(b":1}", b":1e0}"), 1, None
    yield "boolean-amount", valid.replace(b":1}", b":true}"), 1, None
    yield "string-amount", valid.replace(b":1}", b':"1"}'), 1, None
    yield "null-amount", valid.replace(b":1}", b":null}"), 1, output(
        1, EUR=bucket(0, 0, 0, 1, 0, False))
    yield "zero-amount", valid.replace(b":1}", b":0}"), 1, output(
        1, EUR=bucket(0, 0, 0, 0, 0, True))
    yield "extra-field", valid.replace(b":1}", b':1,"extra":0}'), 1, None
    yield "missing-field", valid.replace(b',"minor":1', b""), 1, None
    yield "unsupported-currency", valid.replace(b"EUR", b"USD"), 1, None
    yield "unsupported-kind", valid.replace(b"monthly", b"weekly"), 1, None
    yield "non-array", ROW, 1, None
    yield "non-object-row", b"[1]", 1, None
    yield "negative-amount", valid.replace(b":1}", b":-1}"), 1, None
    yield "over-amount-limit", valid.replace(b":1}", b":1000000001}"), 1, None
    maximum = ROW.replace(b":1}", b":1000000000}")
    yield "max-rows-and-amount-1y", rows(*([maximum] * 1000)), 1, output(
        1, EUR=bucket(0, 10**12, 0, 0, 12_000_000_000_000, True))
    yield "max-rows-and-amount-3y", rows(*([maximum] * 1000)), 3, output(
        3, EUR=bucket(0, 10**12, 0, 0, 36_000_000_000_000, True))
    yield "over-row-limit", rows(*([ROW] * 1001)), 1, None
    mixed = rows(
        b'{"currency":"CHF","kind":"one_time","minor":7}',
        b'{"currency":"EUR","kind":"one_time","minor":5}',
        ROW,
        b'{"currency":"CHF","kind":"monthly","minor":null}',
    )
    yield "currency-and-unknown-1y", mixed, 1, output(
        1, CHF=bucket(7, 0, 0, 1, 7, False), EUR=bucket(5, 1, 0, 0, 17, True))
    yield "currency-and-unknown-3y", mixed, 3, output(
        3, CHF=bucket(7, 0, 0, 1, 7, False), EUR=bucket(5, 1, 0, 0, 41, True))


def unique_output(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate output key")
        result[key] = value
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def observe(raw, years):
    """Run the actual CLI; classify protocol failures separately from rejection."""
    with tempfile.TemporaryDirectory() as directory:
        fixture = Path(directory) / "synthetic.json"
        fixture.write_bytes(raw)
        # Avoid passing unrelated environment variables to the child process.
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        env.update(HOME=directory, TMP=directory, TEMP=directory, TMPDIR=directory)
        try:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-X", "utf8", str(CLI), str(fixture),
                 "--years", str(years)],
                cwd=directory, env=env, capture_output=True, timeout=10,
            )
        except subprocess.TimeoutExpired:
            return "timeout", None
        except OSError:
            return "launch-error", None
    if result.returncode == 2 and not result.stdout and result.stderr.startswith(b"Invalid fixture:"):
        return "reject", None
    if result.returncode != 0 or result.stderr:
        return "protocol-error", None
    try:
        value = json.loads(result.stdout.decode("utf-8"), object_pairs_hook=unique_output)
        canonical(value)
    except (ValueError, TypeError):
        return "invalid-output", None
    return "pass", value


def run():
    inventory = list(cases())
    observed_ids = tuple(case[0] for case in inventory)
    harness_error = None
    if observed_ids != EXPECTED_IDS:
        harness_error = {
            "reason": "case-inventory-mismatch",
            "expected_ids": list(EXPECTED_IDS),
            "observed_ids": list(observed_ids),
        }
        # Do not run a partial or ambiguous inventory.
        inventory = []

    results = []
    for case_id, raw, years, expected in inventory:
        expected_result = "reject" if expected is None else "pass"
        observed, value = observe(raw, years)
        matches = observed == expected_result and canonical(value) == canonical(expected)
        results.append({
            "id": case_id, "years": years, "bytes": len(raw),
            "expected": expected_result, "observed": observed,
            "expected_output": expected, "observed_output": value,
            "matched": matches,
        })
    failures = [case["id"] for case in results if not case["matched"]]
    return {
        "version": 1, "adapter": "python-cli", "total": len(results),
        "passed": len(results) - len(failures), "failed": len(failures),
        "failures": failures, "cases": results, "harness_error": harness_error,
    }


class CLIConformanceTest(unittest.TestCase):
    def test_raw_cli_cases(self):
        report = run()
        self.assertIsNone(report["harness_error"])
        self.assertEqual(tuple(case["id"] for case in report["cases"]), EXPECTED_IDS)
        self.assertEqual(report["failures"], [])

    def test_inventory_guard(self):
        inventory = list(cases())
        for invalid in ([], inventory[:-1], inventory[:-1] + inventory[:1],
                        list(reversed(inventory))):
            with self.subTest(ids=[case[0] for case in invalid]):
                with patch(__name__ + ".cases", return_value=iter(invalid)):
                    report = run()
                self.assertEqual(report["harness_error"]["reason"], "case-inventory-mismatch")
                self.assertEqual(report["harness_error"]["expected_ids"], list(EXPECTED_IDS))
                self.assertEqual(report["harness_error"]["observed_ids"],
                                 [case[0] for case in invalid])
                self.assertEqual((report["total"], report["passed"], report["failed"]), (0, 0, 0))
                self.assertEqual(report["cases"], [])
                self.assertEqual(report["failures"], [])


def main():
    report = run()
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(bool(report["failed"] or report["harness_error"]))


if __name__ == "__main__":
    sys.exit(main())
