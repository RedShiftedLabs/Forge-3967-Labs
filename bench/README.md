# Bounded offline budget CLI timing / Mesure CLI hors ligne

This first tranche of [issue #14](https://github.com/suvorovpravda/Forge-3967-Labs/issues/14)
measures fresh Python CLI processes on synthetic data. It does not measure library
calls, native Rust, RSS, WASM, a real budget, or a production system. It does not
change the budget engine or the conformance corpus.

From the repository root (Python standard library only, no network):

```sh
python3 -B bench/cli_timing.py --samples 5 --timeout 1
python3 -B -m unittest discover -s tests -p test_cli_timing.py -v
```

## Fixed workloads / Charges fixes

The small and maximum workloads are selected by stable ID from the existing v1
raw conformance inventory, using its independently specified expected JSON.
The middle workload is a separate deterministic synthetic array, not an addition
to that conformance corpus. It repeats 25 blocks of four fictional rows: EUR
one-time 7, EUR monthly 3, CHF one-time 11, CHF monthly null. At three years,
EUR has one-time 175 and monthly 75, so its known total is 175 + 36 × 75 = 2875,
with zero unknowns and complete=true. CHF has one-time 275, zero known monthly,
25 unknown monthly rows, known total 275 and complete=false. The currencies are
never combined; null is not zero.

| ID | Rows | Years | Bytes |
| --- | ---: | ---: | ---: |
| currency-and-unknown-1y | 4 | 1 | 190 |
| synthetic-medium-100 | 100 | 3 | 4751 |
| max-rows-and-amount-3y | 1000 | 3 | 55001 |

The maximum case contains 1000 known EUR monthly rows of 10^9 minor units; its
known total over three years is 36 × 10^12. This is the documented row and
per-row amount maximum, not the separate 256 KiB raw input limit.

The ordered inventory digest is
`dd060e2989b77d64a6956ad85e8cc0fb808647e75b0acf3c8539b4722ed56393`
(SHA-256 of the compact, sorted-key canonical JSON identity object for each
case, one LF after each object). Each identity includes ID, duration, raw byte
count, raw SHA-256 and canonical expected-output SHA-256. The program checks
the compiled-in digest before launching any process and reports the identities
so changed fixture bytes or expectations cannot silently enter a benchmark.
The v1 inventory itself is checked by its existing ordered ID contract.

## Measurement and bounds / Méthode et limites

- Exactly one unmeasured correctness preflight per fixed case. If it fails,
  no timed process is started for that case. Every timed process must also
  exit zero, emit no stderr and match the complete canonical independently
  expected JSON (duplicate output keys and non-finite values are rejected).
- The current interpreter runs only the known repository `budget_lab.py`
  with `-I -B -X utf8`, no shell, on a temporary synthetic fixture. Wall
  timing uses `time.monotonic_ns()` around process execution, including
  interpreter startup, CLI file reading, parsing, calculation and captured
  output. Fixture setup and result validation are outside the interval.
- Requested samples are integers 1–20 per case (default 5). The timeout
  is 0.05–5 seconds per subprocess (default 1). Three fixed cases, at most
  63 process attempts including preflights, hence a maximum of 315 seconds
  of configured subprocess timeout allowance, plus finite process creation,
  cleanup and host scheduling overhead. There is no retry or repeated warm-up.
  This is not a hard real-time deadline.
- JSON reports requested, attempted, successful, failed and not-attempted
  timed samples, timeout counts, reason tallies and separate preflight
  outcomes/counts. Wrong output, nonzero exit, invalid output, launch error
  or timeout never contributes a timing sample. Median and p95 use only
  successful measured durations, expressed in milliseconds; nearest-rank
  p95 is the sorted sample at 1-based rank ceil(0.95 × n). With no successful
  samples both are null. A failed preflight or timed sample exits 1, as does
  an inventory/setup error; invalid options exit 2; full success exits 0.

## Actual local example / Exemple local mesuré

Observed on Linux, Git 2.56.1, CPython 3.12.16 and 3.13.5, each running the
same three cases with `--samples 5 --timeout 1`. Commands shown above
for 3.12.16; substitute `python3.13` for `python3` for the second run.
Both had 3/3 successful preflights, 15 requested and attempted timed samples,
15 successful, 0 failed, 0 timeouts and 0 not attempted.

| Runtime | Case | Successful n | Median (ms) | p95 (ms) |
| --- | --- | ---: | ---: | ---: |
| CPython 3.12.16 | small | 5 | 57.401 | 59.231 |
| CPython 3.12.16 | medium | 5 | 50.766 | 68.171 |
| CPython 3.12.16 | maximum rows/amount | 5 | 50.085 | 58.770 |
| CPython 3.13.5 | small | 5 | 48.284 | 50.591 |
| CPython 3.13.5 | medium | 5 | 47.416 | 58.071 |
| CPython 3.13.5 | maximum rows/amount | 5 | 36.097 | 36.474 |

These small sample measurements include subprocess startup and shared-host
scheduling variation (with five samples, nearest-rank p95 is the maximum).
They are examples of actual report output, not a speed ranking, threshold,
memory measurement, cross-platform or production performance claim. Run again
locally to measure your environment. Library, Rust and RSS are explicitly
unsupported; no hosted CI, downloads, dependency or engine changes.

**FR** — Les trois charges, leur oracle indépendant et les limites d'exécution
sont fixes. Chaque processus est vérifié, et seuls les résultats corrects
contribuent aux durées (médiane et p95 au rang supérieur). Les mesures ci-dessus
sont des observations locales, pas une garantie de vitesse. Les appels de
bibliothèque, Rust, WASM, la mémoire RSS et la qualification multiplateforme
restent hors de cette première tranche.
