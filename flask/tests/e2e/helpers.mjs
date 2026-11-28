/**
 * Shared steps and SET-deck knowledge for the end-to-end specs.
 *
 * Every step waits on real UI state through web-first assertions (never on a sleep or an instant
 * snapshot), so a slow round-trip only makes a step slower, never wrong.
 */
import { expect } from '@playwright/test';

/**
 * Timeout for the app's first render: the Nuxt dev server compiles the page on demand on the
 * first navigation of a run, which can take well over the 10s default assertion timeout.
 */
export const APP_FIRST_RENDER_TIMEOUT_MS = 15000;

/** Cards in a full deck: 4 features with 3 flavors each (3 ** 4). */
export const FULL_DECK_SIZE = 81;
/** Cards in a SET, and cards a valid submission takes out of play. */
export const SET_SIZE = 3;
/**
 * Sum of a feature's three flavor digits (1 + 2 + 3): the flavor completing two different
 * flavors a and b is the one neither has, FLAVOR_DIGITS_SUM - a - b.
 */
const FLAVOR_DIGITS_SUM = 6;

/** DOM id prefix of a card on the live grid (SetCard.vue); history cards use "history-card-". */
const CARD_ID_PREFIX = 'card-';
/** Matches every card on the live grid, and only those. */
const GRID_CARD_SELECTOR = `[id^="${CARD_ID_PREFIX}"]`;
/**
 * Name of the button opening the "ADD" dialog. Not matched exactly: its icon font's glyph is
 * part of the button's accessible name.
 */
const ADD_PLAYER_BUTTON = 'Add player';
/** Start of the drawing pile counter's text (SetGrid.vue): "Drawing pile: <N> card(s)". */
const DRAW_PILE_LABEL = 'Drawing pile:';

/**
 * Builds a game id no earlier test of the run (on the shared backend) has used.
 *
 * @param {string} prefix - Readable start of the id, naming the test that owns the game.
 * @returns {string} The unique game id.
 */
export function uniqueGameId(prefix = 'test') {
  return `${prefix}${Date.now()}${Math.floor(Math.random() * 1000)}`;
}

/**
 * Locates a player's entry in the players list.
 *
 * bootstrap-vue-next keeps modal/offcanvas content mounted in the DOM even while hidden (e.g. the
 * "Select player" modal, the Create/Join game-list, the About modal's help text), so a plain
 * getByText() match on a player's name routinely resolves to more than one element. The players
 * list itself always renders as a BAccordionItem header (.accordion-button), which nothing hidden
 * happens to share -- scope to that instead of fighting every possible hidden duplicate.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} name - The player's name.
 * @returns {import('@playwright/test').Locator} The player's accordion header.
 */
export function playerListItem(page, name) {
  return page.locator('.accordion-button', { hasText: name });
}

/**
 * Opens the app and creates (or joins) a game, then waits for the game screen.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} gameId - The game to create or join.
 * @param {string} password - The game's password; empty for a game anyone can join.
 */
