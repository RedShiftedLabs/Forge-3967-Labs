import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { bind } from "./bridge.mjs";

const binary = readFileSync(new URL(
  "../target/wasm32-unknown-unknown/release/examples/budget_wasm.wasm", import.meta.url,
));
const estimate = await bind(binary);
const vectors = JSON.parse(
  readFileSync(new URL("../../tests/fixtures/budget_vectors.json", import.meta.url), "utf8"),
  (key, value, context) => {
    // Preserve 1.0 versus 1, even though JS numbers alone cannot.
    if (typeof value === "number" && (key === "minor" || key === "years")) {
      if (!Number.isInteger(value) || context.source !== String(value)) {
        return JSON.rawJSON(context.source);
      }
    }
    return value;
  },
);
const corpus = JSON.parse(readFileSync(0, "utf8"));
assert.equal(corpus.format, "budget-raw-corpus");
assert.equal(corpus.version, 2);
assert.equal(corpus.harness_error, null);
assert.equal(corpus.total, 188);

function replay(label, cases, count, decode) {
  assert.equal(cases.length, count);
  assert.equal(new Set(cases.map(c => c.id)).size, count);
  let accepted = 0;
  for (const c of cases) {
    const [raw, years, outcome, expected] = decode(c);
    const actual = estimate(raw, years);
    assert.equal(actual === null ? "reject" : "pass", outcome, c.id);
    assert.deepEqual(actual, expected, c.id);
    if (actual !== null) accepted++;
    console.log(label, c.id, outcome);
  }
  console.log(label, count, "matched,", accepted, "accepted,", count - accepted, "rejected");
}

replay("decoded", vectors, 24, c => [
  Buffer.from(JSON.stringify(c.input.rows)), c.input.years, c.outcome, c.expected,
]);
replay("raw-v2", corpus.cases, 188, c => {
  const raw = Buffer.from(c.raw_base64, "base64");
  assert.equal(raw.length, c.bytes, c.id);
  assert.equal(createHash("sha256").update(raw).digest("hex"), c.raw_sha256, c.id);
  return [raw, c.years, c.expected, c.expected_output];
});
