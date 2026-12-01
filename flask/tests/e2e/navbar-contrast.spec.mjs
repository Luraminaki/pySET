/**
 * The navbar's buttons stay readable in both themes: WCAG AA contrast against the navbar.
 */
import { test, expect } from '@playwright/test';
import { openApp } from './helpers.mjs';

/** WCAG 2.x level AA minimum contrast ratio for normal-size text (success criterion 1.4.3). */
const WCAG_AA_TEXT_CONTRAST = 4.5;
/** The navbar buttons checked: the theme toggle (named after the other theme) and HELP. */
const NAVBAR_BUTTONS = [/^(LIGHT|DARK)$/, 'HELP'];
/** What the page is painted on where no element sets a background: an opaque white canvas. */
const CANVAS = { red: 255, green: 255, blue: 255, alpha: 1 };
/** sRGB channel values at or below this are on the linear part of the transfer curve (WCAG 2.x). */
const SRGB_LINEAR_LIMIT = 0.04045;

/**
 * Parses a computed CSS color, as getComputedStyle() gives it.
 *
 * @param {string} css - "rgb(r, g, b)" or "rgba(r, g, b, a)".
 * @returns {{ red: number, green: number, blue: number, alpha: number }} Its channels, 0-255,
 *   and its opacity, 0-1.
 * @throws {Error} If the color has another form.
 */
function parseColor(css) {
  const match = /^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/.exec(css);
  if (match === null) {
    throw new Error(`Unexpected computed color: ${css}`);
  }
  // An opaque color has no alpha group: it matches as undefined.
  const [red, green, blue, alpha = '1'] = match.slice(1);
  return { red: Number(red), green: Number(green), blue: Number(blue), alpha: Number(alpha) };
}

/**
 * Paints a possibly translucent color over an opaque one.
 *
 * @param {{ red: number, green: number, blue: number, alpha: number }} top - The color on top.
 * @param {{ red: number, green: number, blue: number, alpha: number }} under - The opaque color under it.
 * @returns {{ red: number, green: number, blue: number, alpha: number }} The opaque result.
 */
function paintOver(top, under) {
  const mix = (channel) => (top[channel] * top.alpha) + (under[channel] * (1 - top.alpha));
  return { red: mix('red'), green: mix('green'), blue: mix('blue'), alpha: 1 };
}

/**
 * Computes a color's relative luminance, as WCAG 2.x defines it.
 *
 * @param {{ red: number, green: number, blue: number }} color - An opaque color.
 * @returns {number} Its luminance, from 0 (black) to 1 (white).
 */
function luminance({ red, green, blue }) {
  const linear = (channel) => {
    const value = channel / 255;
    return value <= SRGB_LINEAR_LIMIT ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  };
  return (0.2126 * linear(red)) + (0.7152 * linear(green)) + (0.0722 * linear(blue));
}

/**
 * Computes the contrast ratio of an element's text against what is painted behind it.
 *
 * Once its transitions end, the backgrounds of the element and its ancestors are painted in turn over the canvas, then the
 * text color over the result. The buttons' icons are filled with currentColor, so this covers
 * them too.
 *
 * @param {import('@playwright/test').Locator} element - The element.
 * @returns {Promise<number>} The ratio, from 1 (invisible) to 21 (black on white).
 */
async function textContrast(element) {
  const { text, backgrounds } = await element.evaluate(async (node) => {
    // The app starts in the light theme and applies the system's once mounted: a button's colors
    // then fade to the new theme's (Bootstrap's .btn transition). Read the colors they settle on.
    await Promise.all(node.getAnimations().map((animation) => animation.finished));
    const layers = [];
    for (let layer = node; layer !== null; layer = layer.parentElement) {
      layers.push(getComputedStyle(layer).backgroundColor);
    }
    return { text: getComputedStyle(node).color, backgrounds: layers };
  });
  const behind = backgrounds.reverse().map(parseColor).reduce((under, top) => paintOver(top, under), CANVAS);
  const [lighter, darker] = [luminance(paintOver(parseColor(text), behind)), luminance(behind)].sort((a, b) => b - a);
  return (lighter + 0.05) / (darker + 0.05);
}

for (const colorScheme of ['light', 'dark']) {
  test.describe(`${colorScheme} theme`, () => {
    // The app follows the system theme until the user picks one (stores/app.js).
    test.use({ colorScheme });

    test('the navbar buttons have AA contrast against the navbar', async ({ page }) => {
      await openApp(page);
      const navbar = page.getByRole('navigation');
      for (const name of NAVBAR_BUTTONS) {
        const button = navbar.getByRole('button', { name, exact: true });
        await expect(button).toBeVisible();
        expect(await textContrast(button)).toBeGreaterThanOrEqual(WCAG_AA_TEXT_CONTRAST);
      }
    });
  });
}
