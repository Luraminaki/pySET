/**
 * The submit deadline: a player who calls SET has SUBMIT_TIMEOUT_SECONDS to send cards, else the
 * frontend asks the backend for a penalty. Driven by Playwright's fake clock, never by waiting.
 */
import { test, expect } from '@playwright/test';
import { TEST_CONFIG, isApi } from './backend.mjs';
import {
  createGame,
  addPlayer,
  uniqueGameId,
  callSet,
  startGame,
  countApiCalls,
  openPlayerDetails,
  submitHintedSet,
  resetGame,
  cardsInPlay,
  FULL_DECK_SIZE,
  ALICE,
  PENALTY_NOTICE,
  SET_BUTTON,
  SUBMIT_SET_BUTTON,
} from './helpers.mjs';

/** The submit deadline, in milliseconds (stores/game.js arms it with this config value). */
const SUBMIT_DEADLINE_MS = TEST_CONFIG.SUBMIT_TIMEOUT_SECONDS * 1000;
/**
 * How far the fake clock jumps to pass the deadline: a second past it, any margin works since the
 * deadline is a single timeout.
 */
const PAST_SUBMIT_DEADLINE_MS = SUBMIT_DEADLINE_MS + 1000;
/**
 * How close to the deadline a late-but-in-time Submit is clicked, and how far past it the slow
 * round trip then carries: well under assets/api.js's API_TIMEOUT_MS, which the fake clock also
 * drives, so the call itself doesn't time out.
 */
const DEADLINE_MARGIN_MS = 2000;

/**
 * Installs the fake clock, then opens a running game with ALICE as its only player, so SET! picks
 * her without asking.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 */
async function startFakeClockGame(page) {
  // Before the page loads, so every timer of the app runs on the fake clock.
  await page.clock.install();
  await createGame(page, uniqueGameId('deadline'));
  await addPlayer(page, ALICE);
  await startGame(page);
}

test('missing the submit deadline costs exactly one penalty call', async ({ page }) => {
  await startFakeClockGame(page);
  const penaltyCalls = countApiCalls(page, 'apply_penalty');

  await callSet(page);
  await page.clock.fastForward(PAST_SUBMIT_DEADLINE_MS);

  await expect(page.getByText(PENALTY_NOTICE)).toBeVisible();
  await openPlayerDetails(page, ALICE.name);
  await expect(page.getByText('Failed submit: 1', { exact: true })).toBeVisible();
  expect(penaltyCalls.count).toBe(1);
});

test('a set sent in time is not penalised when its round trip outlasts the deadline', async ({ page }) => {
  await startFakeClockGame(page);
  const penaltyCalls = countApiCalls(page, 'apply_penalty');
  const hintedIds = await submitHintedSet(page);

  let sentCards = [];
  // A slow link: the deadline passes while submit_set is still on its way.
  await page.route(isApi('submit_set'), async (route) => {
    sentCards = JSON.parse(route.request().postData()).set;
    await page.clock.fastForward(2 * DEADLINE_MARGIN_MS);
    await route.continue();
  });
  await page.clock.fastForward(SUBMIT_DEADLINE_MS - DEADLINE_MARGIN_MS);
  await page.getByRole('button', { name: SUBMIT_SET_BUTTON, exact: true }).click();

  await openPlayerDetails(page, ALICE.name);
  await expect(page.getByText('Valid submit: 1', { exact: true })).toBeVisible();
  expect(penaltyCalls.count).toBe(0);
  expect(sentCards.map(String).sort()).toEqual([...hintedIds].sort());
});

test('a reset during a submit turn ends it: the deadline no longer runs', async ({ page }) => {
  await startFakeClockGame(page);
  const penaltyCalls = countApiCalls(page, 'apply_penalty');
  await callSet(page);
  // The deadline passes while reset_game is on its way.
  await page.route(isApi('reset_game'), async (route) => {
    await page.clock.fastForward(2 * DEADLINE_MARGIN_MS);
    await route.continue();
  });
  await page.clock.fastForward(SUBMIT_DEADLINE_MS - DEADLINE_MARGIN_MS);

  await resetGame(page, 'SOFT');

  await expect(page.getByRole('button', { name: SET_BUTTON, exact: true })).toBeVisible();
  await expect.poll(() => cardsInPlay(page)).toBe(FULL_DECK_SIZE);
  expect(penaltyCalls.count).toBe(0);
});

test('the submit bar says how long is left', async ({ page }) => {
  await startFakeClockGame(page);
  const submitBar = page.getByRole('progressbar', { name: 'Submit time', exact: true });
  await expect(submitBar).toHaveAttribute('aria-valuetext', 'No submit turn');

  await callSet(page);

  await expect(submitBar).toHaveAttribute('aria-valuetext', `${TEST_CONFIG.SUBMIT_TIMEOUT_SECONDS} seconds left`);
});

test('a failed penalty call still ends the submit turn', async ({ page }) => {
  await startFakeClockGame(page);
  await page.route(isApi('apply_penalty'), (route) => route.abort());

  await callSet(page);
  await page.clock.fastForward(PAST_SUBMIT_DEADLINE_MS);

  await expect(page.getByRole('button', { name: SET_BUTTON, exact: true })).toBeVisible();
});
