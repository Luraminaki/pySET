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
} from './helpers.mjs';

test('submitting an invalid set applies a penalty', async ({ page }) => {
  const gameId = uniqueGameId('penalty');
  await createGame(page, gameId);
  await addPlayer(page, 'Eve', '#123456');

  await page.click('button:has-text("START")');
  // A single human player: SET! picks them without asking.
  await callSet(page);
  await selectCards(page, nonSetFrom(await gridCardIds(page)));

  await page.click('button:has-text("Submit SET")');
  // The dynamic notification text ("<N>s penalty applied to <player>") is specific enough that it
  // can't collide with the static "Penalty time" label or the About modal's help text.
  await expect(page.getByText(/penalty applied to/i)).toBeVisible();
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
