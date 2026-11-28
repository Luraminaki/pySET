import { test, expect } from '@playwright/test';
import { apiUrl } from './backend.mjs';
import { addPlayer, createGame, startGame, submitHintedSet, uniqueGameId, SUBMIT_SET_BUTTON } from './helpers.mjs';

test('a set refused because another client paused the game reloads the board', async ({ page }) => {
  const gameId = uniqueGameId('refused');
  await createGame(page, gameId);
  await addPlayer(page, 'Ivy', '#336699');
  await startGame(page);
  await submitHintedSet(page);

  // Another player's browser pauses the game: submit_set now answers NOT_ALLOWED.
  const pause = await page.request.post(apiUrl('change_game_state'), { data: { gameID: gameId, enablePause: true } });
  expect((await pause.json()).status).toBe('SUCCESS');
  await page.getByRole('button', { name: SUBMIT_SET_BUTTON, exact: true }).click();

  await expect(page.getByRole('button', { name: 'RESUME', exact: true })).toBeVisible();
});
