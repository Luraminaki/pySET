/**
 * Checks the SET-deck helpers the specs rely on, exhaustively over the full deck (no browser).
 */
import { test, expect } from '@playwright/test';
import { completingCard, nonSetFrom, FULL_DECK_SIZE, SET_SIZE } from './helpers.mjs';

/** Flavor digits of a feature, as in the backend's card ids. */
const FLAVORS = ['1', '2', '3'];
/** Features per card: one digit each in a card id. */
const FEATURES = 4;

/**
 * Lists every card id of the deck.
 *
 * @returns {string[]} The FULL_DECK_SIZE ids, from "1111" to "3333".
 */
function fullDeck() {
  let ids = [''];
  for (let feature = 0; feature < FEATURES; feature += 1) {
    ids = ids.flatMap((id) => FLAVORS.map((flavor) => id + flavor));
  }
  return ids;
}

/**
 * Tells whether cards form a SET, by a rule independent of completingCard(): per feature, three
 * flavors from 1-3 are all equal or all different exactly when their sum is a multiple of 3.
 *
 * @param {string[]} ids - SET_SIZE card ids.
 * @returns {boolean} True if the cards form a SET.
 */
function isSet(ids) {
  return [...ids[0]].every((_, feature) => ids.reduce((sum, id) => sum + Number(id[feature]), 0) % SET_SIZE === 0);
}

/**
 * Lists every ordered pair of distinct cards of the deck.
 *
 * @returns {[string, string][]} The pairs.
 */
function allPairs() {
  const deck = fullDeck();
  return deck.flatMap((first) => deck.filter((second) => second !== first).map((second) => [first, second]));
}

test('the deck helper lists every card once', () => {
  expect(new Set(fullDeck()).size).toBe(FULL_DECK_SIZE);
});

test('completingCard makes a SET with any two distinct cards', () => {
  const failures = allPairs().filter(([first, second]) => {
    const completing = completingCard(first, second);
    return completing === first || completing === second || !isSet([first, second, completing]);
  });
  expect(failures).toEqual([]);
});

test('nonSetFrom never returns a SET, even when the completing card comes first', () => {
  const deck = fullDeck();
  const failures = allPairs().filter(([first, second]) => {
    const completing = completingCard(first, second);
    const rest = deck.filter((id) => id !== first && id !== second && id !== completing);
    // The completing card right after the pair is the one third pick that must be skipped.
    const picked = nonSetFrom([first, second, completing, ...rest]);
    return picked[0] !== first || picked[1] !== second || isSet(picked);
  });
  expect(failures).toEqual([]);
});

test('nonSetFrom fails loudly when only the completing card is left to pick', () => {
  const [first, second] = ['1111', '2222'];
  expect(() => nonSetFrom([first, second, completingCard(first, second)])).toThrow(/No card/);
});
