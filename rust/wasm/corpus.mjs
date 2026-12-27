const EXPECTED_SEED = 3967;
const EXPECTED_DIGEST =
  "c07d934c361274c19618c76cc4e5fb1668f110ce6c17de19988e7e12a6803b1d";

const FIXED_IDS = [
  "empty", "exact-byte-limit", "over-byte-limit", "duplicate-key",
  "invalid-utf8", "utf8-bom", "malformed-json", "decimal-integer",
  "exponent-integer", "boolean-amount", "string-amount", "null-amount",
  "zero-amount", "extra-field", "missing-field", "unsupported-currency",
  "unsupported-kind", "non-array", "non-object-row", "negative-amount",
  "over-amount-limit", "max-rows-and-amount-1y",
  "max-rows-and-amount-3y", "over-row-limit",
  "currency-and-unknown-1y", "currency-and-unknown-3y",
  "escaped-duplicate-key", "negative-zero",
];

const LABELS = [
  "original", "reversed", "eur-only",
  "chf-only", "unknown-to-zero",
];

const EXPECTED_IDS = [...FIXED_IDS];

for (let bank = 0; bank < 16; bank++) {
  for (const label of LABELS) {
    for (const years of [1, 3]) {
      EXPECTED_IDS.push(
        `seed-${String(bank).padStart(2, "0")}-${label}-${years}y`
      );
    }
  }
}

function require(condition, message) {
  if (!condition) throw new Error(message);
}

async function sha256(bytes) {
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest),
    b => b.toString(16).padStart(2, "0")).join("");
}

export async function validateCorpus(corpus) {
  require(corpus.format === "budget-raw-corpus", "Invalid format");
  require(corpus.version === 2, "Invalid corpus version");
  require(corpus.seed === EXPECTED_SEED, "Invalid corpus seed");
  require(corpus.harness_error === null, "Exporter harness error");
  require(corpus.expected_seeded_sha256 === EXPECTED_DIGEST,
    "Invalid declared seeded digest");

  require(corpus.total === 188, "Invalid corpus total");
  require(Array.isArray(corpus.cases), "Missing corpus cases");
  require(corpus.cases.length === EXPECTED_IDS.length,
    "Invalid inventory size");

  const seededLines = [];
  const validated = [];

  for (let i = 0; i < EXPECTED_IDS.length; i++) {
    const c = corpus.cases[i];

    require(c.id === EXPECTED_IDS[i],
      `Ordered inventory mismatch at ${i}`);

    const years = c.id.endsWith("-3y") ? 3 : 1;
    require(c.years === years, `Duration mismatch: ${c.id}`);

    const decoded = atob(c.raw_base64);
    require(btoa(decoded) === c.raw_base64,
      `Noncanonical base64: ${c.id}`);

    const raw = Uint8Array.from(decoded, ch => ch.charCodeAt(0));

    require(raw.length === c.bytes, `Byte length mismatch: ${c.id}`);

    const hash = await sha256(raw);
    require(hash === c.raw_sha256, `Raw hash mismatch: ${c.id}`);

    if (c.id.startsWith("seed-")) {
      seededLines.push(`${c.id}:${hash}\n`);
    }

    validated.push({ ...c, raw });
  }

  require(seededLines.length === 160, "Invalid seeded inventory");

  const observed = await sha256(
    new TextEncoder().encode(seededLines.join(""))
  );

  require(observed === EXPECTED_DIGEST,
    "Seeded byte digest mismatch");

  return validated;
}
