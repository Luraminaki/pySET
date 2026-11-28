import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { call, getConfig } from '~/assets/api.js';

/** Error code of every game call once the backend has lost the game (a restart, or its TTL). */
const LOST_GAME_ERROR = 'GAME_ID_DOES_NOT_EXIST';
/** Error code of a game call skipped because no game is joined any more. */
const NO_GAME_JOINED = 'NO_GAME_JOINED';
/** localStorage key of the theme the user picked; absent while the app follows the system. */
const THEME_STORAGE_KEY = 'pyset-theme';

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

  function showMessage(title, text) {
    message.value = { show: true, title, text };
  }

  // Calls an endpoint, telling the player when it fails.
  async function request(endpoint, title, body) {
    const resp = await call(endpoint, body);
    if (!resp.status) {
      showMessage(title, resp.message);
    }
    return resp;
  }

  async function refreshGames() {
    const resp = await request('get_running_games', 'Session count');
    if (resp.status) {
      games.value = resp.content.games;
    }
    return resp;
  }

  // Without the config the app can't work (it holds every limit and timeout the backend applies):
  // say so rather than run on made-up values.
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

  function applyTheme(newTheme) {
    theme.value = newTheme;
    document.documentElement.setAttribute('data-bs-theme', newTheme);
  }

  // Defaults to the OS/browser preference. Until the user explicitly toggles (see toggleTheme),
  // no choice is stored, so the app keeps following the system preference live -- e.g. the OS
  // switching to dark mode at sunset -- rather than freezing on whatever it resolved to at load.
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

  function toggleTheme() {
    const newTheme = theme.value === 'dark' ? 'light' : 'dark';
    applyTheme(newTheme);
    localStorage.setItem(THEME_STORAGE_KEY, newTheme);
  }

  // The game joined, { id, secret }, or null on the Create/Join screen.
  const joinedGame = ref(null);
  const inGame = computed(() => joinedGame.value !== null);
  // Shown on the Create/Join screen after the backend lost the game the player was in.
  const lostGameNotice = ref('');

  function enterGame(id, secret) {
    joinedGame.value = { id, secret };
    lostGameNotice.value = '';
  }

  function leaveGame() {
    joinedGame.value = null;
  }

  async function leaveLostGame() {
    lostGameNotice.value = `Game ${joinedGame.value.id} expired or the server restarted: create or join a game.`;
    leaveGame();
    await refreshGames();
  }

  // Calls a game endpoint with the joined game's credentials. A lost game sends the player back to
  // Create/Join, with a notice instead of an error message. Once the game is left, calls still
  // chained from before are skipped instead of reaching the backend without a game.
  async function callGameApi(endpoint, title, params = {}) {
    if (!inGame.value) {
      return { status: false, error: NO_GAME_JOINED, message: '' };
    }

    const resp = await call(endpoint, { gameID: joinedGame.value.id, gameSecret: joinedGame.value.secret, ...params });
    if (resp.status) {
      return resp;
    }
    if (resp.error === LOST_GAME_ERROR) {
      await leaveLostGame();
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
