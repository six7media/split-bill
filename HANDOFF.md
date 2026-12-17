# Handoff

- **State:** v0.3.0 on the demo `https://six7.pw/split/`. Round 1 (v0.2.0) read decimal commas ("158,80") and pasted receipt lines. Round 2 (v0.3.0) adds "Copy summary" for group chats.
- **Next:** round 2 of live checks and simulated visitors, then a production release proposal for `https://split.six7media.net/`.
- **Simulations:** `node tests/sim/visitors.mjs <url> 60 6` (browser sessions) and `node tests/sim/load.mjs <url> 2000 25` (HTTP burst).
