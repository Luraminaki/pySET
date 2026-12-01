/**
 * Unit tests of components/CardFace.js (node --test, rendered to markup by Vue's server renderer).
 *
 * They check the drawing's structure (symbols, ink, shading), not its pixels.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createSSRApp, h } from 'vue';
import { renderToString } from 'vue/server-renderer';
import CardFace from '../../components/CardFace.js';

/** Flavor digits of every feature: a card id is one of them per feature. */
const DIGITS = ['1', '2', '3'];
/** Every card of the deck, by id: Shape, Color, Shading, Amount. */
const DECK = DIGITS.flatMap((a) => DIGITS.flatMap((b) => DIGITS.flatMap((c) => DIGITS.map((d) => `${a}${b}${c}${d}`))));
/** Expected ink by color digit: purple, red, green. */
const INK = { 1: '#613394', 2: '#ed1c24', 3: '#14a750' };
/** A card's accessible name, for the labelled case. */
const LABEL = 'three solid red diamonds';

/**
 * Renders cards in one app, as on the board, where their SVG ids share a page.
 *
 * @param {Array<{ card: string, label?: string }>} faces - The CardFace props of each drawing.
 * @returns {Promise<string>} The markup of all the drawings, in order.
 */
function render(faces) {
  return renderToString(createSSRApp({ render: () => faces.map((props) => h(CardFace, props)) }));
}

/**
 * Splits rendered markup into one string per drawing.
 *
 * @param {string} html - Markup of several drawings.
 * @returns {string[]} Each <svg> element.
 */
function drawings(html) {
  return html.match(/<svg[\s\S]*?<\/svg>/g);
}

/**
 * Reads the symbols of one drawing.
 *
 * @param {string} svg - A drawing's markup.
 * @returns {Array<{ d: string, transform: string, fill: string, stroke: string }>} Its paths' attributes.
 */
function symbols(svg) {
  return [...svg.matchAll(/<path ([^>]*)>/g)].map(([, attributes]) => Object.fromEntries(
    [...attributes.matchAll(/([\w-]+)="([^"]*)"/g)].map(([, name, value]) => [name, value]),
  ));
}

test('every card draws its count of symbols, in its color and shading', async () => {
  const svgs = drawings(await render(DECK.map((card) => ({ card }))));
  assert.equal(svgs.length, 81);
  DECK.forEach((card, index) => {
    const [, color, shading, amount] = card;
    const paths = symbols(svgs[index]);
    assert.equal(paths.length, Number(amount), card);
    for (const path of paths) {
      assert.equal(path.stroke, INK[color], card);
      if (shading === '1') {
        assert.equal(path.fill, 'none', card);
      } else if (shading === '3') {
        assert.equal(path.fill, INK[color], card);
      } else {
        // Striped: filled with the drawing's own stripes, drawn in the card's ink.
        const [, patternId] = path.fill.match(/^url\(#(.+)\)$/);
        assert.match(svgs[index], new RegExp(`<pattern id="${patternId}"[^>]*><rect [^>]*fill="${INK[color]}"`), card);
      }
    }
  });
});

test('each shape has one outline, distinct from the others', async () => {
  const svgs = drawings(await render(DECK.map((card) => ({ card }))));
  const outlines = { 1: new Set(), 2: new Set(), 3: new Set() };
  DECK.forEach((card, index) => {
    for (const path of symbols(svgs[index])) {
      outlines[card[0]].add(path.d);
    }
  });
  for (const shape of DIGITS) {
    assert.equal(outlines[shape].size, 1, `shape ${shape} drawn with several outlines`);
  }
  assert.equal(new Set(DIGITS.map((shape) => [...outlines[shape]][0])).size, 3);
});

test('symbols sit side by side, centered on the card', async () => {
  const svgs = drawings(await render([{ card: '1111' }, { card: '1112' }, { card: '1113' }]));
  const positions = svgs.map((svg) => symbols(svg).map((path) => path.transform));
  assert.deepEqual(positions, [
    ['translate(128 82)'],
    ['translate(92 82)', 'translate(164 82)'],
    ['translate(56 82)', 'translate(128 82)', 'translate(200 82)'],
  ]);
});

test('striped cards on one page each fill with their own stripes', async () => {
  const svgs = drawings(await render([{ card: '1121' }, { card: '1221' }]));
  const [purpleFill, redFill] = svgs.map((svg) => symbols(svg)[0].fill);
  assert.notEqual(purpleFill, redFill);
});

test('an unlabelled drawing is hidden from assistive technologies', async () => {
  const [svg] = drawings(await render([{ card: '1233' }]));
  assert.match(svg, /aria-hidden="true"/);
  assert.doesNotMatch(svg, /role=|aria-label=/);
});

test('a labelled drawing is an image named by its label', async () => {
  const [svg] = drawings(await render([{ card: '1233', label: LABEL }]));
  assert.match(svg, /role="img"/);
  assert.match(svg, new RegExp(`aria-label="${LABEL}"`));
  assert.doesNotMatch(svg, /aria-hidden=/);
});
