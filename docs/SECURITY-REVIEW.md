# Threat model and security review

Review status: complete

- Reviewed: the release that first deploys to `https://six7.pw/split/`; Claude Code, 2026-12-16 (-06:00). First review.
- Reviewed: v0.3.0 for production at `https://split.six7media.net/`; Claude Code, 2026-12-16 (-06:00). The Copy summary button writes only to the clipboard, on a click.

## Triggers present

- [x] Internet-facing deployment (`internet-facing`)

None of the others: no accounts, personal data, uploads, payments, AI, API, background jobs or admin.

## System model

Static files served read-only by nginx in a rootless container behind the shared Caddy edge. All arithmetic runs in the visitor's browser and nothing is sent back. Actors: anonymous visitors. Third parties and secrets: none. Entry points: `GET /split/*` (production: `GET /*`) and the form fields, read in the browser.

## Threats and controls

| Entry point / asset | Threat | Control | Verified by | Status |
|---|---|---|---|---|
| Form fields | Script injection | Parsed by strict regular expressions into numbers; output written with `textContent`, never `innerHTML` | Search of `src/`, unit and browser tests | Met |
| Page content | Injected or third-party script | Content-Security-Policy allows only the site's own files | Built page; browser tests run under it | Met |
| Static server | Reading files outside the site | Only the built `dist/` is in the image; unknown paths give 404 | `/split/.git/config` returns 404 | Met |
| Page | Framed by another site | `frame-ancestors 'none'` and `X-Frame-Options: DENY` | `site_baseline.py` on the live URL | Met |
| Container | Escape or privilege gain | Non-root user, read-only root, dropped capabilities, no new privileges, memory and process limits, loopback port | Container run locally with the same flags | Met |
| Build | Tampered dependency or action | Lockfile, images pinned by digest, actions pinned by commit | `Containerfile`, workflow | Met |
| Shared origin `six7.pw` | Another demo reads this one's data | It stores nothing | Search of `src/` | Met |

Not applicable: SSRF, redirects, uploads, deserialization, sessions, CSRF, authorization, rate limits (static files; the edge handles load).

## Findings

None open on 2026-12-16 for v0.3.0 (`380a3842f02b`): `secret-scan`, `dependency-scan` and `sast` pass, and Trivy finds no high or critical issue in the container image (Alpine 3.24.4). The production release adds the route `https://split.six7media.net/`, which serves the same image at the domain root.
