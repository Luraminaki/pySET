import { defineStore } from 'pinia';
import { computed, ref, watch } from 'vue';
import {
  initSetGame,
  getRunningGames,
  changeGameState as changeGameStateApi,
  getGameState,
  getGame,
  resetGame as resetGameApi,
  submitSet as submitSetApi,
  sendPenalty,
  getHints,
  getPlayersInfos,
  removePlayer as removePlayerApi,
  addPlayer as addPlayerApi,
} from '~/assets/webAppAPI.js';
import { initConfig } from '~/assets/helpers.js';
import { GameStates, PlayerStates } from '~/assets/states.js';

/**
 * Shortest game id the Create/Join form accepts. A client-side rule only: the backend takes any
 * non-empty id (after stripping it).
 */
export const GAME_ID_MIN_CHARS = 3;
/** Error code of every game call once the backend has lost the game (a restart, or its TTL). */
const LOST_GAME_ERROR = 'GAME_ID_DOES_NOT_EXIST';
/** Frontend-only error code of a game call skipped because no game is joined any more. */
const NO_GAME_JOINED = 'NO_GAME_JOINED';
/**
 * submit_set refusals after which the board shown is stale: its cards are gone, or the game no
 * longer runs (e.g. another client paused it).
 */
const SUBMIT_REFUSALS_RELOADING_GAME = ['CARDS_NOT_FOUND', 'NOT_ALLOWED'];

