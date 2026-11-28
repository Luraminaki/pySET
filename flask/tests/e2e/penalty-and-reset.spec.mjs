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
