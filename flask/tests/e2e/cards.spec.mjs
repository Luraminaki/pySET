/**
 * Grid cards as controls: buttons named by their features, usable only while picking a set.
 */
import { test, expect } from '@playwright/test';
import { addPlayer, callSet, createGame, gridCard, gridCardIds, startGame, uniqueGameId, ALICE, CARD_NAME } from './helpers.mjs';

test('cards are named buttons, enabled only while a player picks a set', async ({ page }) => {
  await createGame(page, uniqueGameId('cards'));
  await addPlayer(page, ALICE);
  await startGame(page);
  const [firstId] = await gridCardIds(page);
  const card = gridCard(page, firstId);

  await expect(card).toHaveRole('button');
  await expect(card).toHaveAccessibleName(CARD_NAME);
  await expect(card).toBeDisabled();

  await callSet(page);
  await expect(card).toHaveAttribute('aria-pressed', 'false');
  await card.click();
  await expect(card).toHaveAttribute('aria-pressed', 'true');
  await card.click();
  await expect(card).toHaveAttribute('aria-pressed', 'false');
});