export const useGameStore = defineStore('game', () => {
  // ##################
  // #####  APP   #####
  // ##################

  // Empty until get_config answers (seconds on a cold start): the layout hides it meanwhile.
  const version = ref('');
  const config = ref({});

  const modalGenericMessage = ref({ triggerModal: false, modalTitle: '', modalMessage: '' });

  function showMessage(title, message) {
    modalGenericMessage.value = { triggerModal: true, modalTitle: title, modalMessage: message };
  }

  function clearMessage() {
    modalGenericMessage.value = { triggerModal: false, modalTitle: '', modalMessage: '' };
  }

  const THEME_STORAGE_KEY = 'pyset-theme';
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
    const newTheme = theme.value == 'dark' ? 'light' : 'dark';
    applyTheme(newTheme);
    localStorage.setItem(THEME_STORAGE_KEY, newTheme);
  }

  const games = ref([]);
  // Null until the game list is loaded, so the game count never shows a made-up limit.
  const maxGames = ref(null);
  // Shown in the Create/Join dialog after the backend lost the game the player was in.
  const lostGameNotice = ref('');

  async function loadConfig() {
    config.value = await initConfig();
  }

  async function refreshGames() {
    const resp = await getRunningGames(modalGenericMessage);
    if (!resp.status) {
      return { status: false };
    }

    games.value = resp.content.games;
    return { status: true };
  }

  async function checkBackend() {
    // initConfig falls back to defaults without a version when get_config fails.
    if (!config.value.version) {
      console.error('get_config failed: no config from the backend');
      return { status: false };
    }

    version.value = config.value.version;

    const resp = await refreshGames();
    if (resp.status) {
      maxGames.value = config.value.MAX_SESSIONS;
    }
    return resp;
  }

  // ##################
  // #####  GAME  #####
  // ##################

  const gameID = ref('');
  const gameSecret = ref('');
  const gameAuth = computed(() => ({ gameID: gameID.value, gameSecret: gameSecret.value }));
  // The backend strips the id and the secret, then rejects (never truncates) an over-long one.
  const validGameID = computed(() => {
    const length = gameID.value.trim().length;
    return length >= GAME_ID_MIN_CHARS && length <= config.value.SESSION_NAME_MAX_CHARS;
  });
  const validGameSecret = computed(() => (gameSecret.value.trim().length <= config.value.SESSION_NAME_MAX_CHARS));

  const firstLaunch = ref(true);

  const gameState = ref(GameStates.NEW.name);
  const playerState = ref(PlayerStates.UPDATE.name);
  const playersStats = ref([]);

  const grid = ref([[]]);
  const drawPile = ref(0);
  const hintsRequested = ref(0);
  const validAmountSelectedCards = computed(() => (grid.value[0].length));

  // `cards` holds the latest hint's cards, shown by every SetCard when hintsRequested changes;
  // `event` signals "untoggle-request" (deselect everything) -- consumed the same way the old
  // cardsEvent prop was.
  const cardsEvent = ref({ cards: [], event: '' });
  const resetToggleCounter = ref(0);
  const selectedCards = ref([]);

  const selectedPlayer = ref('');
  // One-shot signal to Timers.vue: show this player's penalty (bar and notice), already applied.
  const penalisedPlayer = ref('');

  // Back to the Create/Join screen, without a game.
  function leaveGame() {
    firstLaunch.value = true;
    gameID.value = '';
    gameSecret.value = '';
  }

  async function leaveLostGame() {
    const lostGameID = gameID.value;
    // Replaces the "Request failed" message the API layer just raised for the call.
    clearMessage();
    leaveGame();
    lostGameNotice.value = `Game ${lostGameID} expired or the server restarted: create or join a game.`;
    await refreshGames();
  }

  // Calls a game API with the game's credentials, and leaves the game if the backend lost it.
  // Once it is left, calls still chained from before are skipped instead of hitting the backend
  // with an empty game id.
  async function callGameApi(apiCall, params = {}) {
    if (gameID.value == '') {
      return { status: false, content: { error: NO_GAME_JOINED } };
    }

    const resp = await apiCall(modalGenericMessage, { ...gameAuth.value, ...params });
    if (!resp.status && resp.content.error == LOST_GAME_ERROR) {
      await leaveLostGame();
    }
    return resp;
  }

  async function getCurrentGameState() {
    const resp = await callGameApi(getGameState);
    if (!resp.status) {
      return { status: resp.status, gameState: GameStates.UNDEFINED.name };
    }
    return { status: true, gameState: GameStates[resp.content.game_state].name };
  }

  async function refreshPlayersStats() {
    const resp = await callGameApi(getPlayersInfos);
    if (!resp.status) {
      playerState.value = PlayerStates.LOCKED.name;
      playersStats.value = [];
      return { status: false };
    }
    playerState.value = PlayerStates.IDLE.name;
    playersStats.value = resp.content.players_stats;
    return { status: true };
  }

  // Mirrors the previous "bubble an update-player-state/update-game-state event up to whoever
  // owns the state" handlers: UPDATE means "go refresh from the backend", anything else is a
  // direct assignment. The old handlers each did `await sleep(300)` here ("Mandatory to avoid
  // VUE crashes") -- that guarded against races in the old 3-4-level prop-drilling + bubbled-
  // watcher architecture, which no longer exists now that everything reads/writes the store
  // directly. Manually exercised the "quick double penalty" / "fast submit" sequences the delay
  // used to paper over (dev server and a production build) with no console/Vue errors, but this
  // isn't backed by a committed regression test -- worth adding one if this ever regresses.
  async function setPlayerState(newPlayerState) {
    if (newPlayerState == PlayerStates.UPDATE.name) {
      await refreshPlayersStats();
      return;
    }
    playerState.value = newPlayerState;
  }

  async function setGameState(newGameState) {
    if (newGameState == GameStates.ENDED.name) {
      showMessage('Game Over', 'No SET left to be found. Press RESET to play again.');
    }
    gameState.value = newGameState;
  }

  // Previously a watch on the gameState *prop* inside SetGrid.vue -- RESET/UPDATE are signal
  // values (not just display state), meaning "go reload the grid from the backend". Centralized
  // here since grid/drawPile are now store state rather than something only SetGrid owned.
  watch(gameState, async (newValue) => {
    if (newValue == GameStates.RESET.name) {
      await loadGame(true);
    }
    else if (newValue == GameStates.UPDATE.name) {
      await loadGame(false);
    }
  });

  async function createOrJoinGame(formGameID, formGameSecret) {
    gameID.value = formGameID.trim();
    gameSecret.value = formGameSecret.trim();

    const respInit = await initSetGame(modalGenericMessage, { ...gameAuth.value });
    if (!respInit.status) {
      leaveGame();
      return { status: false };
    }

    const respGameState = await getCurrentGameState();
    gameState.value = respGameState.gameState;
    const respStats = await refreshPlayersStats();

    if (!respGameState.status || !respStats.status) {
      leaveGame();
      return { status: false };
    }

    firstLaunch.value = false;
    lostGameNotice.value = '';

    return await refreshGames();
  }

  async function addPlayer(name, color) {
    const resp = await callGameApi(addPlayerApi, { name, color });
    if (!resp.status) {
      return { status: false };
    }
    await setPlayerState(PlayerStates.UPDATE.name);
    return { status: true };
  }

  async function removePlayer(name) {
    const resp = await callGameApi(removePlayerApi, { name });
    if (!resp.status) {
      return { status: false };
    }
    await setPlayerState(PlayerStates.UPDATE.name);
    return { status: true };
  }

  async function loadGame(reload = false) {
    cardsEvent.value.cards = [];
    selectedCards.value = [];

    if (reload) {
      hintsRequested.value = 0;
      grid.value = [[]];
      drawPile.value = 0;
    }

    const resp = await callGameApi(getGame);
    if (!resp.status) {
      await setGameState(GameStates.UNDEFINED.name);
      return { status: false };
    }

    grid.value = resp.content.grid;
    drawPile.value = resp.content.draw_pile;
    await setGameState(GameStates[resp.content.game_state].name);

    return { status: true };
  }

  async function startOrPauseGame() {
    const enablePause = gameState.value == GameStates.RUNNING.name;
    const resp = await callGameApi(changeGameStateApi, { enablePause });
    if (!resp.status) {
      return { status: false };
    }
    await setGameState(GameStates[resp.content.game_state].name);
    return { status: true };
  }

  async function resetGame(hard) {
    const resp = await callGameApi(resetGameApi, { hard });
    if (!resp.status) {
      return { status: false };
    }
    await setGameState(GameStates.RESET.name);
    await setPlayerState(PlayerStates.UPDATE.name);
    return { status: true };
  }

  async function requestHint() {
    const resp = await callGameApi(getHints);
    if (!resp.status) {
      return { status: false };
    }

    const random = Math.floor(Math.random() * resp.content.sets.length);
    const newHintedCards = resp.content.sets[random];

    // A hint replaces the selection, the previous hint's included. Each SetCard shows the new
    // one when hintsRequested changes: a counter, so a second hint in a row is still a change.
    selectedCards.value = [];
    cardsEvent.value.cards = [...newHintedCards];
    hintsRequested.value = hintsRequested.value + 1;

    return { status: true };
  }

  // Deselects every card (fires before showing the "pick a player"/submitting flow), mirroring
  // the previous 'untoggle-request' signal. Each SetCard reports back via toggleCard() below,
  // which is what actually clears cardsEvent once every card has responded.
  function untoggleAllCards() {
    cardsEvent.value.event = 'untoggle-request';
  }

  function checkResetCount() {
    const cards = grid.value.flat();
    if (cards.length != 0 && cards.length == resetToggleCounter.value) {
      cardsEvent.value.event = '';
      cardsEvent.value.cards = [];
      resetToggleCounter.value = 0;
    }
  }

  function toggleCard(card, action) {
    if (action == 'remove') {
      const index = selectedCards.value.indexOf(card);
      if (index > -1) {
        selectedCards.value.splice(index, 1);
      }
    }
    else if (action == 'add') {
      if (selectedCards.value.length < 3) {
        selectedCards.value.push(card);
      }
    }

    if (cardsEvent.value.event == 'untoggle-request') {
      resetToggleCounter.value = resetToggleCounter.value + 1;
      checkResetCount();
    }
  }

  // Called for the player picked to submit (either the sole human player, auto-selected, or
  // whoever was clicked in the "select player" modal) -- resumes a paused game first if needed.
  async function proceedWithSelectedPlayer(playerName) {
    if (gameState.value == GameStates.PAUSED.name) {
      const resp = await startOrPauseGame();
      if (!resp.status) {
        selectedPlayer.value = '';
        return { status: false };
      }
    }

    selectedPlayer.value = playerName;
    await setPlayerState(PlayerStates.SUBMITTING.name);

    return { status: true };
  }

  async function submitSet(playerName, cards) {
    // Clearing the submitting player ends the submit turn: Timers.vue cancels the deadline at
    // once, so a slow round trip can't let it penalise a set sent in time.
    selectedPlayer.value = '';
    untoggleAllCards();

    const resp = await callGameApi(submitSetApi, { playerName, set: cards });

    if (!resp.status) {
      if (SUBMIT_REFUSALS_RELOADING_GAME.includes(resp.content.error)) {
        await setGameState(GameStates.UPDATE.name);
      }
      await setPlayerState(PlayerStates.UPDATE.name);
      return { status: false };
    }

    await setGameState(GameStates.UPDATE.name);
    if (!resp.content.is_valid) {
      // A wrong set: submit_set already penalised the player, it's only shown here.
      penalisedPlayer.value = playerName;
    }
    await setPlayerState(PlayerStates.UPDATE.name);

    return { status: true };
  }

  // Called by Timers.vue when the submitting player lets the deadline pass: no set reached the
  // backend, so the penalty has to be asked for.
  async function penaliseLateSubmit() {
    const playerName = selectedPlayer.value;
    selectedPlayer.value = '';
    untoggleAllCards();

    const resp = await callGameApi(sendPenalty, { playerName });
    if (resp.status) {
      penalisedPlayer.value = playerName;
    }
    // Ends the submit turn even when the call failed.
    await setPlayerState(PlayerStates.UPDATE.name);

    return { status: resp.status };
  }

  return {
    version,
    config,
    modalGenericMessage,
    showMessage,
    clearMessage,
    theme,
    initTheme,
    toggleTheme,
    games,
    maxGames,
    lostGameNotice,
    loadConfig,
    checkBackend,

    gameID,
    gameSecret,
    gameAuth,
    validGameID,
    validGameSecret,
    firstLaunch,
    gameState,
    playerState,
    playersStats,
    grid,
    drawPile,
    hintsRequested,
    validAmountSelectedCards,
    cardsEvent,
    selectedCards,
    selectedPlayer,
    penalisedPlayer,

    createOrJoinGame,
    addPlayer,
    removePlayer,
    loadGame,
    startOrPauseGame,
    resetGame,
    requestHint,
    untoggleAllCards,
    toggleCard,
    proceedWithSelectedPlayer,
    submitSet,
    penaliseLateSubmit,
  };
});
