"""Independent synthetic expectations and negative verification controls."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from document_evidence import (
    InvalidInput, MAX_DOCUMENTS, MAX_INPUT_BYTES, MAX_LINE_CHARS,
    MAX_LINES, extract, load_json, verify,
)

HERE = Path(__file__).resolve().parent
SOURCE = json.loads((HERE / "fixtures/input.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((HERE / "fixtures/expected.json").read_text(encoding="utf-8"))


def result_field(result, record, field):
    return next(row for row in result["records"] if row["record"] == record)["fields"][field]


def one_doc(lines):
    return {"version": 1, "documents": [
        {"id": "d1", "record": "r1", "kind": "invoice", "lines": lines}
    ]}


class EvidenceTests(unittest.TestCase):
    def test_hand_specified_fixture(self):
        self.assertEqual(len(SOURCE["documents"]), 12)
        self.assertEqual(extract(SOURCE), EXPECTED)
        self.assertTrue(verify(SOURCE, EXPECTED))

    def test_omitted_contradiction_cannot_claim_first_value(self):
        proposed = copy.deepcopy(EXPECTED)
        field = result_field(proposed, "inv-b", "total_minor")
        field["evidence"].pop()  # First authentic line remains.
        field.update(state="found", value=500)
        self.assertFalse(verify(SOURCE, proposed))

    def test_conflict_without_second_citation_is_not_complete(self):
        proposed = copy.deepcopy(EXPECTED)
        result_field(proposed, "inv-b", "currency")["evidence"].pop()
        self.assertFalse(verify(SOURCE, proposed))

    def test_duplicate_supporting_lines_are_not_optional(self):
        proposed = copy.deepcopy(EXPECTED)
        result_field(proposed, "inv-a", "currency")["evidence"].pop()
        self.assertFalse(verify(SOURCE, proposed))

    def test_invented_source_and_out_of_range_citations(self):
        for key, value in (("document_id", "imaginary"), ("line_start", 99),
                           ("line_end", 99), ("line_start", 0),
                           ("line_end", True), ("line_start", 1.0)):
            with self.subTest(key=key, value=value):
                proposed = copy.deepcopy(EXPECTED)
                result_field(proposed, "inv-a", "date")["evidence"][0][key] = value
                self.assertFalse(verify(SOURCE, proposed))

    def test_wrong_but_existing_line_is_rejected(self):
        proposed = copy.deepcopy(EXPECTED)
        result_field(proposed, "inv-a", "date")["evidence"][0].update(
            line_start=3, line_end=3, text="currency: EUR")
        self.assertFalse(verify(SOURCE, proposed))

    def test_altered_text_or_value_is_rejected(self):
        for key, value in (("text", "total_minor: 1300"), ("text", "total_minor: 1200 ")):
            proposed = copy.deepcopy(EXPECTED)
            result_field(proposed, "inv-a", "total_minor")["evidence"][0][key] = value
            self.assertFalse(verify(SOURCE, proposed))
        proposed = copy.deepcopy(EXPECTED)
        result_field(proposed, "inv-a", "total_minor")["value"] = 1300
        self.assertFalse(verify(SOURCE, proposed))

    def test_source_changed_or_truncated(self):
        for change in ("change", "truncate"):
            source = copy.deepcopy(SOURCE)
            if change == "change":
                source["documents"][0]["lines"][3] = "total_minor: 1201"
            else:
                source["documents"].pop(3)
            self.assertFalse(verify(source, EXPECTED))

    def test_false_missing_review_and_conflict_are_rejected(self):
        for record, field, false_state in (
            ("inv-a", "date", "missing"),
            ("inv-c", "date", "missing"),
            ("inv-c", "total_minor", "review"),
            ("inv-b", "currency", "review"),
        ):
            with self.subTest(state=false_state):
                proposed = copy.deepcopy(EXPECTED)
                result_field(proposed, record, field).update(state=false_state, value=None)
                self.assertFalse(verify(SOURCE, proposed))

    def test_zero_not_false_and_review_required(self):
        proposed = copy.deepcopy(EXPECTED)
        result_field(proposed, "inv-d", "total_minor")["value"] = False
        self.assertFalse(verify(SOURCE, proposed))
        proposed = copy.deepcopy(EXPECTED)
        proposed["human_review_required"] = False
        self.assertFalse(verify(SOURCE, proposed))

    def test_candidate_order_and_extra_keys(self):
        proposed = copy.deepcopy(EXPECTED)
        result_field(proposed, "inv-b", "currency")["evidence"].reverse()
        self.assertFalse(verify(SOURCE, proposed))
        proposed = copy.deepcopy(EXPECTED)
        proposed["approved"] = True
        self.assertFalse(verify(SOURCE, proposed))

    def test_state_precedence_and_ambiguity(self):
        source = one_doc(["currency: EUR", "currency: $", "total_minor: 0"])
        fields = extract(source)["records"][0]["fields"]
        self.assertEqual((fields["currency"]["state"], fields["currency"]["value"]), ("review", None))
        self.assertEqual(fields["total_minor"]["value"], 0)
        self.assertEqual(fields["date"]["state"], "missing")
        source["documents"][0]["lines"].append("currency: CHF")
        field = extract(source)["records"][0]["fields"]["currency"]
        self.assertEqual((field["state"], field["value"], len(field["evidence"])),
                         ("conflict", None, 3))

    def test_date_currency_number_grammar_and_nonfield_text(self):
        for line, field, expected in (
            ("date: 2027-02-29", "date", "review"),
            ("date: 2028-02-29", "date", "found"),
            ("date: 2027-2-3", "date", "review"),
            ("currency: usd", "currency", "review"),
            ("currency: USD", "currency", "found"),
            ("total_minor: 1.00", "total_minor", "review"),
            ("total_minor: 01", "total_minor", "review"),
            ("total_minor: 999999999", "total_minor", "found"),
            ("total_minor: 1000000000", "total_minor", "review"),
            ("total_minor: ", "total_minor", "review"),
            ("Total_minor: 10", "total_minor", "missing"),
            ("unrelated: currency: EUR", "currency", "missing"),
        ):
            with self.subTest(line=line):
                self.assertEqual(extract(one_doc([line]))["records"][0]["fields"][field]["state"], expected)


class EnvelopeTests(unittest.TestCase):
    def test_duplicate_document_and_mixed_record_kind(self):
        source = copy.deepcopy(SOURCE)
        source["documents"][1]["id"] = source["documents"][0]["id"]
        with self.assertRaises(InvalidInput):
            extract(source)
        source = copy.deepcopy(SOURCE)
        source["documents"][1]["kind"] = "order"
        with self.assertRaises(InvalidInput):
            extract(source)

    def test_strict_shapes_and_no_path_references(self):
        for source in (
            {"version": True, "documents": SOURCE["documents"]},
            {"version": 2, "documents": SOURCE["documents"]},
            {"version": 1, "documents": []},
            {"version": 1, "documents": SOURCE["documents"], "path": "outside.json"},
            {"version": 1, "documents": [{"id": "d1", "record": "r1", "kind": "invoice", "path": "outside.txt"}]},
            {"version": 1, "documents": [{"id": "../d1", "record": "r1", "kind": "invoice", "lines": ["date: 2027-01-01"]}]},
        ):
            with self.subTest(source=source):
                with self.assertRaises(InvalidInput):
                    extract(source)

    def test_document_and_line_limits(self):
        source = one_doc(["x"] * MAX_LINES)
        source["documents"] = [
            dict(source["documents"][0], id=f"d{i}", record=f"r{i}")
            for i in range(MAX_DOCUMENTS)
        ]
        self.assertEqual(len(extract(source)["records"]), MAX_DOCUMENTS)
        source["documents"].append({"id": "extra", "record": "r0",
                                    "kind": "invoice", "lines": ["x"]})
        with self.assertRaises(InvalidInput):
            extract(source)
        with self.assertRaises(InvalidInput):
            extract(one_doc(["x"] * (MAX_LINES + 1)))

    def test_printable_lines_and_character_limit(self):
        extract(one_doc(["", "é" * MAX_LINE_CHARS]))
        for bad in ("x" * (MAX_LINE_CHARS + 1), "a\nb", "a\x00b", "\ud800", 5):
            with self.subTest(bad=repr(bad)):
                with self.assertRaises(InvalidInput):
                    extract(one_doc([bad]))

    def test_byte_limit_and_utf8(self):
        with self.assertRaises(InvalidInput):
            load_json(b" " * (MAX_INPUT_BYTES + 1), MAX_INPUT_BYTES)
        for raw in (b'{"x":"\xff"}', b'{"version":1', b'{"n":NaN}', b'{"n":1.2}'):
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidInput):
                    load_json(raw, MAX_INPUT_BYTES)

    def test_duplicate_json_keys_including_escaped_and_nested(self):
        for raw in (b'{"version":1,"version":1}', b'{"x":{"id":"a","i\\u0064":"b"}}'):
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidInput):
                    load_json(raw, MAX_INPUT_BYTES)

    def test_embedded_input_size_limit(self):
        source = {"version": 1, "documents": [
            {"id": f"d{i}", "record": "r", "kind": "invoice",
             "lines": ["😀" * MAX_LINE_CHARS] * MAX_LINES}
            for i in range(MAX_DOCUMENTS)
        ]}
        with self.assertRaises(InvalidInput):
            extract(source)


class CLITests(unittest.TestCase):
    def run_cli(self, command, data):
        return subprocess.run(
            [sys.executable, str(HERE / "document_evidence.py"), command],
            input=data, capture_output=True, timeout=10, check=False,
        )

    def test_extract_is_deterministic_and_matches_fixture(self):
        raw = (HERE / "fixtures/input.json").read_bytes()
        first = self.run_cli("extract", raw)
        second = self.run_cli("extract", raw)
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stderr, b"")
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(json.loads(first.stdout), EXPECTED)

    def test_verify_exit_codes(self):
        def request(result):
            return json.dumps({"input": SOURCE, "result": result}).encode()
        valid = self.run_cli("verify", request(EXPECTED))
        self.assertEqual(valid.returncode, 0)
        self.assertEqual(json.loads(valid.stdout), {"verified": True, "human_review_required": True})
        altered = copy.deepcopy(EXPECTED)
        field = result_field(altered, "inv-b", "total_minor")
        field["evidence"].pop()
        field.update(state="found", value=500)
        invalid = self.run_cli("verify", request(altered))
        self.assertEqual(invalid.returncode, 1)
        self.assertEqual(json.loads(invalid.stdout), {"verified": False, "human_review_required": True})
        malformed = self.run_cli("verify", b'{"input":')
        self.assertEqual(malformed.returncode, 2)
        self.assertEqual(json.loads(malformed.stdout)["error"], "invalid_input")

    def test_cli_rejects_oversize_invalid_utf8_duplicate_keys(self):
        for raw in (b" " * (MAX_INPUT_BYTES + 1), b'\xff',
                    b'{"version":1,"version":1}'):
            with self.subTest(length=len(raw)):
                run = self.run_cli("extract", raw)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(json.loads(run.stdout),
                                 {"error": "invalid_input", "human_review_required": True})
                self.assertEqual(run.stderr, b"")


if __name__ == "__main__":
    unittest.main()
