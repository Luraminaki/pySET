/**
 * Shared steps and SET-deck knowledge for the end-to-end specs.
 *
 * Every step waits on real UI state through web-first assertions (never on a sleep or an instant
 * snapshot), so a slow round-trip only makes a step slower, never wrong.
 */
import { expect } from '@playwright/test';
import { apiPath } from './backend.mjs';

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
/** Name of the button opening the "ADD" dialog (its icon is aria-hidden, so not part of it). */
export const ADD_PLAYER_BUTTON = 'Add player';
/** Start of the drawing pile counter's text (SetGrid.vue): "Drawing pile: <N> card(s)". */
const DRAW_PILE_LABEL = 'Drawing pile:';
/** Matches the grid cards a hint highlights (SetCard.vue's "border-warning" class). */
const HINTED_CARD_SELECTOR = `${GRID_CARD_SELECTOR}.border-warning`;
/** Name of the button calling a SET (TurnControl.vue); it turns into SUBMIT_SET_BUTTON. */
export const SET_BUTTON = 'SET!';
/** Name of the button sending the selected cards, shown while a player is submitting. */
export const SUBMIT_SET_BUTTON = 'Submit SET';
/** Label of the Create/Join dialog's game id input. */
export const GAME_ID_LABEL = 'Game ID';
/** Label of the Create/Join dialog's password input, for a new game. */
export const GAME_PASSWORD_LABEL = 'Game password';
/** Label of the "ADD" dialog's color input. */
export const PLAYER_COLOR_LABEL = 'Player color';
/** Matches the notice of a penalty, "<N>s penalty applied to <player>" (TurnTimers.vue). */
export const PENALTY_NOTICE = /penalty applied to/i;
/** Matches the toasts bootstrap-vue-next's orchestrator renders, the penalty notice included. */
export const TOAST_SELECTOR = '.toast';
/** A card's accessible name: its symbol count, shading, color and shape, e.g. "two open red ovals". */
export const CARD_NAME = /^(one|two|three) (open|striped|solid) (purple|red|green) (diamond|squiggle|oval)s?$/;
/** End of a hinted card's accessible name (SetCard.vue), e.g. "three solid red diamonds, hinted". */
export const HINTED_NAME_SUFFIX = ', hinted';

/**
 * The players the specs add. Each test plays its own game, so the same cast serves every test;
 * within a game, names and colors only have to be distinct.
 */
export const ALICE = { name: 'Alice', color: '#ff0000' };
/** A second player, for the games that need two. */
export const BOB = { name: 'Bob', color: '#00ff00' };
/** Password of the password-protected games the specs create. */
export const GAME_PASSWORD = 'secret123';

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
 * Locates the "Create / Join" dialog, the app's first screen.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {import('@playwright/test').Locator} The dialog.
 */
export function createJoinDialog(page) {
  return page.getByRole('dialog', { name: 'Create / Join', exact: true });
}

/**
 * Fills the "Create / Join" dialog's NEW form and submits it, then waits for the game screen.
 *
 * @param {import('@playwright/test').Page} page - The app page, showing the dialog.
 * @param {string} gameId - The game to create or join.
 * @param {string} password - The game's password; empty for a game anyone can join.
 */
export async function submitCreateJoin(page, gameId, password = '') {
  const dialog = createJoinDialog(page);
  await dialog.getByLabel(GAME_ID_LABEL, { exact: true }).fill(gameId);
  if (password) {
    // Exact: each listed password-protected game has its own (collapsed) password input.
    await dialog.getByLabel(GAME_PASSWORD_LABEL, { exact: true }).fill(password);
  }
  await dialog.getByRole('button', { name: 'CREATE / JOIN', exact: true }).click();
  await expect(page.getByRole('button', { name: ADD_PLAYER_BUTTON, exact: true })).toBeVisible();
}

/**
 * Opens the app and waits for its first screen, the "Create / Join" dialog.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 */
export async function openApp(page) {
  await page.goto('/');
  await expect(createJoinDialog(page)).toBeVisible({ timeout: APP_FIRST_RENDER_TIMEOUT_MS });
}

/**
 * Opens the app and creates (or joins) a game, then waits for the game screen.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} gameId - The game to create or join.
 * @param {string} password - The game's password; empty for a game anyone can join.
 */
export async function createGame(page, gameId, password = '') {
  await openApp(page);
  await submitCreateJoin(page, gameId, password);
}

/**
 * Adds a human player through the "ADD" dialog and waits for them in the players list.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {{ name: string, color: string }} player - The player's name, and color as "#rrggbb".
 */
export async function addPlayer(page, { name, color }) {
  const dialog = await typePlayerName(page, name);
  await dialog.getByLabel(PLAYER_COLOR_LABEL, { exact: true }).fill(color);
  // The click waits for OK to be enabled, i.e. for the name and color to pass validation.
  await okButton(dialog).click();

  await expect(dialog).toBeHidden();
  await expect(playerListItem(page, name)).toBeVisible();
}

