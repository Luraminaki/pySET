import { test, expect } from '@playwright/test';
import { isApi } from './backend.mjs';
import {
  createGame,
  addPlayer,
  uniqueGameId,
  playerListItem,
  openPlayerDetails,
  okButton,
  ADD_PLAYER_BUTTON,
  ALICE,
  BOB,
  GAME_PASSWORD,
} from './helpers.mjs';

/** The AI player injected into the roster: the API can't add one (see PlayerScore.vue). */
const AI_PLAYER = { name: 'Robo', color: '#999999' };

test('joins a password-protected game', async ({ page }) => {
  const gameId = uniqueGameId('pwtest');
  await createGame(page, gameId, GAME_PASSWORD);

  await expect(page.getByRole('button', { name: ADD_PLAYER_BUTTON, exact: true })).toBeVisible();
});

test('adds and removes a player', async ({ page }) => {
  const gameId = uniqueGameId('playermgmt');
  await createGame(page, gameId);

  await addPlayer(page, ALICE);
  await addPlayer(page, BOB);
  await expect(playerListItem(page, ALICE.name)).toBeVisible();
  await expect(playerListItem(page, BOB.name)).toBeVisible();

  await playerListItem(page, ALICE.name).click();
  await page.getByRole('button', { name: `Delete player ${ALICE.name}`, exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'REMOVE', exact: true });
  await expect(dialog).toContainText(`Remove player ${ALICE.name}?`);
  await okButton(dialog).click();

  await expect(playerListItem(page, ALICE.name)).toHaveCount(0);
  await expect(playerListItem(page, BOB.name)).toBeVisible();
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
      ? [...body.players_stats, { ...human, ...AI_PLAYER, is_ai: true, difficulty: 'hard' }]
      : body.players_stats;
    await route.fulfill({ response, json: { ...body, players_stats: roster } });
  });

  await addPlayer(page, ALICE);
  await openPlayerDetails(page, AI_PLAYER.name);

  await expect(page.getByText('Difficulty: HARD', { exact: true })).toBeVisible();
});
