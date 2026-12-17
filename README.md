# Split the Bill

Split a restaurant bill with the tip, between any number of people, to the exact cent. One static page; nothing is sent or stored.

- Demo: https://six7.pw/split/
- Production: https://split.six7media.net/ (after release)

```bash
npm ci
npm run dev          # http://127.0.0.1:5173
npm test             # unit tests
npm run build && npx playwright test   # browser tests against the preview build
python3 scripts/run_checks.py          # every configured check
```

See `docs/PLAN.md` and `docs/OPERATIONS.md`. Licensed GPL-3.0-or-later.
