import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { call, getConfig } from '~/assets/api.js';

/** Error code of every game call once the backend has lost the game (a restart, or its TTL). */
const LOST_GAME_ERROR = 'GAME_ID_DOES_NOT_EXIST';
/** Error code of a game call skipped because no game is joined any more. */
const NO_GAME_JOINED = 'NO_GAME_JOINED';
/** Error code of a game call whose answer came back after the player left that game. */
const GAME_LEFT = 'GAME_LEFT';
/** localStorage key of the theme the user picked; absent while the app follows the system. */
const THEME_STORAGE_KEY = 'pyset-theme';

/**
 * A call's result, as assets/api.js returns it.
 *
 * @typedef {{ status: true, content: object } | { status: false, error: string, message: string }} ApiResult
 */

// The app around a game: the backend's config and game list, the messages shown to the player,
// the theme, and the game joined -- whose credentials every game call carries.
export const useAppStore = defineStore('app', () => {
  // Empty until get_config answers (seconds on a cold start): the layout hides it meanwhile.
  const version = ref('');
  const config = ref({});
  const games = ref([]);
  // Null until the game list is loaded, so the game count never shows a made-up limit.
  const maxGames = ref(null);

  const message = ref({ show: false, title: '', text: '' });

  /**
   * Shows a message to the player, in a dialog they dismiss.
   *
   * @param {string} title - The dialog's title.
   * @param {string} text - The message.
   */
  function showMessage(title, text) {
    message.value = { show: true, title, text };
  }

  /**
   * Calls an endpoint, telling the player when it fails.
   *
   * @param {string} endpoint - The endpoint's name, e.g. "init_set_game".
   * @param {string} title - Title of the message shown on failure.
   * @param {object | undefined} body - The JSON body of a POST; none means a GET.
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function request(endpoint, title, body) {
    const resp = await call(endpoint, body);
    if (!resp.status) {
      showMessage(title, resp.message);
    }
    return resp;
  }

  /**
   * Reloads the list of running games.
   *
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function refreshGames() {
    const resp = await request('get_running_games', 'Session count');
    if (resp.status) {
      games.value = resp.content.games;
    }
    return resp;
  }

  /**
   * Loads the backend's config, then the game list.
   *
   * Without the config the app can't work (it holds every limit and timeout the backend applies):
   * a failure is said, rather than running on made-up values.
   *
   * @returns {Promise<ApiResult>} The first failed call's result, else the game list's.
   */
  async function loadConfig() {
    const resp = await getConfig();
    if (!resp.status) {
      console.error(`get_config failed: ${resp.error}`);
      showMessage('Loading pySET', resp.message);
      return resp;
    }

    config.value = resp.content;
    version.value = resp.content.version;

    const respGames = await refreshGames();
    if (respGames.status) {
      maxGames.value = config.value.MAX_SESSIONS;
    }
    return respGames;
  }

  const theme = ref('light');

  /**
   * Shows the app in a theme.
   *
   * @param {'light' | 'dark'} newTheme - The theme.
   */
  function applyTheme(newTheme) {
    theme.value = newTheme;
    document.documentElement.setAttribute('data-bs-theme', newTheme);
  }

  /**
   * Applies the stored theme, else the OS/browser preference.
   *
   * Until the user explicitly toggles (see toggleTheme), no choice is stored, so the app keeps
   * following the system preference live -- e.g. the OS switching to dark mode at sunset --
   * rather than freezing on whatever it resolved to at load.
   */
  function initTheme() {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored) {
      applyTheme(stored);
      return;
    }

    const media = window.matchMedia('(prefers-color-scheme: dark)');
    applyTheme(media.matches ? 'dark' : 'light');
    media.addEventListener('change', (event) => {
      if (!localStorage.getItem(THEME_STORAGE_KEY)) {
        applyTheme(event.matches ? 'dark' : 'light');
      }
    });
  }

  /** Switches between the light and dark themes, and remembers the choice. */
  function toggleTheme() {
    const newTheme = theme.value === 'dark' ? 'light' : 'dark';
    applyTheme(newTheme);
    localStorage.setItem(THEME_STORAGE_KEY, newTheme);
  }

  // The game joined, { id, secret }, or null on the Create/Join screen. A new object per join, so
  // an answer can tell whether the game it was sent for is still the one joined.
  const joinedGame = ref(null);
  const inGame = computed(() => joinedGame.value !== null);
  // Shown on the Create/Join screen after the backend lost the game the player was in.
  const lostGameNotice = ref('');

  /**
   * Makes a game the joined one: every game call carries its credentials from now on.
   *
   * @param {string} id - The game's id.
   * @param {string} secret - The game's password, empty if none.
   */
  function enterGame(id, secret) {
    joinedGame.value = { id, secret };
    lostGameNotice.value = '';
  }

  /** Goes back to the Create/Join screen, without a game. */
  function leaveGame() {
    joinedGame.value = null;
  }

  /**
   * Leaves a game the backend lost, telling the player why, and reloads the game list.
   *
   * @param {string} gameId - The lost game's id.
   */
  async function leaveLostGame(gameId) {
    lostGameNotice.value = `Game ${gameId} expired or the server restarted: create or join a game.`;
    leaveGame();
    await refreshGames();
  }

  /**
   * Calls a game endpoint with the joined game's credentials.
   *
   * A lost game sends the player back to Create/Join, with a notice instead of an error message.
   * Once the game is left, calls still chained from before are skipped instead of reaching the
   * backend without a game, and answers still on their way are dropped: they're about a game the
   * player no longer sees (left, or replaced by another one).
   *
   * @param {string} endpoint - The endpoint's name, e.g. "submit_set".
   * @param {string} title - Title of the message shown on failure.
   * @param {object} params - The call's own fields, sent with the game's credentials.
   * @returns {Promise<ApiResult>} The call's result; NO_GAME_JOINED or GAME_LEFT when skipped or
   *   dropped.
   */
  async function callGameApi(endpoint, title, params = {}) {
    const game = joinedGame.value;
    if (game === null) {
      return { status: false, error: NO_GAME_JOINED, message: '' };
    }

    const resp = await call(endpoint, { gameID: game.id, gameSecret: game.secret, ...params });
    if (joinedGame.value !== game) {
      console.info(`Dropped the answer of ${endpoint} for game ${game.id}, left meanwhile`);
      return { status: false, error: GAME_LEFT, message: '' };
    }
    if (resp.status) {
      return resp;
    }
    if (resp.error === LOST_GAME_ERROR) {
      await leaveLostGame(game.id);
    }
    else {
      showMessage(title, resp.message);
    }
    return resp;
  }

  return {
    version,
    config,
    games,
    maxGames,
    message,
    showMessage,
    request,
    refreshGames,
    loadConfig,
    theme,
    initTheme,
    toggleTheme,
    joinedGame,
    inGame,
    lostGameNotice,
    enterGame,
    leaveGame,
    callGameApi,
  };
});
