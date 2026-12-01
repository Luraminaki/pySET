/**
 * The game screen on a phone: a playable board, the players panel under it, no sideways scroll.
 */
import { test, expect } from '@playwright/test';
import { addPlayer, createGame, gridCards, startGame, uniqueGameId, ALICE } from './helpers.mjs';

/**
 * Phone viewports: the most common phone width (iPhone X to 15 mini, many Android phones), and
 * the narrowest still in use (iPhone SE 1st generation), which leaves the cards the least room.
 */
const PHONE_VIEWPORTS = [{ width: 375, height: 812 }, { width: 320, height: 568 }];
/**
 * Narrowest a grid card may be, in CSS px. A card is 258:167 (components/CardFace.js), so a
 * 75 px wide card is 48.5 px high: just over the 48 px touch target Material Design asks for,
 * and above WCAG 2.5.8's 24 px minimum target size. Phones once squeezed them to 6 to 12 px.
 */
const MIN_CARD_WIDTH_PX = 75;

/**
 * Locates one of the game screen's two panels by its title.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string | RegExp} title - The panel's title (components/SetGame.vue).
 * @returns {import('@playwright/test').Locator} The panel.
 */
function panel(page, title) {
  // Grid cards are .card buttons too, but have no heading.
  return page.locator('.card', { has: page.getByRole('heading', { name: title, exact: true }) });
}

for (const viewport of PHONE_VIEWPORTS) {
  test.describe(`${viewport.width} px wide`, () => {
    test.use({ viewport });

    test.beforeEach(async ({ page }) => {
      await createGame(page, uniqueGameId('phone'));
      await addPlayer(page, ALICE);
      await startGame(page);
    });

    test('every grid card is wide enough to tap', async ({ page }) => {
      const cards = await gridCards(page).all();
      expect(cards.length).toBeGreaterThan(0);
      for (const card of cards) {
        const box = await card.boundingBox();
        expect(box.width).toBeGreaterThanOrEqual(MIN_CARD_WIDTH_PX);
      }
    });

    test('the page does not scroll sideways', async ({ page }) => {
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBe(0);
    });

    test('the players panel sits under the board', async ({ page }) => {
      const board = await panel(page, 'SET').boundingBox();
      const players = await panel(page, /^PLAYERS?$/).boundingBox();
      expect(players.y).toBeGreaterThanOrEqual(board.y + board.height);
    });
  });
}
