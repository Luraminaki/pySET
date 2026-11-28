// What a card id means, for people: the backend encodes a card as one digit (1-3) per feature,
// in the order of pyset/modules/game/set.py's default features (Shape, Color, Shading, Amount),
// each digit being the flavor's position in pyset/modules/game/features.py.

/** Shape names, singular and plural, by flavor digit. */
const SHAPES = {
  1: ['diamond', 'diamonds'],
  2: ['squiggle', 'squiggles'],
  3: ['oval', 'ovals'],
};
/** Color names, by flavor digit. */
const COLORS = { 1: 'purple', 2: 'red', 3: 'green' };
/** Shading names, by flavor digit. */
const SHADINGS = { 1: 'open', 2: 'striped', 3: 'solid' };
/** Symbol counts, in words, by flavor digit. */
const AMOUNTS = { 1: 'one', 2: 'two', 3: 'three' };

/**
 * Describes a card in words, e.g. "three solid red diamonds".
 *
 * @param {number | string} card - The card id, e.g. 1233.
 * @returns {string} Its symbol count, shading, color and shape.
 */
export function cardName(card) {
  const [shape, color, shading, amount] = String(card);
  const [singular, plural] = SHAPES[shape];
  return `${AMOUNTS[amount]} ${SHADINGS[shading]} ${COLORS[color]} ${amount === '1' ? singular : plural}`;
}
