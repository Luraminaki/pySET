import { test, expect } from '@playwright/test';
import { isApi } from './backend.mjs';
import { addPlayer, createGame, gridCardIds, hintedCardIds, gridCard, hintButton, startGame, uniqueGameId, ALICE, HINTED_NAME_SUFFIX, SET_SIZE } from './helpers.mjs';

/** A hinted card's accessible name: its features, then the hint marker. */
const HINTED_NAME = new RegExp(`${HINTED_NAME_SUFFIX}$`);

test('every hint highlights its cards, even right after another hint', async ({ page }) => {
  await createGame(page, uniqueGameId('hints'));
  await addPlayer(page, ALICE);
  await startGame(page);

  // Two disjoint groups of grid cards, served as the hints: highlighting doesn't check that they
  // form a SET, and disjoint groups tell the second hint from a leftover of the first.
  const gridIds = await gridCardIds(page);
  const hints = [gridIds.slice(0, SET_SIZE), gridIds.slice(SET_SIZE, 2 * SET_SIZE)];
  let hintIndex = 0;
  await page.route(isApi('get_hints'), async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    await route.fulfill({ response, json: { ...body, sets: [hints[hintIndex].map(Number)] } });
    hintIndex += 1;
  });

  for (const [index, hint] of hints.entries()) {
    await hintButton(page).click();
    await expect.poll(async () => (await hintedCardIds(page)).sort()).toEqual([...hint].sort());
    // Not only a border color: the hint is part of each card's accessible name.
    for (const id of hint) {
      await expect(gridCard(page, id)).toHaveAccessibleName(HINTED_NAME);
    }
    for (const id of hints[index - 1] ?? []) {
      await expect(gridCard(page, id)).not.toHaveAccessibleName(HINTED_NAME);
    }
  }
});
