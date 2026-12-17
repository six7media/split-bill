// Simulated visitors against a deployed URL: many short sessions with different people's habits, on phones and
// desktops, run a few at a time. Each checks the page's answer against an independent calculation, and records
// load time, console errors and failed requests. Usage: node tests/sim/visitors.mjs <url ending in /> [sessions] [parallel]
import { chromium, firefox, devices } from '@playwright/test';

const url = process.argv[2];
const sessions = Number(process.argv[3] ?? 40);
const parallel = Number(process.argv[4] ?? 6);
if (!url?.endsWith('/')) { console.error('usage: visitors.mjs <url ending in /> [sessions] [parallel]'); process.exit(2); }

let seed = 1234567;
const rand = () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31);
const pick = (list) => list[Math.floor(rand() * list.length)];
const between = (low, high) => low + Math.floor(rand() * (high - low + 1));

// Expected answer, worked out separately from the app's code: cents, tip half up, leftovers to the first payers.
function expected(billCents, tip, people) {
  const tipCents = Math.floor((billCents * tip) / 100 + 0.5 + 1e-9);
  const total = billCents + tipCents;
  const low = Math.floor(total / people);
  const extra = total - low * people;
  return { tipCents, total, low, extra };
}
const money = (cents) => '$' + (cents / 100).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

// What people type for an amount, and what they mean by it (null: no amount meant).
function amountHabit() {
  const cents = between(300, 40000);
  const plain = (cents / 100).toFixed(2);
  return pick([
    { typed: plain, cents, habit: 'plain' },
    { typed: '$' + plain, cents, habit: 'dollar sign' },
    { typed: String(Math.round(cents / 100)), cents: Math.round(cents / 100) * 100, habit: 'whole dollars' },
    { typed: plain.replace('.', ','), cents, habit: 'decimal comma' },
    { typed: ' ' + plain + ' ', cents, habit: 'spaces' },
    { typed: (cents / 100).toLocaleString('en-US', { minimumFractionDigits: 2 }), cents, habit: 'thousands comma' },
    { typed: plain.slice(0, -1), cents: Number(plain.slice(0, -1)) * 100, habit: 'one decimal' },
  ]);
}

const personas = {
  async quick(page) { // types the bill, keeps 20%, taps + for the group
    const a = amountHabit();
    await page.getByLabel('Bill amount').fill(a.typed);
    const people = between(2, 8);
    for (let i = 2; i < people; i++) await page.getByRole('button', { name: 'One more person' }).click();
    return { ...a, tip: 20, people };
  },
  async preset(page) { // picks a preset tip, types the head count
    const a = amountHabit();
    const tip = pick([0, 15, 18, 20, 25]);
    await page.getByLabel('Bill amount').fill(a.typed);
    await page.getByText(`${tip}%`, { exact: true }).click();
    const people = between(1, 20);
    await page.getByLabel('People').fill(String(people));
    return { ...a, tip, people };
  },
  async custom(page) { // a custom tip, sometimes with a % sign
    const a = amountHabit();
    const tip = pick([10, 12.5, 22, 30, 17.5]);
    await page.getByLabel('Bill amount').fill(a.typed);
    await page.getByText('Other', { exact: true }).click();
    await page.getByLabel('Tip percent').fill(pick([String(tip), `${tip}%`]));
    const people = between(2, 6);
    await page.getByLabel('People').fill(String(people));
    return { ...a, tip, people };
  },
  async keyboard(page) { // keyboard only
    const a = amountHabit();
    await page.getByLabel('Bill amount').focus();
    await page.keyboard.type(a.typed, { delay: 15 });
    await page.keyboard.press('Tab');
    await page.keyboard.press('ArrowRight'); // 20 -> 25
    return { ...a, tip: 25, people: 2 };
  },
  async fixer(page) { // clears the people box and retypes, types the bill in two goes
    const a = amountHabit();
    const box = page.getByLabel('Bill amount');
    await box.fill(a.typed.slice(0, 2));
    await box.fill(a.typed);
    await page.getByLabel('People').fill('');
    const people = between(3, 12);
    await page.getByLabel('People').fill(String(people));
    return { ...a, tip: 20, people };
  },
  async receipt(page) { // pastes a line from a receipt
    const cents = between(1000, 20000);
    const typed = pick([`Total: $${(cents / 100).toFixed(2)}`, `${(cents / 100).toFixed(2)} USD`, `TOTAL ${(cents / 100).toFixed(2)}`]);
    await page.getByLabel('Bill amount').fill(typed);
    return { typed, cents, habit: 'pasted receipt line', tip: 20, people: 2 };
  },
  async edge(page) { // tries values the app must refuse with a clear message, not a wrong answer
    const [field, value] = pick([['People', '0'], ['People', '150'], ['Bill amount', '2000000'], ['Bill amount', '-40'], ['People', '']]);
    if (field === 'People') await page.getByLabel('Bill amount').fill('60');
    await page.getByLabel(field).fill(value);
    return { typed: `${field}=${value}`, habit: 'out of range', refuse: true, tip: 20, people: 2, cents: 0 };
  },
  async copier(page) { // splits, then copies the summary for the group chat
    const a = { typed: '86.40', cents: 8640, habit: 'plain' };
    await page.getByLabel('Bill amount').fill(a.typed);
    await page.getByLabel('People').fill('4');
    const copy = page.getByRole('button', { name: 'Copy summary' });
    if (await copy.count()) {
      await copy.click();
      await page.waitForTimeout(100);
      a.copied = await page.getByRole('status').textContent();
    }
    return { ...a, tip: 20, people: 4 };
  },
};

