# Handoff

- **State:** v0.3.0 on the demo `https://six7.pw/split/`. Production release 0.3.0 prepared for `https://split.six7media.net/` (`releases/0.3.0.*`, `release-evidence.json` passes with approval pending).
- **Rounds:** v0.1.0 live tests found decimal commas read 100x too big and pasted receipt lines refused; v0.2.0 fixed both (60/60 simulated visitors right); v0.3.0 added Copy summary (80/80 right, 3,000/3,000 requests OK).
- **Next:** the owner's go naming split 0.3.0, then make the repository public, `lindblum release sign` and `promote`, then site_baseline on the production URL. Don't push to main before promote: the demo deployer keeps only the live and previous images, and the release image is the previous one.
- **Simulations:** `node tests/sim/visitors.mjs <url> 60 6` (browser sessions) and `node tests/sim/load.mjs <url> 2000 25` (HTTP burst).
