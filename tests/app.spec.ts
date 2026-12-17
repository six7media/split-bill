import { test, expect } from '@playwright/test';

// The one task, end to end, as a visitor does it. Runs against the preview server, or BASE_URL on a deployment.
test.beforeEach(async ({ page }) => {
  await page.goto('./');
});

test('splits a bill with the default 20% tip between two', async ({ page }) => {
  await expect(page.locator('#each')).toHaveText('Enter the bill to see each share.');
  await page.getByLabel('Bill amount').fill('48.50');
  await expect(page.locator('#tip-amount')).toHaveText('$9.70');
  await expect(page.locator('#total')).toHaveText('$58.20');
  await expect(page.locator('#each')).toHaveText('Each person pays $29.10');
});

test('gives the extra cent to some people so it adds up', async ({ page }) => {
  await page.getByLabel('Bill amount').fill('100');
  await page.getByText('0%', { exact: true }).click();
  await page.getByRole('button', { name: 'One more person' }).click();
  await expect(page.getByLabel('People')).toHaveValue('3');
  await expect(page.locator('#each')).toHaveText('1 person pays $33.34 and 2 people pay $33.33');
});

test('takes a custom tip and explains a bad one', async ({ page }) => {
  await page.getByLabel('Bill amount').fill('$1,000');
  await page.getByText('Other', { exact: true }).click();
  const custom = page.getByLabel('Tip percent');
  await expect(custom).toBeVisible();
  await custom.fill('12.5');
  await expect(page.locator('#tip-amount')).toHaveText('$125.00');
  await custom.fill('150');
  await expect(page.locator('#tip-error')).toHaveText('Enter a tip from 0 to 100.');
  await expect(page.locator('#each')).toHaveText('Enter a tip percent.');
});

test('reads a decimal comma and a pasted receipt line', async ({ page }) => {
  await page.getByLabel('Bill amount').fill('158,80');
  await expect(page.locator('#total')).toHaveText('$190.56');
  await page.getByLabel('Bill amount').fill('Total: $84.20');
  await expect(page.locator('#total')).toHaveText('$101.04');
});

test('copies a one-line summary', async ({ page, context, browserName }) => {
  test.skip(browserName !== 'chromium', 'clipboard permissions are granted only in Chromium here');
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const copy = page.getByRole('button', { name: 'Copy summary' });
  await expect(copy).toBeDisabled();
  await page.getByLabel('Bill amount').fill('100');
  await page.getByText('18%', { exact: true }).click();
  await page.getByRole('button', { name: 'One more person' }).click();
  await copy.click();
  await expect(page.getByRole('status')).toHaveText('Copied. Paste it into your group chat.');
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('Bill $100.00 + 18% tip ($18.00) = $118.00, split 3 ways: 1 person pays $39.34 and 2 people pay $39.33.');
});

test('explains an amount it cannot read', async ({ page }) => {
  await page.getByLabel('Bill amount').fill('twelve');
  await expect(page.locator('#bill-error')).toBeVisible();
  await expect(page.getByLabel('Bill amount')).toHaveAttribute('aria-invalid', 'true');
});

test('keeps the people count between 1 and 100', async ({ page }) => {
  const fewer = page.getByRole('button', { name: 'One fewer person' });
  await fewer.click();
  await fewer.click();
  await expect(page.getByLabel('People')).toHaveValue('1');
  await page.getByLabel('Bill amount').fill('30');
  await expect(page.locator('#each')).toHaveText('You pay $36.00');
});

test('works with the keyboard alone', async ({ page }) => {
  await page.getByLabel('Bill amount').focus();
  await page.keyboard.type('60');
  await page.keyboard.press('Tab'); // into the tip group, on the checked 20%
  await page.keyboard.press('ArrowLeft'); // 18%
  await expect(page.locator('#tip-amount')).toHaveText('$10.80');
});

test('unknown pages say so with a 404', async ({ page }) => {
  test.skip(!process.env.BASE_URL, 'the preview server answers every path with the app; nginx gives the 404');
  const response = await page.goto('./nope/deeper');
  expect(response?.status()).toBe(404);
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible();
});
