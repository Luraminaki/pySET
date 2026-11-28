// The backend API, always on the page's own origin: the Python server serves the built app and
// its API together, and in development Nitro's devProxy forwards /api to the backend (see
// nuxt.config.ts). Results are returned, never shown: the stores decide what the player sees.

/** How long a call may take before it fails with TIMEOUT, in milliseconds. */
export const API_TIMEOUT_MS = 10000;

/** Statuses of a successful call, in the backend's response envelope. */
const SUCCESS_STATUSES = ['SUCCESS', 'DONE', 'ONGOING'];

/** Error code of a call that never got an answer (network down, server down). */
const SERVER_UNREACHABLE = 'SERVER_UNREACHABLE';
/** Error code of a call that took longer than API_TIMEOUT_MS. */
const TIMEOUT = 'TIMEOUT';
/** Error code of an answer that isn't the backend's JSON (e.g. a proxy's HTML error page). */
const BAD_RESPONSE = 'BAD_RESPONSE';

/**
 * Plain messages for the error codes a call can end with: the backend's ApiError codes, the
 * game's own refusals (add_player, remove_player) and this module's transport codes. A code
 * missing here is shown as it is, so nothing is ever hidden.
 */
const ERROR_MESSAGES = {
  PARAMS_ERROR: 'The server refused the request as malformed',
  MAX_SESSIONS_REACHED: 'The server is full, try again later',
  INVALID_GAME_ID: 'Invalid game id',
  GAME_ID_DOES_NOT_EXIST: 'This game no longer exists',
  NOT_ALLOWED: 'Not allowed in the game\'s current state',
  INVALID_PLAYER_NAME: 'Invalid player name',
  PLAYER_NOT_FOUND: 'Unknown player',
  PLAYER_UNDER_PENALTY: 'You are still under penalty',
  CARDS_NOT_FOUND: 'These cards are no longer on the board',
  INVALID_SECRET: 'Wrong game password',
  NOT_FOUND: 'Unknown request',
  INTERNAL_ERROR: 'The server failed, try again',
  MAX_PLAYER_REACHED: 'The game is full',
  PLAYER_NAME_ALREADY_EXISTS: 'This name is already taken',
  NO_PLAYER: 'The game has no player',
  PLAYER_DOES_NOT_EXIST: 'Unknown player',
  [SERVER_UNREACHABLE]: 'The server is unreachable, check your connection',
  [TIMEOUT]: 'The server took too long to answer, try again',
  [BAD_RESPONSE]: 'The server sent an unexpected answer, try again later',
};

/**
 * Builds a failed result.
 *
 * @param {string} error - The error code.
 * @returns {{ status: false, error: string, message: string }} The result, with its plain message.
 */
function failure(error) {
  // Own keys only: an inherited one (e.g. "toString") is no message.
  const message = Object.hasOwn(ERROR_MESSAGES, error) ? ERROR_MESSAGES[error] : (error || 'The request failed');
  return { status: false, error, message };
}

/**
 * Sends a request to an endpoint and decodes its JSON answer.
 *
 * @param {string} endpoint - The endpoint's name, e.g. "submit_set".
 * @param {object | undefined} body - The JSON body of a POST; none means a GET.
 * @returns {Promise<{ status: true, content: object } | { status: false, error: string, message: string }>}
 *   The decoded answer, or why there is none.
 */
async function fetchJson(endpoint, body) {
  const init = { signal: AbortSignal.timeout(API_TIMEOUT_MS) };
  if (body !== undefined) {
    init.method = 'POST';
    init.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`/api/app/${endpoint}/`, init);
  }
  catch (error) {
    console.error(`${endpoint}: ${error}`);
    return failure(error.name === 'TimeoutError' ? TIMEOUT : SERVER_UNREACHABLE);
  }

  let content;
  try {
    content = await response.json();
  }
  catch (error) {
    // The timeout also covers reading the body. Anything else: e.g. the HTML page of a 502 from
    // the host's proxy while the server restarts.
    console.error(`${endpoint}: HTTP ${response.status}, body unread or not JSON: ${error}`);
    return failure(error.name === 'TimeoutError' ? TIMEOUT : BAD_RESPONSE);
  }
  // An HTTP error is never a result, whatever its JSON says (get_config has no envelope to check).
  // The backend's own errors keep their code (e.g. NOT_FOUND with a 404, INTERNAL_ERROR with a 500).
  if (!response.ok) {
    console.error(`${endpoint}: HTTP ${response.status}`);
    return failure(content?.error || BAD_RESPONSE);
  }
  return { status: true, content };
}

/**
 * Fetches the backend's public configuration, the one endpoint answering without an envelope.
 *
 * @returns {Promise<{ status: true, content: object } | { status: false, error: string, message: string }>}
 *   The configuration, or why there is none.
 */
export function getConfig() {
  return fetchJson('get_config');
}

/**
 * Calls an endpoint answering in the backend's envelope ({status, error, ...}).
 *
 * @param {string} endpoint - The endpoint's name, e.g. "submit_set".
 * @param {object | undefined} body - The JSON body of a POST; none means a GET.
 * @returns {Promise<{ status: true, content: object } | { status: false, error: string, message: string }>}
 *   The answer when its status is a success, else its error code and plain message.
 */
export async function call(endpoint, body) {
  const resp = await fetchJson(endpoint, body);
  if (!resp.status) {
    return resp;
  }
  if (!SUCCESS_STATUSES.includes(resp.content.status)) {
    return failure(resp.content.error);
  }
  return resp;
}
