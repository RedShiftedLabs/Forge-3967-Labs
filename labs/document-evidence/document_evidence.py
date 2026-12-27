"""Offline educational extraction and complete-evidence verification (MIT)."""

import argparse
from datetime import date
import json
import re
import sys

VERSION = 1
MAX_INPUT_BYTES = 128 * 1024
MAX_VERIFY_BYTES = 512 * 1024
MAX_DOCUMENTS = 20
MAX_LINES = 24
MAX_LINE_CHARS = 160
MAX_NUMBER = 999_999_999
IDENTIFIER = re.compile(r"[a-z][a-z0-9-]{0,23}")
ITEM = re.compile(r"[A-Z][A-Z0-9-]{0,23}")
INTEGER = re.compile(r"0|[1-9][0-9]{0,8}")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
FIELDS = {
    "invoice": ("date", "currency", "total_minor"),
    "order": ("date", "item", "quantity"),
    "inventory": ("date", "item", "quantity"),
}


class InvalidInput(ValueError):
    """The envelope is outside the supported contract."""


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidInput("duplicate JSON key")
        obj[key] = value
    return obj


def reject_number(_):
    raise InvalidInput("only JSON integers are supported")


def load_json(raw, limit):
    if len(raw) > limit:
        raise InvalidInput("byte limit exceeded")
    try:
        return json.loads(
            raw.decode("utf-8", errors="strict"),
            object_pairs_hook=unique_object,
            parse_float=reject_number,
            parse_constant=reject_number,
        )
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise InvalidInput("invalid UTF-8 or JSON envelope") from exc


def exact_keys(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise InvalidInput("unexpected object shape")


def valid_identifier(value):
    return type(value) is str and IDENTIFIER.fullmatch(value) is not None


def validate_input(envelope):
    exact_keys(envelope, ("version", "documents"))
    if type(envelope["version"]) is not int or envelope["version"] != VERSION:
        raise InvalidInput("unsupported input version")
    documents = envelope["documents"]
    if type(documents) is not list or not 1 <= len(documents) <= MAX_DOCUMENTS:
        raise InvalidInput("invalid document count")
    ids = set()
    kinds = {}
    for doc in documents:
        exact_keys(doc, ("id", "record", "kind", "lines"))
        if not valid_identifier(doc["id"]) or not valid_identifier(doc["record"]):
            raise InvalidInput("invalid document or record identifier")
        if doc["id"] in ids:
            raise InvalidInput("duplicate document identifier")
        ids.add(doc["id"])
        kind = doc["kind"]
        if type(kind) is not str or kind not in FIELDS:
            raise InvalidInput("unknown document kind")
        if kinds.setdefault(doc["record"], kind) != kind:
            raise InvalidInput("mixed document kinds in one record")
        lines = doc["lines"]
        if type(lines) is not list or not 1 <= len(lines) <= MAX_LINES:
            raise InvalidInput("invalid line count")
        for line in lines:
            if (
                type(line) is not str
                or len(line) > MAX_LINE_CHARS
                or (line and not line.isprintable())
            ):
                raise InvalidInput("invalid text line")
    compact = json.dumps(envelope, separators=(",", ":"), ensure_ascii=False)
    if len(compact.encode("utf-8")) > MAX_INPUT_BYTES:
        raise InvalidInput("embedded input byte limit exceeded")
    return documents


def parse_value(field, raw):
    value = raw.strip(" ")
    if field == "currency":
        return value if value in ("EUR", "CHF", "USD") else None
    if field == "date":
        if not ISO_DATE.fullmatch(value):
            return None
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return None
    if field in ("quantity", "total_minor"):
        if INTEGER.fullmatch(value):
            number = int(value)
            if number <= MAX_NUMBER:
                return number
        return None
    if field == "item":
        return value if ITEM.fullmatch(value) else None
    return None


def field_result(field, documents):
    evidence = []
    values = set()
    ambiguous = False
    prefix = field + ":"
    for doc in documents:
        for number, text in enumerate(doc["lines"], 1):
            if not text.startswith(prefix):
                continue
            value = parse_value(field, text[len(prefix):])
            evidence.append({
                "document_id": doc["id"],
                "line_start": number,
                "line_end": number,
                "text": text,
            })
            if value is None:
                ambiguous = True
            else:
                values.add(value)
    if len(values) > 1:
        state = "conflict"
    elif ambiguous:
        state = "review"
    elif not evidence:
        state = "missing"
    else:
        state = "found"
    return {
        "state": state,
        "value": next(iter(values)) if state == "found" else None,
        "evidence": evidence,
    }


def extract(envelope):
    documents = validate_input(envelope)
    groups = {}
    for doc in documents:
        groups.setdefault(doc["record"], []).append(doc)
    records = []
    for record, docs in groups.items():
        kind = docs[0]["kind"]
        records.append({
            "record": record,
            "kind": kind,
            "fields": {field: field_result(field, docs) for field in FIELDS[kind]},
        })
    return {"version": VERSION, "human_review_required": True, "records": records}


def canonical(value):
    # Canonical comparison is type-sensitive: JSON true is not integer 1.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def verify(envelope, proposed):
    # Re-enumerate every matching line, not just the lines in proposed.
    # Equality includes all evidence, state, order, values and review flag.
    expected = extract(envelope)
    try:
        return canonical(expected) == canonical(proposed)
    except (TypeError, ValueError, RecursionError):
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("extract", "verify"))
    args = parser.parse_args(argv)
    limit = MAX_INPUT_BYTES if args.command == "extract" else MAX_VERIFY_BYTES
    try:
        envelope = load_json(sys.stdin.buffer.read(limit + 1), limit)
        if args.command == "extract":
            output = extract(envelope)
            success = True
        else:
            exact_keys(envelope, ("input", "result"))
            success = verify(envelope["input"], envelope["result"])
            output = {"verified": success, "human_review_required": True}
    except InvalidInput:
        print(canonical({"error": "invalid_input", "human_review_required": True}))
        return 2
    sys.stdout.buffer.write(
        json.dumps(output, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8") + b"\n"
    )
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
