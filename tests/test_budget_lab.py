from pathlib import Path
import json
import subprocess
import sys
import unittest

from budget_lab import estimate, unique_object


def row(currency="EUR", kind="one_time", minor=100):
    return {"currency": currency, "kind": kind, "minor": minor}


class BudgetLabTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(estimate([], 1), {"years": 1, "currencies": {}})

    def test_one_and_three_years(self):
        rows = [row(minor=1000), row(kind="monthly", minor=50)]
        self.assertEqual(estimate(rows, 1)["currencies"]["EUR"]["known_total_minor"], 1600)
        self.assertEqual(estimate(rows, 3)["currencies"]["EUR"]["known_total_minor"], 2800)

    def test_no_currency_conversion(self):
        out = estimate([row(minor=100), row(currency="CHF", minor=200)], 1)
        self.assertEqual(out["currencies"]["EUR"]["known_total_minor"], 100)
        self.assertEqual(out["currencies"]["CHF"]["known_total_minor"], 200)
        self.assertEqual(set(out), {"years", "currencies"})

    def test_unknown_is_not_zero(self):
        out = estimate([row(minor=0), row(kind="monthly", minor=None)], 1)["currencies"]["EUR"]
        self.assertEqual(out["known_total_minor"], 0)
        self.assertEqual(out["unknown_monthly"], 1)
        self.assertFalse(out["complete"])
        self.assertTrue(estimate([row(minor=0)], 1)["currencies"]["EUR"]["complete"])

    def test_reject_invalid_years(self):
        for years in [True, 0, 2, "3", 1.0]:
            with self.subTest(years=years), self.assertRaises(ValueError):
                estimate([], years)

    def test_reject_invalid_amounts(self):
        for amount in [True, -1, 1.5, "10", 10**9 + 1]:
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                estimate([row(minor=amount)], 1)

    def test_reject_unknown_currency_and_kind(self):
        for item in [row(currency="USD"), row(currency=[]), row(kind="weekly"), row(kind=[])]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                estimate([item], 1)

    def test_reject_shape_and_size(self):
        for value in [{}, None, [12], [{"currency":"CHF"}], [dict(row(), secret="x")], [row()]*1001]:
            with self.subTest(value=type(value).__name__), self.assertRaises(ValueError):
                estimate(value, 1)

    def test_no_duplicate_keys(self):
        with self.assertRaises(ValueError):
            unique_object([("minor",1),("minor",2)])

    def test_max_bound(self):
        out = estimate([row(kind="monthly", minor=10**9)] * 1000, 3)
        self.assertEqual(out["currencies"]["EUR"]["known_total_minor"], 36_000_000_000_000)

    def test_cli_fixture(self):
        root = Path(__file__).resolve().parents[1]
        p = subprocess.run([sys.executable, str(root/"budget_lab.py"), str(root/"examples/synthetic.json"), "--years", "3"],
                           capture_output=True, check=True, text=True)
        value = json.loads(p.stdout)
        self.assertEqual(value["currencies"]["EUR"]["known_total_minor"], 30000)
        self.assertFalse(value["currencies"]["CHF"]["complete"])


if __name__ == "__main__":
    unittest.main()
