import { test, expect } from '@playwright/test';
import {
  createGame,
  addPlayer,
  uniqueGameId,
  playerListItem,
  callSet,
  selectCards,
  gridCardIds,
  nonSetFrom,
  startGame,
  countApiCalls,
  openPlayerDetails,
  PENALTY_NOTICE,
  SUBMIT_SET_BUTTON,
  TOAST_SELECTOR,
} from './helpers.mjs';
import { TEST_CONFIG } from './backend.mjs';

/** Fake-clock jump past a whole penalty, PENALTY_TIMEOUT_SECONDS of a running game, plus a second. */
const PAST_PENALTY_MS = (TEST_CONFIG.PENALTY_TIMEOUT_SECONDS + 1) * 1000;

test('a wrong set is penalised once, by the server, and the penalty is shown', async ({ page }) => {
  const gameId = uniqueGameId('penalty');
  await createGame(page, gameId);
  await addPlayer(page, 'Eve', '#123456');
  await startGame(page);
  const penaltyCalls = countApiCalls(page, 'apply_penalty');

  // A single human player: SET! picks them without asking.
  await callSet(page);
  await selectCards(page, nonSetFrom(await gridCardIds(page)));
  await page.getByRole('button', { name: SUBMIT_SET_BUTTON, exact: true }).click();

  await expect(page.locator(TOAST_SELECTOR, { hasText: PENALTY_NOTICE })).toBeVisible();
  // submit_set penalised and counted the wrong set itself: a second penalty would count it twice.
  await openPlayerDetails(page, 'Eve');
  await expect(page.getByText('Failed submit: 1', { exact: true })).toBeVisible();
  expect(penaltyCalls.count).toBe(0);
  // The notice fades by itself (in less than the assertion timeout) and leaves no toast behind.
  await expect(page.locator(TOAST_SELECTOR)).toHaveCount(0);
});

test("a penalty fills the player's penalty bar until it runs out", async ({ page }) => {
  // Before the page loads, so the penalty countdown runs on the fake clock.
  await page.clock.install();
  await createGame(page, uniqueGameId('penaltybar'));
  await addPlayer(page, 'Eve', '#123456');
  await startGame(page);
  const penaltyBar = page.getByRole('progressbar', { name: 'Penalty time', exact: true });
  await expect(penaltyBar).toHaveAttribute('aria-valuenow', '0');
  await expect(penaltyBar).toHaveAttribute('aria-valuetext', 'No penalty');

  await callSet(page);
  await selectCards(page, nonSetFrom(await gridCardIds(page)));
  await page.getByRole('button', { name: SUBMIT_SET_BUTTON, exact: true }).click();
  // Eve is the only player: her share is the whole bar, full when the penalty starts.
  await expect(penaltyBar).toHaveAttribute('aria-valuenow', '100');
  await expect(penaltyBar).toHaveAttribute('aria-valuetext', /^Eve: \d+ seconds left$/);

  // runFor, not fastForward: the countdown is an interval, and every one of its ticks must run.
  await page.clock.runFor(PAST_PENALTY_MS);
  await expect(penaltyBar).toHaveAttribute('aria-valuenow', '0');
  await expect(penaltyBar).toHaveAttribute('aria-valuetext', 'No penalty');
});

test('hard reset clears players', async ({ page }) => {
  const gameId = uniqueGameId('hardreset');
  await createGame(page, gameId);
  await addPlayer(page, 'Frank', '#abcdef');
  await expect(playerListItem(page, 'Frank')).toBeVisible();

  // RESET is disabled while the game is still in its unstarted "NEW" state (nothing to reset yet).
  await page.click('button:has-text("START")');
  await expect(page.locator('button:has-text("PAUSE")')).toBeVisible();

  await page.click('button:has-text("RESET")');
  await page.waitForSelector('text=Reset game?');
  await page.click('.modal.show button:has-text("HARD")');

  await expect(page.locator('button:has-text("Add player")')).toBeVisible();
  await expect(playerListItem(page, 'Frank')).toHaveCount(0);
});
