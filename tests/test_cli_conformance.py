"""Versioned synthetic byte corpus and offline budget CLI adapters."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from conformance_seeded import BANKS, SEED, seeded_cases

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


# Version 2 is additive: version 1 IDs, order and expectations stay fixed.
EXPECTED_IDS_V2 = EXPECTED_IDS + ("escaped-duplicate-key", "negative-zero") + tuple(
    f"seed-{bank:02d}-{label}-{years}y"
    for bank in range(16)
    for label in ("original", "reversed", "eur-only", "chf-only", "unknown-to-zero")
    for years in (1, 3)
)


EXPECTED_SEEDED_SHA256 = "c07d934c361274c19618c76cc4e5fb1668f110ce6c17de19988e7e12a6803b1d"


def cases_v2():
    yield from cases()
    # Construct the escape byte explicitly: the two raw key spellings differ.
    escaped_key = bytes((92,)) + b"u006dinor"
    yield "escaped-duplicate-key", rows(
        ROW.replace(b'"minor":1', b'"minor":1,"' + escaped_key + b'":2')), 1, None
    yield "negative-zero", rows(ROW.replace(b":1}", b":-0}")), 1, output(
        1, EUR=bucket(0, 0, 0, 0, 0, True))
    yield from seeded_cases()


def unique_output(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate output key")
        result[key] = value
    return result


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def observe(raw, years, command=None):
    """Run the actual CLI; classify protocol failures separately from rejection."""
    with tempfile.TemporaryDirectory() as directory:
        fixture = Path(directory) / "synthetic.json"
        fixture.write_bytes(raw)
        # Avoid passing unrelated environment variables to the child process.
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        env.update(HOME=directory, TMP=directory, TEMP=directory, TMPDIR=directory)
        try:
            prefix = (sys.executable, "-I", "-B", "-X", "utf8", str(CLI))
            result = subprocess.run(
                [*(prefix if command is None else command), str(fixture),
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


def inventory_for(version):
    if version not in (1, 2):
        return [], {"reason": "unsupported-corpus-version"}
    inventory = list(cases() if version == 1 else cases_v2())
    expected_ids = EXPECTED_IDS if version == 1 else EXPECTED_IDS_V2
    observed_ids = tuple(case[0] for case in inventory)
    if observed_ids != expected_ids:
        return [], {
            "reason": "case-inventory-mismatch",
            "expected_ids": list(expected_ids),
            "observed_ids": list(observed_ids),
        }
    if version == 2:
        # Pin the versioned seed-bank bytes, not only its ordered case IDs.
        lines = "".join(
            f"{case_id}:{hashlib.sha256(raw).hexdigest()}" + chr(10)
            for case_id, raw, _, _ in inventory if case_id.startswith("seed-")
        )
        observed_digest = hashlib.sha256(lines.encode("ascii")).hexdigest()
        if observed_digest != EXPECTED_SEEDED_SHA256:
            return [], {
                "reason": "seeded-byte-digest-mismatch",
                "expected_sha256": EXPECTED_SEEDED_SHA256,
                "observed_sha256": observed_digest,
            }
    return inventory, None


def case_identity(case_id, raw, years, expected):
    return {
        "id": case_id, "years": years, "bytes": len(raw),
        "expected": "reject" if expected is None else "pass",
        "expected_output": expected,
    }


def run(version=1, rust_cli=None):
    inventory, harness_error = inventory_for(version)
    command = None
    adapter = "python-cli" if rust_cli is None else "rust-cli"
    if rust_cli is not None and harness_error is None:
        try:
            executable = Path(rust_cli).resolve(strict=True)
            if not executable.is_file():
                raise OSError("not a file")
            command = (str(executable),)
        except (OSError, RuntimeError):
            harness_error = {"reason": "adapter-unavailable"}
            inventory = []

    results = []
    for case_id, raw, years, expected in inventory:
        identity = case_identity(case_id, raw, years, expected)
        observed, value = observe(raw, years, command)
        matches = observed == identity["expected"] and canonical(value) == canonical(expected)
        result = dict(identity, observed=observed, observed_output=value, matched=matches)
        if version == 2:
            result["raw_sha256"] = hashlib.sha256(raw).hexdigest()
        results.append(result)
    failures = [case["id"] for case in results if not case["matched"]]
    report = {
        "version": version, "adapter": adapter, "total": len(results),
        "passed": len(results) - len(failures), "failed": len(failures),
        "failures": failures, "cases": results, "harness_error": harness_error,
    }
    if version == 2:
        report["seed"] = SEED
        report["expected_seeded_sha256"] = EXPECTED_SEEDED_SHA256
    return report


def export_corpus(version):
    """Neutral byte-level fixture contract, not an execution report."""
    inventory, harness_error = inventory_for(version)
    records = []
    for case_id, raw, years, expected in inventory:
        record = case_identity(case_id, raw, years, expected)
        record["raw_base64"] = base64.b64encode(raw).decode("ascii")
        record["raw_sha256"] = hashlib.sha256(raw).hexdigest()
        records.append(record)
    corpus = {
        "version": version, "format": "budget-raw-corpus",
        "total": len(records), "cases": records, "harness_error": harness_error,
    }
    if version == 2:
        corpus["seed"] = SEED
        corpus["expected_seeded_sha256"] = EXPECTED_SEEDED_SHA256
    return corpus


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


    def test_v2_cases_and_properties(self):
        report = run(version=2)
        self.assertIsNone(report["harness_error"])
        self.assertEqual(tuple(case["id"] for case in report["cases"]), EXPECTED_IDS_V2)
        self.assertEqual(len(EXPECTED_IDS_V2), 188)
        self.assertEqual(len(set(EXPECTED_IDS_V2)), 188)
        self.assertEqual(report["seed"], 3967)
        self.assertEqual(report["failures"], [])
        results = {case["id"]: case["observed_output"] for case in report["cases"]}
        for bank in range(BANKS):
            def get(label, years):
                return results[f"seed-{bank:02d}-{label}-{years}y"]["currencies"]

            for years in (1, 3):
                original = get("original", years)
                self.assertEqual(original, get("reversed", years))
                for currency, label in (("EUR", "eur-only"), ("CHF", "chf-only")):
                    self.assertEqual(get(label, years), {currency: original[currency]})
                    valid = original[currency]
                    zeroed = get("unknown-to-zero", years)[currency]
                    self.assertFalse(valid["complete"])
                    self.assertGreater(valid["unknown_one_time"] + valid["unknown_monthly"], 0)
                    self.assertTrue(zeroed["complete"])
                    self.assertEqual((zeroed["unknown_one_time"], zeroed["unknown_monthly"]), (0, 0))
                    for field in ("known_one_time_minor", "known_monthly_minor", "known_total_minor"):
                        self.assertEqual(valid[field], zeroed[field])
                    self.assertLessEqual(valid["known_one_time_minor"], 10**12)
                    self.assertLessEqual(valid["known_monthly_minor"], 10**12)
                    self.assertLessEqual(valid["known_total_minor"], years * 12 * 10**12)
            for currency, one_year in get("original", 1).items():
                three_year = get("original", 3)[currency]
                self.assertEqual(three_year["known_total_minor"] - one_year["known_total_minor"],
                                 24 * one_year["known_monthly_minor"])
                for key in one_year.keys() - {"known_total_minor"}:
                    self.assertEqual(three_year[key], one_year[key])

    def test_escaped_duplicate_is_distinct_raw_input(self):
        by_id = {case_id: raw for case_id, raw, _, _ in cases_v2()}
        escaped = by_id["escaped-duplicate-key"]
        self.assertIn(bytes((92,)) + b"u006dinor", escaped)
        self.assertNotEqual(escaped, by_id["duplicate-key"])
        # Preserve duplicate pairs rather than letting json.loads collapse them.
        decoded = json.loads(escaped, object_pairs_hook=lambda pairs: pairs)
        self.assertEqual([value for key, value in decoded[0] if key == "minor"], [1, 2])

    def test_seeded_digest_detects_changed_bytes(self):
        inventory = list(cases_v2())
        index = next(i for i, case in enumerate(inventory) if case[0].startswith("seed-"))
        case_id, raw, years, expected = inventory[index]
        inventory[index] = (case_id, raw + b" ", years, expected)
        with patch(__name__ + ".cases_v2", side_effect=lambda: iter(inventory)):
            report = run(version=2)
            corpus = export_corpus(2)
        self.assertEqual(report["harness_error"]["reason"], "seeded-byte-digest-mismatch")
        self.assertEqual(corpus["harness_error"], report["harness_error"])
        self.assertEqual((report["total"], corpus["total"]), (0, 0))
        self.assertEqual(report["expected_seeded_sha256"], EXPECTED_SEEDED_SHA256)

    def test_export_matches_inventory(self):
        corpus = export_corpus(2)
        self.assertIsNone(corpus["harness_error"])
        self.assertEqual(corpus["total"], len(EXPECTED_IDS_V2))
        self.assertEqual(tuple(r["id"] for r in corpus["cases"]), EXPECTED_IDS_V2)
        for record, (case_id, raw, years, expected) in zip(corpus["cases"], cases_v2()):
            self.assertEqual(base64.b64decode(record["raw_base64"], validate=True), raw)
            self.assertEqual(record["raw_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(record["expected_output"], expected)
        self.assertNotIn("passed", corpus)

    def test_explicit_adapter_never_falls_back(self):
        # The path is real, but no Rust execution is asserted by this unit test.
        executable = Path(sys.executable).resolve(strict=True)
        with patch(__name__ + ".observe", return_value=("launch-error", None)) as observed:
            report = run(rust_cli=executable)
        self.assertEqual(report["adapter"], "rust-cli")
        self.assertEqual(report["failed"], len(EXPECTED_IDS))
        self.assertEqual(observed.call_count, len(EXPECTED_IDS))
        for call in observed.call_args_list:
            self.assertEqual(call.args[2], (str(executable),))

    def test_adapter_protocol_controls(self):
        command = (sys.executable, "-I", "-B", "-c")
        # Exercise the subprocess protocol itself, not a native engine.
        self.assertEqual(observe(b"[]", 1, (*command, "print('{}')")), ("pass", {}))
        self.assertEqual(observe(b"[]", 1, (*command,
            "import sys; sys.stderr.write('Invalid fixture: test\\n'); sys.exit(2)")),
            ("reject", None))
        self.assertEqual(observe(b"[]", 1, (*command, "raise SystemExit(2)")),
                         ("protocol-error", None))
        self.assertEqual(observe(b"[]", 1, (*command, "print('{\"x\":1,\"x\":2}')")),
                         ("invalid-output", None))

    def test_v2_inventory_and_missing_adapter(self):
        with patch(__name__ + ".cases_v2", return_value=iter([])):
            report = run(version=2)
            corpus = export_corpus(2)
        self.assertEqual(report["harness_error"]["reason"], "case-inventory-mismatch")
        self.assertEqual(corpus["harness_error"], report["harness_error"])
        self.assertEqual((report["total"], corpus["total"]), (0, 0))
        with tempfile.TemporaryDirectory() as directory:
            report = run(version=2, rust_cli=Path(directory) / "missing")
        self.assertEqual(report["adapter"], "rust-cli")
        self.assertEqual(report["harness_error"], {"reason": "adapter-unavailable"})
        self.assertEqual((report["total"], report["passed"], report["failed"]), (0, 0, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus-version", type=int, choices=(1, 2), default=1,
                        help="corpus version (default: 1)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rust-cli", type=Path, help="explicit prebuilt native budget-lab binary")
    mode.add_argument("--export-corpus", action="store_true",
                      help="export raw bytes and expectations without executing an engine")
    args = parser.parse_args()
    if args.export_corpus:
        corpus = export_corpus(args.corpus_version)
        print(json.dumps(corpus, indent=2, sort_keys=True))
        return int(corpus["harness_error"] is not None)
    report = run(args.corpus_version, args.rust_cli)
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(bool(report["failed"] or report["harness_error"]))


if __name__ == "__main__":
    sys.exit(main())
