# Contribution guide / Guide de contribution

French or English welcome. Keep changes small and explain the use case.
Use synthetic or generated fixtures only. Do not paste real invoices, names, keys, private network details, or files from an employer or client. Do not import code or assets lacking redistribution rights.

## Fork workflow
1. Fork the public repo.
2. Clone your fork and create a branch (Git SHA-256 compatibility requires Git 2.30 or newer; use a recent Git).
3. Run `python3 -m unittest discover -s tests -v` from the repository root. Add failing regression cases for changes in behavior.
4. Update README/ROADMAP if relevant. Open a PR with motivation, scope, tests run, limitations and dependency/license changes.
5. Keep all submitted contributions under the MIT terms; retain copyright and upstream attribution for any compatible dependencies. Use only your own authorized work.

We welcome independent review and bug reproduction. No paid work, access rights, affiliation or merge is promised. Security concerns involving private or sensitive information should be reported via the official website contact route, not pasted into public issues.

## Review gates
- Preserve integer minor units, currency separation, known/unknown distinction.
- No external calls required for the lab, no tracking or hidden network access.
- Tests must cover boundaries, invalid state and expected results, not just happy paths.
- Document test limitations; a UI mockup is not production proof.
