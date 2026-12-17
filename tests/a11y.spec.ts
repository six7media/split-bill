import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import routes from './routes.json' with { type: 'json' };

// axe covers rendered contrast, names, roles and structure (B35, B34). Manual keyboard, screen-reader,
// zoom and reflow review still happens in design-review: automation finds only part of the problems.
const modes = [
  { name: 'light', colorScheme: 'light' as const },
  { name: 'dark', colorScheme: 'dark' as const },
  { name: 'forced-colors', colorScheme: 'light' as const, forcedColors: 'active' as const },
];

for (const route of routes) {
  for (const mode of modes) {
    test(`axe ${route} ${mode.name}`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: mode.colorScheme, forcedColors: mode.forcedColors ?? 'none', reducedMotion: 'reduce' });
      await page.goto(route);
      const axe = new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']);
      // In forced-colours mode the browser paints the user's system colours, but Chromium still reports the
      // page's own -webkit-text-fill-color, which axe reads: it measures colours nobody sees. Skip that rule there.
      if (mode.forcedColors) axe.disableRules(['color-contrast']);
      const results = await axe.analyze();
      expect(results.violations, results.violations.map((v) => `${v.id}: ${v.help}`).join('\n')).toEqual([]);
    });
  }

  test(`reduced motion leaves nothing animating on ${route}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto(route);
    const running = await page.evaluate(() =>
      document.getAnimations().filter((a) => a.playState === 'running' && (a.effect?.getTiming().iterations ?? 1) === Infinity).length);
    expect(running, 'infinite animations still run with reduced motion').toBe(0);
  });
}
