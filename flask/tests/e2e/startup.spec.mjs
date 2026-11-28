/**
 * What the app shows before, and without, the backend's configuration (get_config).
 */
import { test, expect } from '@playwright/test';
import { TEST_CONFIG, apiUrl, isApi } from './backend.mjs';
import { openApp } from './helpers.mjs';

/** Matches the status pairs at the bottom of the page (layouts/default.vue): a label, a value. */
const STATUS_PAIR_SELECTOR = '.bottom > div';

/**
 * Locates the value badge of one status pair, by its label.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} label - The pair's label: "version" or "games".
 * @returns {import('@playwright/test').Locator} The badge showing the value.
 */
function statusBadge(page, label) {
  return page.locator(STATUS_PAIR_SELECTOR, { hasText: label }).locator('.badge').last();
}

test('the version and game count only show once the config has arrived', async ({ page }) => {
  const { version } = await (await page.request.get(apiUrl('get_config'))).json();
  let releaseConfig = () => {};
  const configHeld = new Promise((resolve) => {
    releaseConfig = resolve;
  });
  // A cold start: get_config takes its time.
  await page.route(isApi('get_config'), async (route) => {
    await configHeld;
    await route.continue();
  });

  await openApp(page);
  await expect(page.locator('.badge')).toHaveCount(0);

  releaseConfig();
  await expect(statusBadge(page, 'version')).toHaveText(version);
  await expect(statusBadge(page, 'games')).toHaveText(new RegExp(`/ ${TEST_CONFIG.MAX_SESSIONS}$`));
});

test('a failed get_config is logged as such', async ({ page }) => {
  const errors = [];
  page.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  await page.route(isApi('get_config'), (route) => route.abort());

  await openApp(page);

  await expect.poll(() => errors.some((text) => text.includes('get_config failed'))).toBe(true);
});

test('a config request answered with an error says so', async ({ page }) => {
  // An internal error: JSON in the backend's error envelope, with an HTTP 500.
  await page.route(isApi('get_config'), (route) => route.fulfill({
    status: 500,
    json: { status: 'ERROR', error: 'INTERNAL_ERROR' },
  }));

  await openApp(page);

  await expect(page.getByRole('dialog', { name: 'Loading pySET', exact: true })).toContainText('The server failed, try again');
});
