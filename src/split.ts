// Splitting a bill, in whole cents so the shares always add up to the total exactly.

export const MAX_BILL_CENTS = 100_000_000; // $1,000,000
export const MAX_PEOPLE = 100;
export const MAX_TIP_PERCENT = 100;

export interface SplitInput {
  billCents: number;
  tipPercent: number;
  people: number;
}

export interface Share {
  cents: number;
  count: number;
}

export interface SplitResult {
  tipCents: number;
  totalCents: number;
  /** One or two groups: who pays the extra cent and who doesn't, largest share first. */
  shares: Share[];
}

/** Cents from what a person types: "42", "42.5", "$1,234.56", " 7.05 ". Null when it isn't an amount. */
export function parseMoney(text: string): number | null {
  const cleaned = text.trim().replace(/^\$/, '').replace(/,/g, '').trim();
  const match = /^(\d*)(?:\.(\d{0,2}))?$/.exec(cleaned);
  if (!match || (match[1] === '' && !match[2])) return null;
  const dollars = match[1] === '' ? 0 : Number(match[1]);
  const cents = Number((match[2] ?? '').padEnd(2, '0'));
  const total = dollars * 100 + cents;
  return Number.isSafeInteger(total) ? total : null;
}

/** A tip percentage from what a person types, or null. */
export function parsePercent(text: string): number | null {
  const cleaned = text.trim().replace(/%$/, '').trim();
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(cleaned)) return null;
  const value = Number(cleaned);
  return value <= MAX_TIP_PERCENT ? value : null;
}

export function validate({ billCents, tipPercent, people }: SplitInput): string | null {
  if (!Number.isInteger(billCents) || billCents < 0) return 'Enter the bill as an amount, such as 48.50.';
  if (billCents > MAX_BILL_CENTS) return 'That bill is over $1,000,000.';
  if (!Number.isFinite(tipPercent) || tipPercent < 0 || tipPercent > MAX_TIP_PERCENT) return 'Choose a tip from 0% to 100%.';
  if (!Number.isInteger(people) || people < 1 || people > MAX_PEOPLE) return `Split between 1 and ${MAX_PEOPLE} people.`;
  return null;
}

export function splitBill(input: SplitInput): SplitResult {
  const problem = validate(input);
  if (problem) throw new RangeError(problem);
  const { billCents, tipPercent, people } = input;
  // Work in hundredths of a cent first, so a percentage like 12.5 or 17.75 is exact before rounding.
  const tipCents = Math.round((billCents * Math.round(tipPercent * 100)) / 10_000);
  const totalCents = billCents + tipCents;
  const base = Math.floor(totalCents / people);
  const extra = totalCents - base * people;
  const shares: Share[] = [];
  if (extra > 0) shares.push({ cents: base + 1, count: extra });
  if (people - extra > 0) shares.push({ cents: base, count: people - extra });
  return { tipCents, totalCents, shares };
}

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });

export function formatCents(cents: number): string {
  return usd.format(cents / 100);
}

/** "Each person pays $20.00", or "2 people pay $33.34 and 1 person pays $33.33". */
export function describeShares(shares: Share[]): string {
  if (shares.length === 1) {
    const [only] = shares;
    return only.count === 1 ? `You pay ${formatCents(only.cents)}` : `Each person pays ${formatCents(only.cents)}`;
  }
  return shares.map(({ cents, count }) => `${count} ${count === 1 ? 'person pays' : 'people pay'} ${formatCents(cents)}`).join(' and ');
}
