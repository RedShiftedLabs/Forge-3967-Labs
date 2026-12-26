from pathlib import Path
import json
import unittest

from budget_lab import estimate, unique_object


VECTORS = Path(__file__).parent / "fixtures" / "budget_vectors.json"


class BudgetVectorTest(unittest.TestCase):
    def test_shared_vectors(self):
        with VECTORS.open(encoding="utf-8") as file:
            cases = json.load(file, object_pairs_hook=unique_object)

        self.assertIsInstance(cases, list)
        self.assertGreaterEqual(len(cases), 12)

        seen_ids = set()
        seen_inputs = set()

        for case in cases:
            case_id = case["id"]
            self.assertIsInstance(case_id, str)
            self.assertTrue(case_id)
            self.assertNotIn(case_id, seen_ids)
            seen_ids.add(case_id)

            serialized_input = json.dumps(case["input"], sort_keys=True)
            self.assertNotIn(serialized_input, seen_inputs)
            seen_inputs.add(serialized_input)

            with self.subTest(case=case_id):
                self.assertEqual(set(case["input"]), {"rows", "years"})
                rows = case["input"]["rows"]
                years = case["input"]["years"]

                if case["outcome"] == "reject":
                    self.assertIsNone(case.get("expected"))
                    with self.assertRaises(ValueError):
                        estimate(rows, years)

                elif case["outcome"] == "pass":
                    result = estimate(rows, years)
                    self.assertEqual(
                        json.dumps(result, sort_keys=True),
                        json.dumps(case["expected"], sort_keys=True),
                    )
                    self.assertEqual(
                        list(result["currencies"]),
                        list(case["expected"]["currencies"]),
                    )

                else:
                    self.fail(f"Invalid outcome: {case['outcome']}")


if __name__ == "__main__":
    unittest.main()
