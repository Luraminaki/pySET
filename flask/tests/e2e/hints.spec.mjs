import { test, expect } from '@playwright/test';
import { isApi } from './backend.mjs';
import { addPlayer, createGame, gridCardIds, hintedCardIds, startGame, uniqueGameId, SET_SIZE } from './helpers.mjs';

test('every hint highlights its cards, even right after another hint', async ({ page }) => {
  await createGame(page, uniqueGameId('hints'));
  await addPlayer(page, 'Hugo', '#224466');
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

  for (const hint of hints) {
    await page.getByRole('button', { name: 'HINT', exact: true }).click();
    await expect.poll(async () => (await hintedCardIds(page)).sort()).toEqual([...hint].sort());
  }
});
