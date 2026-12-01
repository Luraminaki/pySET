/**
 * The face of a SET card, drawn as SVG from the card's id: 1 to 3 diamonds, squiggles or ovals,
 * purple, red or green, open, striped or solid.
 *
 * A render function rather than a single-file component, so the unit tests can render it in
 * Node without a build step (tests/unit/card-face.test.mjs).
 */
import { defineComponent, h, useId } from 'vue';
import { cardFeatures } from '../assets/cards.js';

/** Drawing width, in SVG units: the size of the card pictures this replaces, so the board keeps its layout. */
const VIEW_WIDTH = 258;
/** Drawing height, in SVG units. */
const VIEW_HEIGHT = 167;
/** Where the symbols' row sits: the middle of the middle symbol. */
const CENTER_X = 128;
const CENTER_Y = 82;
/** Distance between the centers of two neighbouring symbols, by shape (as on the printed cards). */
const SYMBOL_SPACINGS = { diamond: 72, squiggle: 66, oval: 74 };

/** Outline of each shape, centered on (0, 0): about 50 units wide and 110 high. */
const SHAPE_PATHS = {
  diamond: 'M0-59 27 0 0 59-27 0Z',
  oval: 'M-25-28.5a25 25 0 0 1 50 0v57a25 25 0 0 1-50 0Z',
  // Point-symmetric S-shaped band: each half is the other turned by 180 degrees.
  squiggle: 'M-16.7-52.5C-13.2-54.2-7.3-53.3-3-52.3 1.4-51.3 5.8-49.2 9.3-46.5 12.7-43.8 15.9-40 17.9-36.1 19.9-32.2 20.8-27.4 21.2-23 21.7-18.6 21.3-14 20.6-9.6 19.9-5.2 17.9-1.1 17.1 3.1 16.3 7.4 15.2 11.7 15.7 15.9 16.1 20.1 18.4 24 19.6 28.2 20.9 32.4 24.2 37.6 23 41.3 21.8 45 16.5 48.9 12.4 50.4 8.4 51.9 3.1 51.2-1.2 50.4-5.6 49.5-10.2 47.9-13.8 45.3-17.3 42.7-20.6 38.8-22.4 34.9-24.2 30.9-24.5 26-24.5 21.5-24.5 17.1-23.5 12.6-22.4 8.3-21.3 4-19.1 0-18.1-4.2-17.1-8.4-16-12.7-16.2-16.9-16.4-21.1-17.7-25.2-19.1-29.4-20.4-33.6-24.6-38.1-24.2-41.9-23.8-45.8-20.2-50.7-16.7-52.5Z',
};
/** Ink of each color, the same in both themes since the card face stays white. */
const COLOR_VALUES = { purple: '#613394', red: '#ed1c24', green: '#14a750' };
/** Outline width of each shading: a solid shape is all ink, its outline only smooths the edge. */
const OUTLINE_WIDTHS = { open: 6.5, striped: 5, solid: 2 };
/** Stripes of a striped shape: one every STRIPE_PERIOD units, STRIPE_THICKNESS thick. */
const STRIPE_PERIOD = 12;
const STRIPE_THICKNESS = 3;
/** Shifts the stripes so that one runs 42 units above the symbols' middle, as on the printed cards. */
const STRIPE_OFFSET = 4.25;

export default defineComponent({
  name: 'CardFace',
  props: {
    /** The card id, e.g. 1233 (see assets/cards.js). */
    card: { type: [Number, String], required: true },
    /** Names the drawing for assistive technologies; without it, the drawing is hidden from them. */
    label: { type: String, default: '' },
  },
  setup(props) {
    // One stripes pattern per drawing: SVG ids are page-wide and many cards show at once.
    const stripesId = useId();

    return () => {
      const { shape, color, shading, count } = cardFeatures(props.card);
      const ink = COLOR_VALUES[color];
      const fills = { open: 'none', striped: `url(#${stripesId})`, solid: ink };
      const children = [];
      if (shading === 'striped') {
        // userSpaceOnUse in each symbol's own (translated) space: the stripes line up across symbols.
        children.push(h('defs', [
          h('pattern', { id: stripesId, patternUnits: 'userSpaceOnUse', width: VIEW_WIDTH, height: STRIPE_PERIOD, y: STRIPE_OFFSET }, [
            h('rect', { width: VIEW_WIDTH, height: STRIPE_THICKNESS, fill: ink }),
          ]),
        ]));
      }
      for (let index = 0; index < count; index += 1) {
        const x = CENTER_X + (index - (count - 1) / 2) * SYMBOL_SPACINGS[shape];
        children.push(h('path', {
          'd': SHAPE_PATHS[shape],
          'transform': `translate(${x} ${CENTER_Y})`,
          'fill': fills[shading],
          'stroke': ink,
          'stroke-width': OUTLINE_WIDTHS[shading],
        }));
      }
      const naming = props.label ? { 'role': 'img', 'aria-label': props.label } : { 'aria-hidden': 'true' };
      // width/height give the drawing the old pictures' intrinsic size, which the board's columns
      // are sized from; the card-img class then stretches it to its column, keeping its ratio.
      return h('svg', {
        class: 'card-img bg-white',
        style: 'height: auto',
        width: VIEW_WIDTH,
        height: VIEW_HEIGHT,
        viewBox: `0 0 ${VIEW_WIDTH} ${VIEW_HEIGHT}`,
        focusable: 'false',
        ...naming,
      }, children);
    };
  },
});
