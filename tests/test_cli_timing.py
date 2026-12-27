"""Independent controls for the bounded offline benchmark wrapper."""
import contextlib
from dataclasses import replace
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import cli_timing as bench


def success(case, elapsed_ns=1_000_000):
    return bench.Observation("completed", elapsed_ns,
                             json.dumps(case.expected).encode("utf-8"), b"", 0)


class BenchmarkTests(unittest.TestCase):
    def test_inventory_and_medium_arithmetic(self):
        cases = bench.build_cases()
        self.assertEqual(bench.CASE_IDS, tuple(c.id for c in cases))
        self.assertEqual(bench.EXPECTED_INVENTORY_SHA256, bench.inventory_digest(cases))
        self.assertEqual([4, 100, 1000], [len(json.loads(c.raw)) for c in cases])
        self.assertEqual([1, 3, 3], [c.years for c in cases])
        middle = cases[1].expected["currencies"]
        self.assertEqual(25 * 7 + 36 * 25 * 3, middle["EUR"]["known_total_minor"])
        self.assertEqual(25 * 11, middle["CHF"]["known_total_minor"])
        self.assertEqual(25, middle["CHF"]["unknown_monthly"])
        self.assertFalse(middle["CHF"]["complete"])
        self.assertEqual(36 * 1000 * 10**9, cases[2].expected["currencies"]["EUR"]["known_total_minor"])

    def test_inventory_rejects_changed_bytes_and_oracle(self):
        cases = bench.build_cases()
        original = bench.medium_case
        for altered in (replace(cases[1], raw=cases[1].raw + b" "),
                        replace(cases[1], expected={"years": 3, "currencies": {}})):
            with self.subTest(altered=altered.id), patch.object(bench, "medium_case", return_value=altered):
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    bench.build_cases()
        self.assertEqual(original(), cases[1])

    def test_inventory_rejects_wrong_corpus_ids(self):
        with patch.object(bench, "inventory_for", return_value=([], {"reason": "wrong IDs"})):
            with self.assertRaisesRegex(ValueError, "v1 corpus inventory"):
                bench.build_cases()

    def test_preflight_not_timed_and_hard_sample_ceiling(self):
        calls = []
        def adapter(case, fixture, timeout):
            self.assertEqual(case.raw, fixture.read_bytes())
            self.assertEqual(0.5, timeout)
            calls.append(case.id)
            # First of 21 attempts per case is preflight, deliberately huge.
            count = calls.count(case.id)
            return success(case, 900_000_000 if count == 1 else (count - 1) * 1_000_000)
        report = bench.run(20, 0.5, adapter)
        self.assertEqual(63, len(calls))
        self.assertEqual(63, report["maximum_subprocess_attempts"])
        self.assertEqual(31.5, report["maximum_subprocess_timeout_seconds"])
        self.assertEqual((60, 60, 60, 0), tuple(report[k] for k in
                         ("requested", "attempted", "successful", "failed")))
        for case in report["cases"]:
            self.assertEqual(10.5, case["median_ms"])
            self.assertEqual(19.0, case["p95_ms"])

    def test_wrong_output_after_preflight_is_a_failed_sample(self):
        calls = {}
        def adapter(case, fixture, timeout):
            count = calls.get(case.id, 0) + 1
            calls[case.id] = count
            if count == 2:
                return replace(success(case, 999_000_000), stdout=b"{}")
            if count == 3:
                return replace(success(case, 999_000_000), returncode=2)
            if count == 4:
                return bench.Observation("timeout")
            return success(case, 2_000_000)
        report = bench.run(4, 1, adapter)
        self.assertEqual(12, report["attempted"])
        self.assertEqual(3, report["successful"])
        self.assertEqual(9, report["failed"])
        self.assertEqual(3, report["timed_out"])
        for case in report["cases"]:
            self.assertEqual({"wrong-output": 1, "nonzero-exit": 1, "timeout": 1}, case["failure_reasons"])
            self.assertEqual(2.0, case["median_ms"])
            self.assertEqual(2.0, case["p95_ms"])

    def test_preflight_failure_skips_only_that_case(self):
        calls = []
        def adapter(case, fixture, timeout):
            calls.append(case.id)
            return bench.Observation("timeout") if case.id == bench.CASE_IDS[0] else success(case)
        report = bench.run(3, .25, adapter)
        self.assertEqual(1, calls.count(bench.CASE_IDS[0]))
        self.assertEqual(1, report["preflight_failures"])
        self.assertEqual(3, report["preflight_attempted"])
        self.assertEqual(2, report["preflight_successful"])
        self.assertEqual(1, report["preflight_timed_out"])
        self.assertEqual(9, report["requested"])
        self.assertEqual(6, report["attempted"])
        self.assertEqual(3, report["not_attempted"])
        self.assertEqual("timeout", report["cases"][0]["preflight"])
        self.assertIsNone(report["cases"][0]["median_ms"])

    def test_protocol_and_clock_failures(self):
        case = bench.build_cases()[0]
        baseline = success(case)
        bad = [
            (replace(baseline, stdout=b'{"years":1,"years":1}'), "invalid-output"),
            (replace(baseline, stdout=b"\xff"), "invalid-output"),
            (replace(baseline, stdout=b'{"years":NaN}'), "invalid-output"),
            (replace(baseline, stdout=baseline.stdout.replace(b'"years": 1', b'"years": true')), "wrong-output"),
            (replace(baseline, stderr=b"warning"), "unexpected-stderr"),
            (replace(baseline, elapsed_ns=-1), "invalid-clock"),
            (replace(baseline, elapsed_ns=True), "invalid-clock"),
            (bench.Observation("launch-error"), "launch-error"),
        ]
        for observation, reason in bad:
            with self.subTest(reason=reason):
                self.assertEqual(reason, bench.classify(case, observation))

    def test_invalid_options_never_invoke_adapter(self):
        for samples, timeout in ((0, 1), (21, 1), (True, 1), (1.0, 1),
                                  (1, 0), (1, 5.1), (1, float("nan")),
                                  (1, float("inf")), (1, True)):
            with self.subTest(samples=samples, timeout=timeout), self.assertRaises(ValueError):
                bench.run(samples, timeout, lambda *args: self.fail("adapter ran"))

    def test_measure_fixed_command_and_monotonic_clock(self):
        case = bench.build_cases()[0]
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "synthetic.json"
            fixture.write_bytes(case.raw)
            with patch.object(bench.time, "monotonic_ns", side_effect=[7, 1_000_007]), patch.object(
                bench.subprocess, "run",
                return_value=subprocess.CompletedProcess([], 0, b"{}", b""),
            ) as invoke:
                observed = bench.measure(case, fixture, .5)
            self.assertEqual(1_000_000, observed.elapsed_ns)
            args, kwargs = invoke.call_args
            self.assertEqual([sys.executable, "-I", "-B", "-X", "utf8", str(bench.CLI),
                              str(fixture), "--years", str(case.years)], args[0])
            self.assertEqual(.5, kwargs["timeout"])
            self.assertTrue(kwargs["capture_output"])
            self.assertFalse(kwargs.get("shell", False))
            self.assertEqual(directory, kwargs["cwd"])
            self.assertEqual(directory, kwargs["env"]["HOME"])

    def test_measure_timeout_and_launch_failure(self):
        case = bench.build_cases()[0]
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "synthetic.json"
            for error, reason in ((subprocess.TimeoutExpired([], .1), "timeout"),
                                  (OSError("launch failed"), "launch-error")):
                with patch.object(bench.subprocess, "run", side_effect=error):
                    self.assertEqual(reason, bench.measure(case, fixture, .1).status)

    def test_cli_exit_codes(self):
        with patch.object(bench, "run", return_value={"failed": 0, "preflight_failures": 0}):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(0, bench.main([]))
        for result in ({"failed": 1, "preflight_failures": 0},
                       {"failed": 0, "preflight_failures": 1}):
            with patch.object(bench, "run", return_value=result), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(1, bench.main([]))
        with patch.object(bench, "run", side_effect=ValueError("inventory")), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(1, bench.main([]))
        for args in (["--samples", "21"], ["--timeout", "nan"], ["--timeout", "6"]):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exit_code:
                bench.main(args)
            self.assertEqual(2, exit_code.exception.code)

    def test_actual_offline_run(self):
        report = bench.run(1, 5)
        self.assertEqual(0, report["preflight_failures"])
        self.assertEqual(0, report["failed"])
        self.assertEqual(3, report["successful"])
        self.assertEqual(["library", "rust", "rss"], report["unsupported"])
        for case in report["cases"]:
            self.assertGreaterEqual(case["median_ms"], 0)
            self.assertEqual(case["median_ms"], case["p95_ms"])


if __name__ == "__main__":
    unittest.main()