const browsers = { chromium: await chromium.launch(), firefox: await firefox.launch() };
const shapes = [
  { name: 'phone', browser: 'chromium', options: devices['Pixel 7'] },
  { name: 'small phone', browser: 'chromium', options: { ...devices['Pixel 7'], viewport: { width: 320, height: 640 } } },
  { name: 'desktop', browser: 'chromium', options: { viewport: { width: 1280, height: 800 } } },
  { name: 'desktop firefox', browser: 'firefox', options: { viewport: { width: 1280, height: 800 } } },
];

async function visit(n) {
  const shape = pick(shapes);
  const name = pick(Object.keys(personas));
  const context = await browsers[shape.browser].newContext(shape.options);
  const page = await context.newPage();
  const problems = [];
  page.on('console', (m) => { if (m.type() === 'error') problems.push('console: ' + m.text()); });
  page.on('pageerror', (e) => problems.push('page error: ' + e.message));
  page.on('requestfailed', (r) => problems.push('request failed: ' + r.url()));
  page.on('response', (r) => { if (r.status() >= 400) problems.push(`HTTP ${r.status()}: ${r.url()}`); });
  const started = Date.now();
  let record = { n, persona: name, device: shape.name };
  try {
    await page.goto(url, { waitUntil: 'load' });
    record.load_ms = Date.now() - started;
    const nav = await page.evaluate(() => { const t = performance.getEntriesByType('navigation')[0]; return t ? Math.round(t.responseStart) : null; });
    record.ttfb_ms = nav;
    const intent = await personas[name](page);
    record = { ...record, ...intent };
    await page.waitForTimeout(150);
    const shown = { each: await page.locator('#each').textContent(), tip: await page.locator('#tip-amount').textContent(), total: await page.locator('#total').textContent(),
      billError: await page.locator('#bill-error').isVisible() ? await page.locator('#bill-error').textContent() : null };
    record.shown = shown;
    if (intent.refuse) {
      const refused = shown.total === '$0.00' && !/pays/.test(shown.each ?? '');
      record.verdict = refused ? 'right' : 'WRONG';
      record.problems = problems;
      await context.close();
      return record;
    }
    const want = expected(intent.cents, intent.tip, intent.people);
    const okTotal = shown.total === money(want.total);
    const okTip = shown.tip === money(want.tipCents);
    record.verdict = okTotal && okTip ? 'right' : (shown.billError ? 'refused' : 'WRONG');
    if (record.verdict !== 'right') record.expected_total = money(want.total);
    const box = await page.locator('main').boundingBox();
    const scrollW = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    if (scrollW) problems.push('page scrolls sideways');
    record.main_height = box ? Math.round(box.height) : null;
    record.viewport_height = page.viewportSize()?.height;
  } catch (error) {
    record.verdict = 'ERROR';
    problems.push(String(error).slice(0, 200));
  }
  record.problems = problems;
  await context.close();
  return record;
}

const results = [];
let next = 0;
await Promise.all(Array.from({ length: parallel }, async () => {
  while (next < sessions) results.push(await visit(next++));
}));
await Promise.all(Object.values(browsers).map((b) => b.close()));
results.sort((a, b) => a.n - b.n);

const count = (f) => results.filter(f).length;
const loads = results.map((r) => r.load_ms).filter(Number.isFinite).sort((a, b) => a - b);
const pct = (p) => loads[Math.min(loads.length - 1, Math.floor((p / 100) * loads.length))];
const byHabit = {};
for (const r of results) { const k = r.habit ?? '?'; byHabit[k] ??= { right: 0, refused: 0, WRONG: 0, ERROR: 0 }; byHabit[k][r.verdict] += 1; }
console.log(JSON.stringify({
  url, sessions, parallel,
  right: count((r) => r.verdict === 'right'), refused: count((r) => r.verdict === 'refused'), wrong: count((r) => r.verdict === 'WRONG'), errors: count((r) => r.verdict === 'ERROR'),
  with_problems: count((r) => r.problems.length > 0),
  load_ms: { p50: pct(50), p95: pct(95), max: loads.at(-1) },
  by_habit: byHabit,
  not_right: results.filter((r) => r.verdict !== 'right').map(({ persona, device, habit, typed, shown, expected_total, problems }) => ({ persona, device, habit, typed, shown, expected_total, problems })),
  problems: results.filter((r) => r.problems.length).map((r) => ({ n: r.n, device: r.device, problems: r.problems })),
}, null, 2));
