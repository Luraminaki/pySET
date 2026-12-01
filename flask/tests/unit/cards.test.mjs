/**
 * Unit tests of assets/cards.js (node --test, no browser).
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cardFeatures, cardName } from '../../assets/cards.js';

test('a card with several symbols is named in the plural', () => {
  // Shape 1 (diamond), color 2 (red), shading 3 (solid), amount 3.
  assert.equal(cardName(1233), 'three solid red diamonds');
});

test('a card with one symbol is named in the singular', () => {
  assert.equal(cardName(3111), 'one open purple oval');
});

test('a squiggle card reads its shape, shading and color', () => {
  assert.equal(cardName('2322'), 'two striped green squiggles');
});

test('every card of the deck has its own well-formed name', () => {
  const digits = ['1', '2', '3'];
  const deck = digits.flatMap((a) => digits.flatMap((b) => digits.flatMap((c) => digits.map((d) => `${a}${b}${c}${d}`))));
  const names = deck.map(cardName);

  // 3 ** 4 cards: one flavor digit (1-3) for each of the 4 features.
  assert.equal(deck.length, 81);
  assert.equal(new Set(names).size, deck.length);
  for (const name of names) {
    assert.match(name, /^(one|two|three) (open|striped|solid) (purple|red|green) (diamond|squiggle|oval)s?$/);
  }
});

test('a card id given as a string reads the same as a number', () => {
  assert.equal(cardName('1233'), cardName(1233));
});

test('a card id reads as its features, the count as a number', () => {
  assert.deepEqual(cardFeatures(2312), { shape: 'squiggle', color: 'green', shading: 'open', count: 2 });
});
