# Handoff

- **State:** v0.3.0 live in production at `https://split.six7media.net/` (signed tag v0.3.0, owner's go "go split 0.3.0", 2026-12-16 23:16 -06:00) and on the demo `https://six7.pw/split/`. Repository public.
- **Rounds:** v0.1.0 live tests found decimal commas read 100x too big and pasted receipt lines refused; v0.2.0 fixed both (60/60 simulated visitors right); v0.3.0 added Copy summary (80/80 right, 3,000/3,000 requests OK).
- **Next:** nothing required. A later release: push to main (demo deploys), then `lindblum release prepare split <version>` and the owner's go.
- **Simulations:** `node tests/sim/visitors.mjs <url> 60 6` (browser sessions) and `node tests/sim/load.mjs <url> 2000 25` (HTTP burst).