/**
 * Opens the "ADD" dialog and types a player name, without confirming.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} name - The name to type.
 * @returns {Promise<import('@playwright/test').Locator>} The open dialog.
 */
export async function typePlayerName(page, name) {
  await page.getByRole('button', { name: ADD_PLAYER_BUTTON, exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'ADD', exact: true });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel('Player name', { exact: true }).fill(name);
  return dialog;
}

/**
 * Locates a dialog's OK button.
 *
 * @param {import('@playwright/test').Locator} dialog - The dialog.
 * @returns {import('@playwright/test').Locator} Its OK button.
 */
export function okButton(dialog) {
  return dialog.getByRole('button', { name: 'OK', exact: true });
}

/**
 * Expands a player's entry in the players list, showing their stats.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} name - The player's name.
 */
export async function openPlayerDetails(page, name) {
  const header = playerListItem(page, name);
  await header.click();
  await expect(header).toHaveAttribute('aria-expanded', 'true');
}

/**
 * Locates the HINT button.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {import('@playwright/test').Locator} The button.
 */
export function hintButton(page) {
  return page.getByRole('button', { name: 'HINT', exact: true });
}

/**
 * Starts a game that has players, and waits until it runs.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 */
export async function startGame(page) {
  await page.getByRole('button', { name: 'START', exact: true }).click();
  await expect(page.getByRole('button', { name: 'PAUSE', exact: true })).toBeVisible();
}

/**
 * Counts the page's calls to an API endpoint, from now on.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} endpoint - The endpoint's name, e.g. "apply_penalty".
 * @returns {{ count: number }} Live counter, updated on each call.
 */
export function countApiCalls(page, endpoint) {
  const counter = { count: 0 };
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === apiPath(endpoint)) {
      counter.count += 1;
    }
  });
  return counter;
}

/**
 * Locates a card on the live grid.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string} id - The card's id, e.g. "1231".
 * @returns {import('@playwright/test').Locator} The card's button.
 */
export function gridCard(page, id) {
  return page.locator(`#${CARD_ID_PREFIX}${id}`);
}

/**
 * Opens the "Reset game?" dialog and picks a reset.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {'SOFT' | 'HARD'} kind - SOFT keeps the players, HARD drops them.
 */
export async function resetGame(page, kind) {
  await page.getByRole('button', { name: 'RESET', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'Reset game?', exact: true });
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: kind, exact: true }).click();
  await expect(dialog).toBeHidden();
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
  return cardIds(gridCards(page));
}

/**
 * Locates every card on the live grid.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {import('@playwright/test').Locator} The grid's card buttons, in display order.
 */
export function gridCards(page) {
  return page.locator(GRID_CARD_SELECTOR);
}

/**
 * Reads the ids of the cards a hint highlights.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @returns {Promise<string[]>} Their ids, in display order.
 */
export function hintedCardIds(page) {
  return cardIds(page.locator(HINTED_CARD_SELECTOR));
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
  await page.getByRole('button', { name: SET_BUTTON, exact: true }).click();
  if (pickPlayer) {
    const dialog = page.getByRole('dialog', { name: 'Select player', exact: true });
    await expect(dialog).toBeVisible();
    await dialog.getByRole('button', { name: pickPlayer, exact: true }).click();
    await expect(dialog).toBeHidden();
  }
  // The button turns into "Submit SET" once the player is SUBMITTING, which enables the cards.
  await expect(page.getByRole('button', { name: SUBMIT_SET_BUTTON, exact: true })).toBeVisible();
}

/**
 * Selects grid cards for submission, waiting for each to show as selected.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string[]} ids - The ids of the cards to select.
 */
export async function selectCards(page, ids) {
  for (const id of ids) {
    const card = gridCard(page, id);
    await card.click();
    await expect(card).toHaveAttribute('aria-pressed', 'true');
  }
}

/**
 * Asks for a hint, calls SET and selects the hinted cards, ready for "Submit SET".
 *
 * HINT only highlights a valid SET (the "border-warning" class), and "SET!" clears that highlight:
 * the hinted cards still have to be picked for submission.
 *
 * @param {import('@playwright/test').Page} page - The app page.
 * @param {string | undefined} pickPlayer - The player calling SET, as for callSet().
 * @returns {Promise<string[]>} The ids of the hinted (and now selected) cards.
 */
export async function submitHintedSet(page, pickPlayer) {
  await hintButton(page).click();
  await expect(page.locator(HINTED_CARD_SELECTOR)).toHaveCount(SET_SIZE);
  const hintedIds = await hintedCardIds(page);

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
