/**
 * A game the backend no longer has (a server restart, or evicted after SESSION_TTL_SECONDS).
 */
import { test, expect } from '@playwright/test';
import { TEST_CONFIG, apiUrl, isApi } from './backend.mjs';
import {
  addPlayer,
  createGame,
  createJoinDialog,
  hintButton,
  startGame,
  submitCreateJoin,
  uniqueGameId,
  ADD_PLAYER_BUTTON,
  ALICE,
} from './helpers.mjs';

/** Start of what stores/app.js logs when it drops an answer for a game the player has left. */
const DROPPED_ANSWER_LOG = 'Dropped the answer of';

/**
 * Wipes every session on the backend, as a restart would. The run is serial: no other test has a
 * game open meanwhile.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 */
async function wipeSessions(page) {
  const wipe = await page.request.post(apiUrl('delete_running_games'), { data: { secret: TEST_CONFIG.secret } });
  expect((await wipe.json()).status).toBe('SUCCESS');
}

/**
 * Collects the page's uncaught errors and console errors.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {string[]} Live list of the errors, from now on.
 */
function collectErrors(page) {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  return errors;
}

/**
 * Waits for the app to log that it dropped an answer meant for a game the player has left.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {Promise<import('@playwright/test').ConsoleMessage>} The log line.
 */
function droppedAnswer(page) {
  return page.waitForEvent('console', (message) => message.text().startsWith(DROPPED_ANSWER_LOG));
}

/**
 * Holds every call to an endpoint until released.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} endpoint - The endpoint's name.
 * @returns {Promise<{ sent: () => number, release: () => void }>} How many calls are held, and
 *   the release, which lets every held and future call through.
 */
async function holdCalls(page, endpoint) {
  let held = 0;
  let release = () => {};
  const released = new Promise((resolve) => {
    release = resolve;
  });
  await page.route(isApi(endpoint), async (route) => {
    held += 1;
    await released;
    await route.continue();
  });
  return { sent: () => held, release };
}

test('a lost game sends the player back to Create / Join, from where it can be recreated', async ({ page }) => {
  const gameId = uniqueGameId('lost');
  await createGame(page, gameId);
  await addPlayer(page, ALICE);

  await wipeSessions(page);
  await page.getByRole('button', { name: 'START', exact: true }).click();

  const dialog = createJoinDialog(page);
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText(/expired/i)).toBeVisible();
  // A notice, not also the error message of the START call that found the game lost.
  await expect(page.getByRole('dialog', { name: 'Starting / Resuming / Pausing game', exact: true })).toHaveCount(0);
  // The game list was refreshed: the lost game is no longer offered.
  await expect(dialog.locator('.accordion-button', { hasText: gameId })).toHaveCount(0);

  await submitCreateJoin(page, gameId);
});

test('two calls answered after the game was lost leave it once, without errors', async ({ page }) => {
  await createGame(page, uniqueGameId('lostdouble'));
  await addPlayer(page, ALICE);
  await startGame(page);
  const errors = collectErrors(page);
  await wipeSessions(page);
  const hints = await holdCalls(page, 'get_hints');

  // A double click: both calls leave before either answer comes back.
  await hintButton(page).click();
  await hintButton(page).click();
  await expect.poll(hints.sent).toBe(2);
  const dropped = droppedAnswer(page);
  hints.release();

  await dropped;
  await expect(createJoinDialog(page).getByText(/expired/i)).toBeVisible();
  expect(errors).toEqual([]);
});

test("a late answer about a lost game doesn't send the player out of the next one", async ({ page }) => {
  await createGame(page, uniqueGameId('lostfirst'));
  await addPlayer(page, ALICE);
  await startGame(page);
  await wipeSessions(page);
  const hints = await holdCalls(page, 'get_hints');

  // HINT's answer is still on its way when another call finds the game lost.
  await hintButton(page).click();
  await expect.poll(hints.sent).toBe(1);
  await page.getByRole('button', { name: 'PAUSE', exact: true }).click();
  await expect(createJoinDialog(page).getByText(/expired/i)).toBeVisible();
  await submitCreateJoin(page, uniqueGameId('lostsecond'));
  const dropped = droppedAnswer(page);
  hints.release();

  await dropped;
  await expect(createJoinDialog(page)).toBeHidden();
  await expect(page.getByRole('button', { name: ADD_PLAYER_BUTTON, exact: true })).toBeVisible();
});
