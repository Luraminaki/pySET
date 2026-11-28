/**
 * A game the backend no longer has (a server restart, or evicted after SESSION_TTL_SECONDS).
 */
import { test, expect } from '@playwright/test';
import { TEST_CONFIG, apiUrl } from './backend.mjs';
import { addPlayer, createGame, createJoinDialog, submitCreateJoin, uniqueGameId } from './helpers.mjs';

test('a lost game sends the player back to Create / Join, from where it can be recreated', async ({ page }) => {
  const gameId = uniqueGameId('lost');
  await createGame(page, gameId);
  await addPlayer(page, 'Gina', '#0a0b0c');

  // Wipes every session, as a restart would; the run is serial, no other test has a game open.
  const wipe = await page.request.post(apiUrl('delete_running_games'), { data: { secret: TEST_CONFIG.secret } });
  expect((await wipe.json()).status).toBe('SUCCESS');
  await page.getByRole('button', { name: 'START', exact: true }).click();

  const dialog = createJoinDialog(page);
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText(/expired/i)).toBeVisible();
  // The game list was refreshed: the lost game is no longer offered.
  await expect(dialog.locator('.accordion-button', { hasText: gameId })).toHaveCount(0);

  await submitCreateJoin(page, gameId);
});
