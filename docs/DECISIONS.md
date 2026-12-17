# Decisions

| Date | Decision | Why |
|---|---|---|
| 2026-12-16 | One task: split a bill with tip to the exact cent | Owner asked for one simple useful task; it needs no data or server |
| 2026-12-16 | Integer cents; leftover cents go to the first payers | Shares must sum to the total exactly |
| 2026-12-16 | Relative asset URLs and a runtime base path | One image serves the demo at `/split/` and production at a domain root |
| 2026-12-16 | Demo slug `split`, production app `split` (`split.six7media.net`) | Short, says what it does; `*.six7media.net` already points at Chocobo-Forest |
