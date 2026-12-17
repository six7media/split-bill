# Handoff

- **State:** v0.2.0 on the demo `https://six7.pw/split/`. Round 1 fixed a decimal comma ("158,80") being read as $15,880 and accepts a pasted receipt line ("Total: $84.20").
- **Next:** round 2 of live checks and simulated visitors, then a production release proposal for `https://split.six7media.net/`.
- **Simulations:** `node tests/sim/visitors.mjs <url> 60 6` (browser sessions) and `node tests/sim/load.mjs <url> 2000 25` (HTTP burst).
