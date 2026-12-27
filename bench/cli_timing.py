"""Bounded offline wall-clock measurements of the existing Python budget CLI."""
import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "budget_lab.py"
# Reuse the versioned corpus and its independent expected output, not the engine.
sys.path.insert(0, str(ROOT / "tests"))
from test_cli_conformance import canonical, inventory_for, unique_output

MAX_SAMPLES = 20
MIN_TIMEOUT = 0.05
MAX_TIMEOUT = 5.0
MAX_INPUT_BYTES = 256 * 1024
CASE_IDS = ("currency-and-unknown-1y", "synthetic-medium-100", "max-rows-and-amount-3y")
EXPECTED_INVENTORY_SHA256 = "dd060e2989b77d64a6956ad85e8cc0fb808647e75b0acf3c8539b4722ed56393"


@dataclass(frozen=True)
class Case:
    id: str
    raw: bytes
    years: int
    expected: dict


@dataclass(frozen=True)
class Observation:
    status: str
    elapsed_ns: int | None = None
    stdout: bytes = b""
    stderr: bytes = b""
    returncode: int | None = None


def medium_case():
    # 25 identical blocks of four rows. Totals are independent closed-form sums.
    block = [
        {"currency": "EUR", "kind": "one_time", "minor": 7},
        {"currency": "EUR", "kind": "monthly", "minor": 3},
        {"currency": "CHF", "kind": "one_time", "minor": 11},
        {"currency": "CHF", "kind": "monthly", "minor": None},
    ]
    raw = canonical(block * 25).encode("ascii")
    return Case("synthetic-medium-100", raw, 3, {
        "years": 3,
        "currencies": {
            "EUR": {"known_one_time_minor": 175, "known_monthly_minor": 75,
                    "unknown_one_time": 0, "unknown_monthly": 0,
                    "known_total_minor": 2875, "complete": True},
            "CHF": {"known_one_time_minor": 275, "known_monthly_minor": 0,
                    "unknown_one_time": 0, "unknown_monthly": 25,
                    "known_total_minor": 275, "complete": False},
        },
    })


def identity(case):
    return {"id": case.id, "years": case.years, "bytes": len(case.raw),
            "raw_sha256": hashlib.sha256(case.raw).hexdigest(),
            "expected_sha256": hashlib.sha256(canonical(case.expected).encode("utf-8")).hexdigest()}


def inventory_digest(cases):
    return hashlib.sha256(("".join(canonical(identity(c)) + "\n" for c in cases)).encode("ascii")).hexdigest()


def build_cases():
    inventory, error = inventory_for(1)
    if error:
        raise ValueError("v1 corpus inventory mismatch")
    by_id = {case_id: Case(case_id, raw, years, expected)
             for case_id, raw, years, expected in inventory}
    cases = (by_id[CASE_IDS[0]], medium_case(), by_id[CASE_IDS[2]])
    if tuple(c.id for c in cases) != CASE_IDS or any(
        not isinstance(c.raw, bytes) or len(c.raw) > MAX_INPUT_BYTES
        or c.years not in (1, 3) or c.expected is None for c in cases
    ):
        raise ValueError("benchmark case bounds or identity mismatch")
    if inventory_digest(cases) != EXPECTED_INVENTORY_SHA256:
        raise ValueError("benchmark fixture or oracle digest mismatch")
    return cases


def validate_options(samples, timeout):
    if type(samples) is not int or not 1 <= samples <= MAX_SAMPLES:
        raise ValueError(f"samples must be an integer from 1 to {MAX_SAMPLES}")
    if type(timeout) not in (float, int) or not MIN_TIMEOUT <= timeout <= MAX_TIMEOUT:
        raise ValueError(f"timeout must be finite and from {MIN_TIMEOUT} to {MAX_TIMEOUT} seconds")


