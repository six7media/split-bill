# Split the Bill

One static page that splits a bill with the tip to the exact cent. State and next step: `HANDOFF.md`. Plan: `docs/PLAN.md`. Runbook: `docs/OPERATIONS.md`.

- Setup: `npm ci`, then `npx playwright install chromium firefox` (Playwright is pinned to 1.65.0 to match the work host's browsers)
- Checks: `python3 scripts/run_checks.py` (`--only lint,test` for a subset)
- Browser tests on a deployment: `BASE_URL=<url ending in /> npx playwright test tests/app.spec.ts tests/a11y.spec.ts`
- Release evidence: `python3 scripts/check_release_evidence.py --commit "$(git rev-parse HEAD)"`
