/**
 * Checks the static site `npm run generate` writes to flask/dist (node --test, after a build).
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';

/** The built site, as nuxt.config.ts's nitro.output.publicDir writes it. */
const DIST_DIR = new URL('../../dist/', import.meta.url);
/** Pages the server needs: the app shell, its SPA fallback, and the 404 page server_app.py checks. */
const REQUIRED_PAGES = ['index.html', '200.html', '404.html'];
/** End of an HTML document. */
const HTML_END = '</html>';

/**
 * Lists the HTML pages at the top of the built site.
 *
 * @returns {string[]} Their file names.
 */
function htmlPages() {
  return readdirSync(DIST_DIR).filter((name) => name.endsWith('.html'));
}

test('the build has every page the server needs', () => {
  const pages = htmlPages();
  for (const page of REQUIRED_PAGES) {
    assert.ok(pages.includes(page), `${page} is missing from dist/`);
  }
});

test('every built page is one whole document, with nothing after its end', () => {
  for (const page of htmlPages()) {
    const html = readFileSync(new URL(page, DIST_DIR), 'utf8').trimEnd();
    assert.ok(html.endsWith(HTML_END), `${page} has content after ${HTML_END}`);
    assert.equal(html.indexOf(HTML_END), html.length - HTML_END.length, `${page} holds more than one document end`);
  }
});

/** Font file extensions: the app draws its icons as inline SVG (components/MdiIcon.vue). */
const FONT_EXTENSIONS = ['.woff2', '.woff', '.ttf', '.eot'];

test('the build ships no font file', () => {
  const assets = readdirSync(new URL('_nuxt/', DIST_DIR));
  const fonts = assets.filter((name) => FONT_EXTENSIONS.some((extension) => name.endsWith(extension)));
  assert.deepEqual(fonts, []);
});
