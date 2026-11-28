/**
 * A message opened while another dialog is open (the Create/Join screen is one) must sit on top
 * and stay usable. Clicking its OK checks both: Playwright refuses to click a button that another
 * element covers.
 */
import { test, expect } from '@playwright/test';
import { isApi } from './backend.mjs';
import {
  createGame,
  createJoinDialog,
  openApp,
  uniqueGameId,
  GAME_ID_LABEL,
  GAME_PASSWORD,
  GAME_PASSWORD_LABEL,
} from './helpers.mjs';

/** Title of the message a failed create/join shows (stores/game.js). */
const JOIN_MESSAGE_TITLE = 'Init SET!';
/** A password the games below were not created with. */
const WRONG_PASSWORD = `${GAME_PASSWORD}-wrong`;

/**
 * Reads a message, dismisses it with OK, and waits for it to close.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} title - The message's title.
 * @param {string} text - The text the message must show.
 */
async function dismissMessage(page, title, text) {
  const message = page.getByRole('dialog', { name: title, exact: true });
  await expect(message).toContainText(text);
  await message.getByRole('button', { name: 'OK', exact: true }).click();
  await expect(message).toBeHidden();
}

/**
 * Creates a password-protected game, then goes back to an empty Create/Join screen.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {Promise<string>} The game's id.
 */
async function protectedGameToJoin(page) {
  const gameId = uniqueGameId('stacked');
  await createGame(page, gameId, GAME_PASSWORD);
  await openApp(page);
  return gameId;
}

test('a wrong password message over Create / Join can be read and dismissed, every time', async ({ page }) => {
  const gameId = await protectedGameToJoin(page);
  const dialog = createJoinDialog(page);
  await dialog.getByLabel(GAME_ID_LABEL, { exact: true }).fill(gameId);
  await dialog.getByLabel(GAME_PASSWORD_LABEL, { exact: true }).fill(WRONG_PASSWORD);

  // Twice: the second message opens over a Create / Join the first one already stacked on.
  for (let attempt = 0; attempt < 2; attempt += 1) {
    await dialog.getByRole('button', { name: 'CREATE / JOIN', exact: true }).click();
    await dismissMessage(page, JOIN_MESSAGE_TITLE, 'Wrong game password');
  }
  await expect(dialog).toBeVisible();
});

test("a wrong password message from a listed game's JOIN can be dismissed", async ({ page }) => {
  const gameId = await protectedGameToJoin(page);
  const dialog = createJoinDialog(page);
  await dialog.getByRole('button', { name: `🔒${gameId}`, exact: true }).click();
  await dialog.getByLabel(`Password of ${gameId}`, { exact: true }).fill(WRONG_PASSWORD);

  await dialog.getByRole('button', { name: 'JOIN', exact: true }).click();

  await dismissMessage(page, JOIN_MESSAGE_TITLE, 'Wrong game password');
});

test('a startup failure message over Create / Join can be dismissed', async ({ page }) => {
  await page.route(isApi('get_config'), (route) => route.fulfill({
    status: 500,
    json: { status: 'ERROR', error: 'INTERNAL_ERROR' },
  }));

  await openApp(page);

  await dismissMessage(page, 'Loading pySET', 'The server failed, try again');
});
