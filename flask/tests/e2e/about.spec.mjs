import { test, expect } from '@playwright/test';
import { createGame, uniqueGameId } from './helpers.mjs';

test('opens the About/Help modal', async ({ page }) => {
  const gameId = uniqueGameId('about');
  await createGame(page, gameId);

  await page.getByRole('button', { name: 'HELP', exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'About SET!', exact: true })).toContainText('pySET QUICK START');
});
