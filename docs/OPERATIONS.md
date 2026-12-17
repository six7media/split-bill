# Operations runbook

- **Demo:** `https://six7.pw/split/` on Mognet-Central. Push to `main`; the demo deployer waits for the GitHub Actions job `checks`, builds the `Containerfile`, restarts and probes `/split/healthz`. First registration (once, from the Lindblum checkout): `tools/lindblum demo add split --repo six7media/split-bill --checks checks`.
- **Production:** `https://split.six7media.net/` on Chocobo-Forest, from a signed release: `tools/lindblum release prepare split <version> --repo <this checkout>`, the owner's go, `release sign`, `release promote`. `deploy/production.json` is what runs there.
- **Rollback:** demo, automatic on a failed build or probe, otherwise `git revert` and push. Production: `tools/lindblum release rollback split`.
- **Configuration:** `PORT` and `LINDBLUM_BASE_PATH` only. No secrets, no data, nothing to back up.
- **Local container:** `podman build -t localhost/split-bill .` then `podman run --rm --read-only -p 127.0.0.1:8080:8080 localhost/split-bill` and open `http://127.0.0.1:8080/split/`.
- **Checks on a deployment:** `BASE_URL=https://six7.pw/split/ npx playwright test tests/app.spec.ts tests/a11y.spec.ts`, `python3 scripts/site_baseline.py --url https://six7.pw/split/ --demo`, `node tests/load/visitors.mjs https://six7.pw/split/`.
