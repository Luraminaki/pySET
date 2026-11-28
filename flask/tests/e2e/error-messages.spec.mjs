/**
 * Failed calls tell the player what went wrong in plain words (assets/api.js).
 */
import { test, expect } from '@playwright/test';
import { isApi } from './backend.mjs';
import { addPlayer, createGame, createJoinDialog, openApp, startGame, uniqueGameId } from './helpers.mjs';

/**
 * Locates the dialog the app shows a message in, by its title.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} title - The message's title.
 * @returns {import('@playwright/test').Locator} The dialog.
 */
function messageDialog(page, title) {
  return page.getByRole('dialog', { name: title, exact: true });
}

test('joining with a wrong password says so', async ({ page }) => {
  const gameId = uniqueGameId('wrongpw');
  await createGame(page, gameId, 'secret123');

  await openApp(page);
  const dialog = createJoinDialog(page);
  await dialog.getByRole('button', { name: `🔒${gameId}`, exact: true }).click();
  await dialog.getByLabel(`Password of ${gameId}`, { exact: true }).fill('not-the-secret');
  await dialog.getByRole('button', { name: 'JOIN', exact: true }).click();

  await expect(messageDialog(page, 'Init SET!')).toContainText('Wrong game password');
});

test("a proxy's HTML error page is reported as an unexpected answer", async ({ page }) => {
  await createGame(page, uniqueGameId('badgateway'));
  await addPlayer(page, 'Iris', '#445566');
  await startGame(page);
  // What the host's proxy answers while the server restarts.
  await page.route(isApi('get_hints'), (route) => route.fulfill({
    status: 502,
    contentType: 'text/html',
    body: '<html><body>Bad Gateway</body></html>',
  }));

  await page.getByRole('button', { name: 'HINT', exact: true }).click();

  await expect(messageDialog(page, 'Fetching hints')).toContainText('The server sent an unexpected answer, try again later');
});
