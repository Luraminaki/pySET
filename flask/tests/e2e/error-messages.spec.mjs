/**
 * Failed calls tell the player what went wrong in plain words (assets/api.js).
 */
import { test, expect } from '@playwright/test';
import { API_TIMEOUT_MS } from '../../assets/api.js';
import { isApi } from './backend.mjs';
import { addPlayer, createGame, createJoinDialog, openApp, hintButton, startGame, uniqueGameId, ALICE, GAME_PASSWORD } from './helpers.mjs';

/** An error code the frontend has no message for: it must be shown as it is. */
const UNKNOWN_ERROR_CODE = 'SOME_FUTURE_ERROR';

/**
 * Opens a running game with one player, ready for HINT.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} prefix - Start of the game id, naming the test.
 */
async function startHintableGame(page, prefix) {
  await createGame(page, uniqueGameId(prefix));
  await addPlayer(page, ALICE);
  await startGame(page);
}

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
  await createGame(page, gameId, GAME_PASSWORD);

  await openApp(page);
  const dialog = createJoinDialog(page);
  await dialog.getByRole('button', { name: `🔒${gameId}`, exact: true }).click();
  await dialog.getByLabel(`Password of ${gameId}`, { exact: true }).fill(`${GAME_PASSWORD}-wrong`);
  await dialog.getByRole('button', { name: 'JOIN', exact: true }).click();

  await expect(messageDialog(page, 'Init SET!')).toContainText('Wrong game password');
});

test("a proxy's HTML error page is reported as an unexpected answer", async ({ page }) => {
  await startHintableGame(page, 'badgateway');
  // What the host's proxy answers while the server restarts.
  await page.route(isApi('get_hints'), (route) => route.fulfill({
    status: 502,
    contentType: 'text/html',
    body: '<html><body>Bad Gateway</body></html>',
  }));

  await hintButton(page).click();

  await expect(messageDialog(page, 'Fetching hints')).toContainText('The server sent an unexpected answer, try again later');
});

test('an error code without a message is shown as it is', async ({ page }) => {
  await startHintableGame(page, 'unknowncode');
  await page.route(isApi('get_hints'), (route) => route.fulfill({
    json: { status: 'ERROR', error: UNKNOWN_ERROR_CODE },
  }));

  await hintButton(page).click();

  await expect(messageDialog(page, 'Fetching hints')).toContainText(UNKNOWN_ERROR_CODE);
});

test('a call left unanswered past API_TIMEOUT_MS is reported as too slow', async ({ page }) => {
  // Before the page loads: the fake clock also drives AbortSignal.timeout.
  await page.clock.install();
  await startHintableGame(page, 'timeout');
  // Never answered.
  await page.route(isApi('get_hints'), () => {});
  const hintRequest = page.waitForRequest((request) => isApi('get_hints')(new URL(request.url())));

  await hintButton(page).click();
  await hintRequest;
  await page.clock.fastForward(API_TIMEOUT_MS + 1000);

  await expect(messageDialog(page, 'Fetching hints')).toContainText('The server took too long to answer, try again');
});
