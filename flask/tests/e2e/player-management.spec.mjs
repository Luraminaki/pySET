import { test, expect } from '@playwright/test';
import { isApi } from './backend.mjs';
import { createGame, addPlayer, uniqueGameId, playerListItem, openPlayerDetails } from './helpers.mjs';

/** Name of the AI player injected into the roster: the API can't add one (see PlayerScore.vue). */
const AI_NAME = 'Robo';

test('joins a password-protected game', async ({ page }) => {
  const gameId = uniqueGameId('pwtest');
  await createGame(page, gameId, 'secret123');

  await expect(page.locator('button:has-text("Add player")')).toBeVisible();
});

test('adds and removes a player', async ({ page }) => {
  const gameId = uniqueGameId('playermgmt');
  await createGame(page, gameId);

  await addPlayer(page, 'Carol', '#ff00ff');
  await addPlayer(page, 'Dave', '#00ffff');
  await expect(playerListItem(page, 'Carol')).toBeVisible();
  await expect(playerListItem(page, 'Dave')).toBeVisible();

  await page.click('button:has-text("Carol")');
  await page.getByRole('button', { name: 'Delete player Carol', exact: true }).click();
  await page.waitForSelector('text=Remove player Carol');
  await page.click('.modal.show button:has-text("OK")');

  await expect(playerListItem(page, 'Carol')).toHaveCount(0);
  await expect(playerListItem(page, 'Dave')).toBeVisible();
});

test("an AI player's difficulty shows without breaking the players list", async ({ page }) => {
  await createGame(page, uniqueGameId('aiplayer'));
  // The backend sends `difficulty` as a plain string (or null for a human).
  await page.route(isApi('get_players_infos'), async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    // Modelled on the first human, so it carries every stats key the backend sends.
    const [human] = body.players_stats;
    const roster = human
      ? [...body.players_stats, { ...human, name: AI_NAME, color: '#999999', is_ai: true, difficulty: 'hard' }]
      : body.players_stats;
    await route.fulfill({ response, json: { ...body, players_stats: roster } });
  });

  await addPlayer(page, 'Hal', '#111111');
  await openPlayerDetails(page, AI_NAME);

  await expect(page.getByText('Difficulty: HARD', { exact: true })).toBeVisible();
});
