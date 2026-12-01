// What a card id means: the backend encodes a card as one digit (1-3) per feature, in the order
// of pyset/modules/game/set.py's default features (Shape, Color, Shading, Amount), each digit
// being the flavor's position in pyset/modules/game/features.py.

/** Shape names, by flavor digit (every plural is the name plus "s"). */
const SHAPES = { 1: 'diamond', 2: 'squiggle', 3: 'oval' };
/** Color names, by flavor digit. */
const COLORS = { 1: 'purple', 2: 'red', 3: 'green' };
/** Shading names, by flavor digit. */
const SHADINGS = { 1: 'open', 2: 'striped', 3: 'solid' };
/** Symbol counts in words, by count. */
const COUNT_WORDS = { 1: 'one', 2: 'two', 3: 'three' };

/**
 * Reads a card's features from its id.
 *
 * @param {number | string} card - The card id, e.g. 1233.
 * @returns {{ shape: string, color: string, shading: string, count: number }} Its shape, color
 *     and shading names, e.g. "diamond", "red", "solid", and its symbol count, 1 to 3.
 */
export function cardFeatures(card) {
  const [shape, color, shading, amount] = String(card);
  return { shape: SHAPES[shape], color: COLORS[color], shading: SHADINGS[shading], count: Number(amount) };
}

/**
 * Describes a card in words, e.g. "three solid red diamonds".
 *
 * @param {number | string} card - The card id, e.g. 1233.
 * @returns {string} Its symbol count, shading, color and shape.
 */
export function cardName(card) {
  const { shape, color, shading, count } = cardFeatures(card);
  return `${COUNT_WORDS[count]} ${shading} ${color} ${count === 1 ? shape : `${shape}s`}`;
}
