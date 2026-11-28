/**
 * The backend the end-to-end run starts (see playwright.config.mjs): where it listens, the
 * configuration it runs with, and how to address its API.
 *
 * Kept free of Playwright imports so the config itself can read it.
 */
import { readFileSync } from 'node:fs';

/**
 * Backend origin. The page reaches it through the Nuxt dev server's /api proxy (nuxt.config.ts);
 * the tests call it directly, as another client would.
 */
export const BACKEND_URL = 'http://localhost:10000';

/** Configuration file the backend runs with during the e2e run, relative to the repo root. */
export const TEST_CONFIG_FILE = 'config.test.json';

/** Contents of TEST_CONFIG_FILE: the limits, timeouts and admin secret the backend applies. */
export const TEST_CONFIG = JSON.parse(readFileSync(new URL(`../../../${TEST_CONFIG_FILE}`, import.meta.url), 'utf8'));

/**
 * Builds the path of an API endpoint, as the frontend requests it.
 *
 * @param {string} endpoint - The endpoint's name, e.g. "submit_set".
 * @returns {string} Its path, e.g. "/api/app/submit_set/".
 */
export function apiPath(endpoint) {
  return `/api/app/${endpoint}/`;
}

/**
 * Builds the full URL of an API endpoint, for calls made outside the page (another client).
 *
 * @param {string} endpoint - The endpoint's name.
 * @returns {string} Its URL on BACKEND_URL.
 */
export function apiUrl(endpoint) {
  return `${BACKEND_URL}${apiPath(endpoint)}`;
}

/**
 * Builds a URL matcher for page.route() that catches one API endpoint.
 *
 * @param {string} endpoint - The endpoint's name.
 * @returns {(url: URL) => boolean} True for that endpoint's URL.
 */
export function isApi(endpoint) {
  return (url) => url.pathname === apiPath(endpoint);
}
