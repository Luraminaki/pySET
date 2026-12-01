import { test, expect } from '@playwright/test';
import {
  createGame,
  addPlayer,
  submitHintedSet,
  uniqueGameId,
  playerListItem,
  cardsInPlay,
  resetGame,
  startGame,
  ALICE,
  BOB,
  CARD_NAME,
  FULL_DECK_SIZE,
  SET_SIZE,
  SUBMIT_SET_BUTTON,
} from './helpers.mjs';

test('create game, add players, start, submit a valid hinted set, view history, soft reset', async ({ page }) => {
  const gameId = uniqueGameId('golden');
  await createGame(page, gameId);

  await addPlayer(page, ALICE);
  await addPlayer(page, BOB);
  await expect(playerListItem(page, ALICE.name)).toBeVisible();
  await expect(playerListItem(page, BOB.name)).toBeVisible();

  await startGame(page);
  // Not a fixed pile size: a deal without a SET on the grid draws extra cards.
  await expect.poll(() => cardsInPlay(page)).toBe(FULL_DECK_SIZE);

  // Two human players: SET! asks who called it.
  await submitHintedSet(page, ALICE.name);
  await page.getByRole('button', { name: SUBMIT_SET_BUTTON, exact: true }).click();

  await expect.poll(() => cardsInPlay(page)).toBe(FULL_DECK_SIZE - SET_SIZE);

  // Score history offcanvas for the player who just scored (also exercises the fix for
  // duplicate DOM ids between the live grid and the history cards -- see ScoreDetails.vue).
  await playerListItem(page, ALICE.name).click();
  await page.getByRole('button', { name: 'SHOW HISTORY', exact: true }).click();
  const history = page.getByRole('dialog').filter({ hasText: /SET n° 1/ });
  await expect(history).toBeVisible();
  // The scored set's cards, each drawn as an image named by its features.
  await expect(history.getByRole('img', { name: CARD_NAME })).toHaveCount(SET_SIZE);
  await history.getByRole('button', { name: 'Close' }).click();
  await expect(history).toBeHidden();

  await resetGame(page, 'SOFT');

  await expect.poll(() => cardsInPlay(page)).toBe(FULL_DECK_SIZE);
  await expect(playerListItem(page, ALICE.name)).toBeVisible();
  await expect(playerListItem(page, BOB.name)).toBeVisible();
});