def measure(case, fixture, timeout):
    # File setup is outside the timed region. No arbitrary executable or shell.
    directory = str(fixture.parent)
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
    env.update(HOME=directory, TMP=directory, TEMP=directory, TMPDIR=directory)
    args = [sys.executable, "-I", "-B", "-X", "utf8", str(CLI),
            str(fixture), "--years", str(case.years)]
    start = time.monotonic_ns()
    try:
        result = subprocess.run(args, cwd=directory, env=env,
                                capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return Observation("timeout")
    except OSError:
        return Observation("launch-error")
    elapsed = time.monotonic_ns() - start
    return Observation("completed", elapsed, result.stdout, result.stderr, result.returncode)


def classify(case, observed):
    if observed.status != "completed":
        return observed.status if observed.status in ("timeout", "launch-error") else "adapter-error"
    if observed.returncode != 0:
        return "nonzero-exit"
    if observed.stderr:
        return "unexpected-stderr"
    if type(observed.elapsed_ns) is not int or observed.elapsed_ns < 0:
        return "invalid-clock"
    try:
        value = json.loads(observed.stdout.decode("utf-8"), object_pairs_hook=unique_output)
        matches = canonical(value) == canonical(case.expected)
    except (ValueError, TypeError, RecursionError):
        return "invalid-output"
    return "pass" if matches else "wrong-output"


def summarize(durations):
    if not durations:
        return {"median_ms": None, "p95_ms": None}
    ordered = sorted(durations)
    return {"median_ms": statistics.median(ordered) / 1_000_000,
            "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1] / 1_000_000}


def run(samples=5, timeout=1.0, adapter=measure):
    validate_options(samples, timeout)
    cases = build_cases()
    results = []
    with tempfile.TemporaryDirectory() as directory:
        for case in cases:
            fixture = Path(directory) / "synthetic.json"
            fixture.write_bytes(case.raw)
            preflight = classify(case, adapter(case, fixture, timeout))
            durations = []
            failures = {}
            # Exactly one unmeasured correctness preflight; no retries/warm-up loop.
            if preflight == "pass":
                for _ in range(samples):
                    observed = adapter(case, fixture, timeout)
                    status = classify(case, observed)
                    if status == "pass":
                        durations.append(observed.elapsed_ns)
                    else:
                        failures[status] = failures.get(status, 0) + 1
            failed = sum(failures.values())
            attempted = len(durations) + failed
            results.append({
                **identity(case), "preflight": preflight, "requested": samples,
                "attempted": attempted, "successful": len(durations), "failed": failed,
                "timed_out": failures.get("timeout", 0), "not_attempted": samples - attempted,
                "failure_reasons": failures, **summarize(durations),
            })
    return {
        "version": 1, "adapter": "python-cli-fresh-process",
        "platform_family": platform.system(),
        "python": platform.python_implementation() + " " + platform.python_version(),
        "clock": "monotonic_ns", "units": "ms", "p95": "nearest-rank",
        "inventory_sha256": inventory_digest(cases),
        "samples_per_case": samples, "timeout_seconds": timeout,
        "maximum_subprocess_attempts": len(cases) * (samples + 1),
        "maximum_subprocess_timeout_seconds": len(cases) * (samples + 1) * timeout,
        "unsupported": ["library", "rust", "rss"],
        "requested": sum(c["requested"] for c in results),
        "attempted": sum(c["attempted"] for c in results),
        "successful": sum(c["successful"] for c in results),
        "failed": sum(c["failed"] for c in results),
        "timed_out": sum(c["timed_out"] for c in results),
        "not_attempted": sum(c["not_attempted"] for c in results),
        "preflight_attempted": len(results),
        "preflight_successful": sum(c["preflight"] == "pass" for c in results),
        "preflight_failures": sum(c["preflight"] != "pass" for c in results),
        "preflight_timed_out": sum(c["preflight"] == "timeout" for c in results),
        "cases": results,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--timeout", type=float, default=1.0, help="seconds per subprocess")
    args = parser.parse_args(argv)
    try:
        validate_options(args.samples, args.timeout)
    except ValueError as error:
        parser.error(str(error))
    try:
        report = run(args.samples, args.timeout)
    except (ValueError, OSError) as error:
        print(json.dumps({"harness_error": str(error)}))
        return 1
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return int(bool(report["failed"] or report["preflight_failures"]))


if __name__ == "__main__":
    raise SystemExit(main())