export async function createGame(page, gameId, password = '') {
  await page.goto('/');
  const dialog = page.getByRole('dialog', { name: 'Create / Join', exact: true });
  await expect(dialog).toBeVisible({ timeout: APP_FIRST_RENDER_TIMEOUT_MS });

  await dialog.getByPlaceholder(/^Game ID/).fill(gameId);
  if (password) {
    // Anchored: each listed password-protected game has its own (collapsed) "Password" input.
    await dialog.getByPlaceholder(/^Password \(/).fill(password);
  }
  await dialog.getByRole('button', { name: 'CREATE / JOIN', exact: true }).click();
  await expect(page.getByRole('button', { name: ADD_PLAYER_BUTTON })).toBeVisible();
}

/**
 * Adds a human player through the "ADD" dialog and waits for them in the players list.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} name - The player's name.
 * @param {string} color - The player's color, as "#rrggbb".
 */
export async function addPlayer(page, name, color) {
  await page.getByRole('button', { name: ADD_PLAYER_BUTTON }).click();
  const dialog = page.getByRole('dialog', { name: 'ADD', exact: true });
  await expect(dialog).toBeVisible();

  await dialog.getByPlaceholder(/^Player name/).fill(name);
  await dialog.locator('input[type="color"]').fill(color);
  // The click waits for OK to be enabled, i.e. for the name and color to pass validation.
  await dialog.getByRole('button', { name: 'OK', exact: true }).click();

  await expect(dialog).toBeHidden();
  await expect(playerListItem(page, name)).toBeVisible();
}

/**
 * Reads the ids of the cards a locator matches.
 *
 * @param {import('@playwright/test').Locator} cards - Grid cards.
 * @returns {Promise<string[]>} Their ids, one digit (flavor 1-3) per feature, e.g. "1231".
 */
function cardIds(cards) {
  return cards.evaluateAll(
    (elements, prefix) => elements.map((element) => element.id.slice(prefix.length)),
    CARD_ID_PREFIX,
  );
}

/**
 * Reads the ids of every card on the grid.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {Promise<string[]>} The grid's card ids, in display order.
 */
export function gridCardIds(page) {
  return cardIds(page.locator(GRID_CARD_SELECTOR));
}

/**
 * Counts the deck's cards still in play: the drawing pile plus the cards on the grid.
 *
 * The backend only moves cards from the pile to the grid (as many times as a deal without a SET
 * needs), and only a valid SET takes cards out of play -- so this is FULL_DECK_SIZE after a deal
 * and SET_SIZE less per valid SET, whatever the shuffle. Both are read in one pass so a re-render
 * between two separate reads can't mix an old pile size with a new grid.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {Promise<number>} The pile size plus the number of grid cards.
 */
export function cardsInPlay(page) {
  return page.evaluate(
    ([cardSelector, pileLabel]) => {
      const counter = [...document.querySelectorAll('p')].find((p) => p.textContent.startsWith(pileLabel));
      const pile = Number.parseInt(counter.textContent.slice(pileLabel.length), 10);
      return pile + document.querySelectorAll(cardSelector).length;
    },
    [GRID_CARD_SELECTOR, DRAW_PILE_LABEL],
  );
}

/**
 * Presses SET! and waits until the calling player may pick cards.
 *
 * With one human player the app picks them on its own; with several it pauses the game and asks
 * who called, in the "Select player" dialog.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string | undefined} pickPlayer - The player to pick in the "Select player" dialog; leave
 *   it out in a game with a single human player, where that dialog never opens.
 */
export async function callSet(page, pickPlayer) {
  await page.getByRole('button', { name: 'SET!', exact: true }).click();
  if (pickPlayer) {
    const dialog = page.getByRole('dialog', { name: 'Select player', exact: true });
    await expect(dialog).toBeVisible();
    await dialog.getByRole('button', { name: pickPlayer, exact: true }).click();
    await expect(dialog).toBeHidden();
  }
  // The button turns into "Submit SET" once the player is SUBMITTING, which lifts the overlay
  // that blocks card clicks.
  await expect(page.getByRole('button', { name: 'Submit SET', exact: true })).toBeVisible();
}

/**
 * Selects grid cards for submission, waiting for each to show as selected.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string[]} ids - The ids of the cards to select.
 */
export async function selectCards(page, ids) {
  for (const id of ids) {
    const card = page.locator(`#${CARD_ID_PREFIX}${id}`);
    await card.click();
    await expect(card).toHaveClass(/\bborder-info\b/);
  }
}

/**
 * Asks for a hint, calls SET and selects the hinted cards, ready for "Submit SET".
 *
 * HINT auto-selects a valid set of 3 cards (shown with the "border-warning" class), but clicking
 * "SET!" resets that selection first (see TurnControl's "untoggle-request" flow) -- so the hinted
 * cards have to be re-clicked afterwards to actually mark them for submission.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string | undefined} pickPlayer - The player calling SET, as for callSet().
 * @returns {Promise<string[]>} The ids of the hinted (and now selected) cards.
 */
export async function submitHintedSet(page, pickPlayer) {
  await page.getByRole('button', { name: 'HINT', exact: true }).click();
  const hintedCards = page.locator(`${GRID_CARD_SELECTOR}.border-warning`);
  await expect(hintedCards).toHaveCount(SET_SIZE);
  const hintedIds = await cardIds(hintedCards);

  await callSet(page, pickPlayer);
  await selectCards(page, hintedIds);
  return hintedIds;
}

/**
 * Names the one card that makes a SET with two others.
 *
 * @param {string} first - A card id.
 * @param {string} second - Another card id.
 * @returns {string} The completing card's id: per feature, the shared flavor when both cards
 *   have the same one, else the third flavor.
 */
export function completingCard(first, second) {
  return [...first]
    .map((flavor, feature) => {
      const other = second[feature];
      return flavor === other ? flavor : String(FLAVOR_DIGITS_SUM - Number(flavor) - Number(other));
    })
    .join('');
}

/**
 * Picks three of the given cards that are guaranteed not to form a SET.
 *
 * Two cards have exactly one completing card, so any third card other than that one makes an
 * invalid SET -- unlike three arbitrary cards, which form a SET about once in 79 deals.
 *
 * @param {string[]} ids - Distinct card ids, at least four (a grid has twelve or more).
 * @returns {string[]} The first two ids and a third one that doesn't complete them.
 * @throws {Error} If every card after the first two completes them (fewer than four cards).
 */
export function nonSetFrom(ids) {
  const [first, second, ...others] = ids;
  const completing = completingCard(first, second);
  const third = others.find((id) => id !== completing);
  if (third === undefined) {
    throw new Error(`No card in [${ids}] fails to complete ${first} and ${second} into a SET`);
  }
  return [first, second, third];
}
