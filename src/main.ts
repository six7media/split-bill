import { MAX_PEOPLE, describeShares, formatCents, parseMoney, parsePercent, splitBill, summarize, validate } from './split';

declare const __APP_VERSION__: string;

function byId<T extends HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) throw new Error(`#${id} is missing`);
  return element as T;
}

const form = byId<HTMLFormElement>('form');
const bill = byId<HTMLInputElement>('bill');
const billError = byId<HTMLParagraphElement>('bill-error');
const customWrap = byId<HTMLDivElement>('custom-wrap');
const customTip = byId<HTMLInputElement>('custom-tip');
const tipError = byId<HTMLParagraphElement>('tip-error');
const people = byId<HTMLInputElement>('people');
const each = byId<HTMLParagraphElement>('each');
const tipAmount = byId<HTMLElement>('tip-amount');
const total = byId<HTMLElement>('total');
const copy = byId<HTMLButtonElement>('copy');
const copyStatus = byId<HTMLParagraphElement>('copy-status');
let summary = '';

byId('version').textContent = __APP_VERSION__;

function showError(target: HTMLParagraphElement, input: HTMLInputElement, message: string | null): void {
  target.textContent = message ?? '';
  target.hidden = !message;
  input.setAttribute('aria-invalid', message ? 'true' : 'false');
}

function selectedTip(): number | null {
  const choice = form.querySelector<HTMLInputElement>('input[name="tip"]:checked')?.value ?? '20';
  customWrap.hidden = choice !== 'custom';
  return choice === 'custom' ? parsePercent(customTip.value) : Number(choice);
}

function peopleCount(): number {
  return Number(people.value);
}

function clearResult(message: string): void {
  summary = '';
  copy.disabled = true;
  copyStatus.textContent = '';
  each.textContent = message;
  tipAmount.textContent = formatCents(0);
  total.textContent = formatCents(0);
}

function update(): void {
  const billCents = bill.value.trim() === '' ? null : parseMoney(bill.value);
  showError(billError, bill, billCents === null && bill.value.trim() !== '' ? 'Enter the bill as an amount, such as 48.50.' : null);

  const tipPercent = selectedTip();
  const customProblem = !customWrap.hidden && customTip.value.trim() !== '' && tipPercent === null;
  showError(tipError, customTip, customProblem ? 'Enter a tip from 0 to 100.' : null);

  const count = peopleCount();
  if (billCents === null) return clearResult('Enter the bill to see each share.');
  if (tipPercent === null) return clearResult('Enter a tip percent.');
  const problem = validate({ billCents, tipPercent, people: count });
  if (problem) return clearResult(problem);

  const input = { billCents, tipPercent, people: count };
  const result = splitBill(input);
  summary = summarize(input, result);
  copy.disabled = false;
  copyStatus.textContent = '';
  each.textContent = describeShares(result.shares);
  tipAmount.textContent = formatCents(result.tipCents);
  total.textContent = formatCents(result.totalCents);
}

function stepPeople(delta: number): void {
  const current = Number.isInteger(peopleCount()) ? peopleCount() : 1;
  people.value = String(Math.min(MAX_PEOPLE, Math.max(1, current + delta)));
  update();
}

async function copySummary(): Promise<void> {
  if (!summary) return;
  try {
    await navigator.clipboard.writeText(summary);
    copyStatus.textContent = 'Copied. Paste it into your group chat.';
  } catch {
    copyStatus.textContent = summary; // no clipboard access: show the line so it can be copied by hand
  }
}

form.addEventListener('input', update);
copy.addEventListener('click', () => void copySummary());
form.addEventListener('change', update);
form.addEventListener('submit', (event) => event.preventDefault());
byId('fewer').addEventListener('click', () => stepPeople(-1));
byId('more').addEventListener('click', () => stepPeople(1));
update();
