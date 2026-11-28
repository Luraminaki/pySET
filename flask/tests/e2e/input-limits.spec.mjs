/**
 * The Create/Join and player forms accept exactly what the backend does: it strips game ids,
 * secrets and player names, then rejects (never truncates) a value outside its limits.
 */
import { test, expect } from '@playwright/test';
import { TEST_CONFIG, apiPath } from './backend.mjs';
import {
  addPlayer,
  createGame,
  createJoinDialog,
  okButton,
  GAME_ID_LABEL,
  GAME_PASSWORD_LABEL,
  PLAYER_COLOR_LABEL,
  ALICE,
  BOB,
  GAME_PASSWORD,
  openApp,
  submitCreateJoin,
  typePlayerName,
  uniqueGameId,
} from './helpers.mjs';

/** Two characters once stripped: under the 3-character minimum of a game id and a player name. */
const PADDED_SHORT_TEXT = '  ab';
/** Blank once stripped, though its raw length meets the 3-character minimum. */
const BLANK_TEXT = '   ';
/** Padding around a value the backend strips, so the value must still be valid without it. */
const PADDING = '  ';

test('the game id is checked once trimmed', async ({ page }) => {
  await openApp(page);
  const dialog = createJoinDialog(page);

  await dialog.getByLabel(GAME_ID_LABEL, { exact: true }).fill(PADDED_SHORT_TEXT);

  await expect(dialog.getByRole('button', { name: 'CREATE / JOIN', exact: true })).toBeDisabled();
});

test('the game id and secret are sent trimmed', async ({ page }) => {
  const gameId = uniqueGameId('trimmed');
  await openApp(page);
  const initRequest = page.waitForRequest((request) => new URL(request.url()).pathname === apiPath('init_set_game'));

  await submitCreateJoin(page, `${PADDING}${gameId}${PADDING}`, `${PADDING}${GAME_PASSWORD}${PADDING}`);

  expect(JSON.parse((await initRequest).postData())).toEqual({ gameID: gameId, gameSecret: GAME_PASSWORD });
});

test('a game secret stops at SESSION_NAME_MAX_CHARS', async ({ page }) => {
  const maxChars = TEST_CONFIG.SESSION_NAME_MAX_CHARS;
  await openApp(page);
  const secretInput = createJoinDialog(page).getByLabel(GAME_PASSWORD_LABEL, { exact: true });

  await secretInput.fill('s'.repeat(maxChars + 1));

  await expect(secretInput).toHaveValue('s'.repeat(maxChars));
});

for (const [label, name] of [['padded to the minimum', PADDED_SHORT_TEXT], ['blank', BLANK_TEXT]]) {
  test(`a player name ${label} is refused`, async ({ page }) => {
    await createGame(page, uniqueGameId('name'));

    const dialog = await typePlayerName(page, name);

    await expect(okButton(dialog)).toBeDisabled();
  });
}

test('a player name differing only by trailing spaces is a duplicate', async ({ page }) => {
  await createGame(page, uniqueGameId('duplicate'));
  await addPlayer(page, ALICE);

  const dialog = await typePlayerName(page, `${ALICE.name}${PADDING}`);
  // A free color: only the name may disable OK.
  await dialog.getByLabel(PLAYER_COLOR_LABEL, { exact: true }).fill(BOB.color);

  await expect(okButton(dialog)).toBeDisabled();
});
