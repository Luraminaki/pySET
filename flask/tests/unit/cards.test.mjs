/**
 * Unit tests of assets/cards.js (node --test, no browser).
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cardName } from '../../assets/cards.js';

test('a card with several symbols is named in the plural', () => {
  // public/cards/1233.png shows three solid red diamonds.
  assert.equal(cardName(1233), 'three solid red diamonds');
});

test('a card with one symbol is named in the singular', () => {
  assert.equal(cardName(3111), 'one open purple oval');
});

test('every flavor of every feature has a name', () => {
  assert.equal(cardName('2322'), 'two striped green squiggles');
});

test('a card id given as a string reads the same as a number', () => {
  assert.equal(cardName('1233'), cardName(1233));
});
