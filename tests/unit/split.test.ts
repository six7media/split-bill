import { describe, expect, it } from 'vitest';
import { describeShares, formatCents, parseMoney, parsePercent, splitBill, summarize, validate } from '../../src/split';

describe('parseMoney', () => {
  it.each([
    ['42', 4200], ['42.5', 4250], ['42.05', 4205], ['$1,234.56', 123456], [' 7.05 ', 705], ['.5', 50], ['0', 0], ['10.', 1000],
    ['158,80', 15880], ['42,5', 4250], ['$ 42', 4200], ['1,234', 123400], ['12,345,678.90', 1234567890],
    ['Total: $84.20', 8420], ['84.20 USD', 8420], ['TOTAL 98.40', 9840], ['Amount due $1,204.10', 120410], ['42 usd', 4200],
  ])('reads %s', (text, cents) => expect(parseMoney(text)).toBe(cents));

  it.each(['', '.', 'abc', '1.234', '-5', '1e3', '12..3', '$', '4 2', '1,2345', '1,23,456', '12,3.4', 'Table 4 total 84.20', 'total'])('refuses %j', (text) => expect(parseMoney(text)).toBeNull());
});

describe('parsePercent', () => {
  it.each([['18', 18], ['12.5', 12.5], ['20%', 20], ['0', 0], ['100', 100]])('reads %s', (text, value) => expect(parsePercent(text)).toBe(value));
  it.each(['', '101', '-1', 'x', '12.555'])('refuses %j', (text) => expect(parsePercent(text)).toBeNull());
});

describe('splitBill', () => {
  it('splits evenly when it can', () => {
    expect(splitBill({ billCents: 10000, tipPercent: 20, people: 4 })).toEqual({ tipCents: 2000, totalCents: 12000, shares: [{ cents: 3000, count: 4 }] });
  });

  it('gives the leftover cents to the first people, so the shares add up exactly', () => {
    const result = splitBill({ billCents: 10000, tipPercent: 0, people: 3 });
    expect(result.shares).toEqual([{ cents: 3334, count: 1 }, { cents: 3333, count: 2 }]);
  });

  it('rounds the tip to the nearest cent, half up', () => {
    expect(splitBill({ billCents: 4250, tipPercent: 15, people: 1 }).tipCents).toBe(638); // 637.5
    expect(splitBill({ billCents: 1999, tipPercent: 12.5, people: 1 }).tipCents).toBe(250); // 249.875
    expect(splitBill({ billCents: 3333, tipPercent: 17.75, people: 1 }).tipCents).toBe(592); // 591.6075
  });

  it('always adds up, for many bills', () => {
    for (let bill = 0; bill < 5000; bill += 37) {
      for (const tip of [0, 15, 18, 20, 22.5]) {
        for (let people = 1; people <= 13; people++) {
          const { totalCents, shares } = splitBill({ billCents: bill, tipPercent: tip, people });
          expect(shares.reduce((sum, s) => sum + s.cents * s.count, 0)).toBe(totalCents);
          expect(shares.reduce((sum, s) => sum + s.count, 0)).toBe(people);
          if (shares.length === 2) expect(shares[0].cents - shares[1].cents).toBe(1);
        }
      }
    }
  });

  it('handles a zero bill and the limits', () => {
    expect(splitBill({ billCents: 0, tipPercent: 20, people: 5 }).shares).toEqual([{ cents: 0, count: 5 }]);
    expect(splitBill({ billCents: 100_000_000, tipPercent: 100, people: 100 }).totalCents).toBe(200_000_000);
  });

  it('refuses what it cannot split', () => {
    expect(validate({ billCents: -1, tipPercent: 0, people: 1 })).toMatch(/amount/);
    expect(validate({ billCents: 100_000_001, tipPercent: 0, people: 1 })).toMatch(/1,000,000/);
    expect(validate({ billCents: 100, tipPercent: 101, people: 1 })).toMatch(/tip/);
    expect(validate({ billCents: 100, tipPercent: 10, people: 0 })).toMatch(/people/);
    expect(validate({ billCents: 100, tipPercent: 10, people: 1.5 })).toMatch(/people/);
    expect(() => splitBill({ billCents: 100, tipPercent: 10, people: 101 })).toThrow(RangeError);
  });
});

describe('wording', () => {
  it('formats dollars', () => expect(formatCents(123456)).toBe('$1,234.56'));
  it('describes one payer, equal shares and uneven shares', () => {
    expect(describeShares([{ cents: 5000, count: 1 }])).toBe('You pay $50.00');
    expect(describeShares([{ cents: 2000, count: 3 }])).toBe('Each person pays $20.00');
    expect(describeShares([{ cents: 3334, count: 1 }, { cents: 3333, count: 2 }])).toBe('1 person pays $33.34 and 2 people pay $33.33');
  });
});

describe('summarize', () => {
  it('writes one line for a group chat', () => {
    const input = { billCents: 10000, tipPercent: 18, people: 3 };
    expect(summarize(input, splitBill(input))).toBe('Bill $100.00 + 18% tip ($18.00) = $118.00, split 3 ways: 1 person pays $39.34 and 2 people pay $39.33.');
    const solo = { billCents: 4250, tipPercent: 12.5, people: 1 };
    expect(summarize(solo, splitBill(solo))).toBe('Bill $42.50 + 12.5% tip ($5.31) = $47.81, for 1 person: You pay $47.81.');
  });
});
