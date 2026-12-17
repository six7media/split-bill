# Plan

**The one task:** split a restaurant bill, with the tip, between a group, so that the shares add up to the bill to the exact cent.

## Why this task

Everyone does it, the phone calculator gets it slightly wrong (rounding leaves the table a cent or two short), and it needs no account, server or data: a single static page.

## Scope

- In: bill amount, tip (presets 0/15/18/20/25 % or a custom percent), number of people (1-100), tip amount, total, each share. When the total doesn't divide evenly, it says who pays the extra cent ("1 person pays $33.34 and 2 people pay $33.33").
- Out: itemised bills, several currencies, accounts, payments, saving history.

## How it works

- `src/split.ts` holds the arithmetic, in integer cents. Tip rounds half up to the cent. Unit tests cover the rounding and prove the shares always sum to the total.
- `src/main.ts` reads the form on every keystroke and writes the result with `textContent` (no `innerHTML`).
- One static build with relative URLs, served by nginx in a container. The same image runs at `/split/` on the demo host and at a domain root in production (`LINDBLUM_BASE_PATH`).

## Stages

1. Demo on Mognet-Central at `https://six7.pw/split/` through Lindblum's demo deployer.
2. Live checks, simulated visitors, fixes; repeat.
3. Production at `https://split.six7media.net/` after the owner's go naming the app and version.
