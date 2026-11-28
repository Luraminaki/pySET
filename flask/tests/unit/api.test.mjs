/**
 * Unit tests of assets/api.js (node --test, fetch mocked: no backend, no browser).
 */
import { afterEach, beforeEach, mock, test } from 'node:test';
import assert from 'node:assert/strict';
import { call, getConfig } from '../../assets/api.js';

/** An error code the frontend has no message for, which is also an Object.prototype key. */
const INHERITED_KEY_CODE = 'toString';

/**
 * Makes every fetch answer with a JSON body.
 *
 * @param {number} status - The HTTP status.
 * @param {object} body - The JSON body.
 */
function answerJson(status, body) {
  mock.method(globalThis, 'fetch', async () => Response.json(body, { status }));
}

beforeEach(() => {
  // The module logs every failure; the tests check results, not logs.
  mock.method(console, 'error', () => {});
});

afterEach(() => {
  mock.restoreAll();
});

test('a code that is an inherited object key is shown as it is', async () => {
  answerJson(200, { status: 'ERROR', error: INHERITED_KEY_CODE });

  const resp = await call('get_hints', {});

  assert.deepEqual(resp, { status: false, error: INHERITED_KEY_CODE, message: INHERITED_KEY_CODE });
});

test('a config answered with an HTTP 500 is a failure, not a config', async () => {
  answerJson(500, { status: 'ERROR', error: 'INTERNAL_ERROR' });

  const resp = await getConfig();

  assert.deepEqual(resp, { status: false, error: 'INTERNAL_ERROR', message: 'The server failed, try again' });
});

test("an HTTP error without the backend's JSON is an unexpected answer", async () => {
  mock.method(globalThis, 'fetch', async () => new Response('<html>Bad Gateway</html>', { status: 502 }));

  const resp = await getConfig();

  assert.equal(resp.error, 'BAD_RESPONSE');
});

test('a timeout while reading the answer is a timeout, not an unexpected answer', async () => {
  mock.method(globalThis, 'fetch', async () => ({
    ok: true,
    status: 200,
    json: async () => {
      throw new DOMException('signal timed out', 'TimeoutError');
    },
  }));

  const resp = await call('get_hints', {});

  assert.equal(resp.error, 'TIMEOUT');
});

test("the backend's own HTTP error keeps its code", async () => {
  answerJson(404, { status: 'ERROR', error: 'NOT_FOUND' });

  const resp = await call('no_such_endpoint', {});

  assert.deepEqual(resp, { status: false, error: 'NOT_FOUND', message: 'Unknown request' });
});
