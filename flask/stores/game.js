import { defineStore } from 'pinia';
import { computed, ref, watch } from 'vue';
import { GameStates, PlayerStates } from '~/assets/states.js';
import { useAppStore } from '~/stores/app.js';

/** Cards in a SET: the most a player may select. */
export const SET_SIZE = 3;
/**
 * submit_set refusals after which the board shown is stale: its cards are gone, or the game no
 * longer runs (e.g. another client paused it).
 */
const SUBMIT_REFUSALS_RELOADING_GAME = ['CARDS_NOT_FOUND', 'NOT_ALLOWED'];
/** How often the submit bar counts down, in milliseconds. */
const SUBMIT_TICK_MS = 500;

/** @typedef {import('~/stores/app.js').ApiResult} ApiResult */

// The joined game as this player sees it: its state, players and board, and the turn being played
// (cards selected, the player submitting, the submit deadline, penalties).
export const useGameStore = defineStore('game', () => {
  const app = useAppStore();

  const gameState = ref(GameStates.NEW.name);
  const playerState = ref(PlayerStates.IDLE.name);
  const playersStats = ref([]);

  const grid = ref([[]]);
  const drawPile = ref(0);
  const hintsRequested = ref(0);
  const hintedCards = ref([]);
  const selectedCards = ref([]);

  const selectedPlayer = ref('');
  // The latest penalty to show (bar and notice), already applied by the backend. A new object per
  // penalty, so the same player penalised twice in a row is still a change.
  const penaltyEvent = ref(null);
  let penaltyCount = 0;

  // Seconds left to the submitting player, counted down from SUBMIT_TIMEOUT_SECONDS; null outside
  // a submit turn.
  const submitSecondsLeft = ref(null);
  let submitDeadline = null;
  let submitTicker = null;

  /**
   * Shows the game in a state; an ended game also says so.
   *
   * @param {string} newGameState - A GameStates name.
   */
  function setGameState(newGameState) {
    if (newGameState === GameStates.ENDED.name) {
      app.showMessage('Game Over', 'No SET left to be found. Press RESET to play again.');
    }
    gameState.value = newGameState;
  }

  /**
   * Shows the players a get_players_infos answer lists, ready to play.
   *
   * @param {{ players_stats: object[] }} content - The answer.
   */
  function applyPlayersStats(content) {
    playerState.value = PlayerStates.IDLE.name;
    playersStats.value = content.players_stats;
  }

  /**
   * Reloads the players; on failure, nobody can act until the next successful reload.
   *
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function refreshPlayersStats() {
    const resp = await app.callGameApi('get_players_infos', 'Fetching players data');
    if (!resp.status) {
      playerState.value = PlayerStates.LOCKED.name;
      playersStats.value = [];
      return resp;
    }
    applyPlayersStats(resp.content);
    return resp;
  }

  /**
   * Creates a game, or joins it if it exists, from the Create/Join form.
   *
   * The game only counts as joined once its state and players are known: until then, calls carry
   * the form's credentials, and a failure leaves the player on the Create/Join screen.
   *
   * @param {string} formGameID - The game id typed (stripped here, as the backend does).
   * @param {string} formGameSecret - The password typed, empty if none (stripped here too).
   * @returns {Promise<ApiResult>} The first failed call's result, else the game list's.
   */
  async function createOrJoinGame(formGameID, formGameSecret) {
    const auth = { gameID: formGameID.trim(), gameSecret: formGameSecret.trim() };

    const respInit = await app.request('init_set_game', 'Init SET!', auth);
    if (!respInit.status) {
      return respInit;
    }
    const respGameState = await app.request('get_game_state', 'Checking game status', auth);
    if (!respGameState.status) {
      return respGameState;
    }
    const respStats = await app.request('get_players_infos', 'Fetching players data', auth);
    if (!respStats.status) {
      return respStats;
    }

    gameState.value = GameStates[respGameState.content.game_state].name;
    applyPlayersStats(respStats.content);
    app.enterGame(auth.gameID, auth.gameSecret);
    return await app.refreshGames();
  }

  /**
   * Adds a human player to the game.
   *
   * @param {string} name - The player's name, already stripped.
   * @param {string} color - The player's color, as "#rrggbb".
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function addPlayer(name, color) {
    const resp = await app.callGameApi('add_player', 'Adding player', { name, color });
    if (resp.status) {
      await refreshPlayersStats();
    }
    return resp;
  }

  /**
   * Removes a player from the game.
   *
   * @param {string} name - The player's name.
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function removePlayer(name) {
    const resp = await app.callGameApi('remove_player', 'Deleting player', { name });
    if (resp.status) {
      await refreshPlayersStats();
    }
    return resp;
  }

  /** Drops the hint and the selection. */
  function clearCards() {
    hintedCards.value = [];
    selectedCards.value = [];
  }

  /**
   * Reloads the board and the game's state.
   *
   * @param {boolean} reload - True for a new deal: the hint count and the board start over.
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function loadGame(reload = false) {
    clearCards();
    if (reload) {
      hintsRequested.value = 0;
      grid.value = [[]];
      drawPile.value = 0;
    }

    const resp = await app.callGameApi('get_game', 'Fetching game data');
    if (!resp.status) {
      setGameState(GameStates.UNDEFINED.name);
      return resp;
    }

    grid.value = resp.content.grid;
    drawPile.value = resp.content.draw_pile;
    setGameState(GameStates[resp.content.game_state].name);
    return resp;
  }

  /**
   * Pauses a running game, else starts or resumes it.
   *
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function startOrPauseGame() {
    const enablePause = gameState.value === GameStates.RUNNING.name;
    const resp = await app.callGameApi('change_game_state', 'Starting / Resuming / Pausing game', { enablePause });
    if (resp.status) {
      setGameState(GameStates[resp.content.game_state].name);
    }
    return resp;
  }

  /**
   * Resets the game, ending any submit turn first so its deadline can't fire on the new deal.
   *
   * @param {boolean} hard - True drops the players too.
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function resetGame(hard) {
    endSubmitTurn();
    clearCards();

    const resp = await app.callGameApi('reset_game', 'Resetting game', { hard });
    if (resp.status) {
      await Promise.all([loadGame(true), refreshPlayersStats()]);
    }
    return resp;
  }

  /**
   * Highlights one of the SETs on the board, replacing the selection and any previous hint.
   *
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function requestHint() {
    const resp = await app.callGameApi('get_hints', 'Fetching hints');
    if (!resp.status) {
      return resp;
    }

    const sets = resp.content.sets;
    selectedCards.value = [];
    hintedCards.value = [...sets[Math.floor(Math.random() * sets.length)]];
    hintsRequested.value = hintsRequested.value + 1;
    return resp;
  }

  const canPickCards = computed(() => (playerState.value === PlayerStates.SUBMITTING.name && selectedPlayer.value !== ''));

  /**
   * Selects a card, or unselects it, while a player picks a set (at most SET_SIZE cards).
   *
   * @param {number} card - The card's id.
   */
  function toggleCard(card) {
    if (!canPickCards.value) {
      return;
    }
    const index = selectedCards.value.indexOf(card);
    if (index > -1) {
      selectedCards.value.splice(index, 1);
    }
    else if (selectedCards.value.length < SET_SIZE) {
      selectedCards.value.push(card);
    }
  }

  /** Stops the submit deadline and its countdown. */
  function stopSubmitClock() {
    clearTimeout(submitDeadline);
    clearInterval(submitTicker);
    submitSecondsLeft.value = null;
  }

  /** Gives the submitting player SUBMIT_TIMEOUT_SECONDS to send a set, else penaliseLateSubmit() runs. */
  function startSubmitClock() {
    stopSubmitClock();
    submitSecondsLeft.value = app.config.SUBMIT_TIMEOUT_SECONDS;
    submitTicker = setInterval(() => {
      submitSecondsLeft.value = Math.max(0, submitSecondsLeft.value - (SUBMIT_TICK_MS / 1000));
    }, SUBMIT_TICK_MS);
    submitDeadline = setTimeout(penaliseLateSubmit, app.config.SUBMIT_TIMEOUT_SECONDS * 1000);
  }

  // The turn also ends without a submit (e.g. a reset refreshes the players) or with the game.
  watch(playerState, (newValue, oldValue) => {
    if (oldValue === PlayerStates.SUBMITTING.name && newValue !== oldValue) {
      stopSubmitClock();
    }
  });
  watch(() => app.inGame, (inGame) => {
    if (!inGame) {
      stopSubmitClock();
    }
  });

  /**
   * Starts the submit turn of the player who called SET (the sole human player, or whoever was
   * picked in the "Select player" dialog), resuming a paused game first.
   *
   * @param {string} playerName - The submitting player.
   * @returns {Promise<ApiResult | { status: true }>} The resume's failed result, else success.
   */
  async function proceedWithSelectedPlayer(playerName) {
    if (gameState.value === GameStates.PAUSED.name) {
      const resp = await startOrPauseGame();
      if (!resp.status) {
        return resp;
      }
    }

    selectedPlayer.value = playerName;
    playerState.value = PlayerStates.SUBMITTING.name;
    startSubmitClock();
    return { status: true };
  }

  /**
   * Signals a penalty the backend applied, for TurnTimers.vue to show.
   *
   * @param {string} playerName - The penalised player.
   */
  function showPenalty(playerName) {
    penaltyCount += 1;
    penaltyEvent.value = { playerName, id: penaltyCount };
  }

  /**
   * Ends the submit turn at once: a slow round trip can't let the deadline penalise a set sent in
   * time, nor the player send it twice.
   */
  function endSubmitTurn() {
    stopSubmitClock();
    selectedPlayer.value = '';
  }

  /**
   * Sends a player's set, then reloads the board and the players.
   *
   * @param {string} playerName - The submitting player.
   * @param {number[]} cards - The selected cards: a copy, not the live selection, which this clears.
   * @returns {Promise<ApiResult>} The call's result.
   */
  async function submitSet(playerName, cards) {
    endSubmitTurn();
    clearCards();

    const resp = await app.callGameApi('submit_set', 'Sending SET', { playerName, set: cards });
    if (!resp.status) {
      await Promise.all([
        SUBMIT_REFUSALS_RELOADING_GAME.includes(resp.error) ? loadGame(false) : null,
        refreshPlayersStats(),
      ]);
      return resp;
    }

    if (!resp.content.is_valid) {
      // A wrong set: submit_set already penalised the player, it's only shown here.
      showPenalty(playerName);
    }
    await Promise.all([loadGame(false), refreshPlayersStats()]);
    return resp;
  }

  /**
   * Penalises the submitting player for letting the deadline pass: no set reached the backend, so
   * the penalty has to be asked for.
   *
   * @returns {Promise<ApiResult>} The penalty call's result.
   */
  async function penaliseLateSubmit() {
    const playerName = selectedPlayer.value;
    endSubmitTurn();
    clearCards();

    const resp = await app.callGameApi('apply_penalty', 'Applying penalty', { playerName });
    if (resp.status) {
      showPenalty(playerName);
    }
    // Ends the submit turn even when the call failed.
    await refreshPlayersStats();
    return resp;
  }

  return {
    gameState,
    playerState,
    playersStats,
    grid,
    drawPile,
    hintsRequested,
    hintedCards,
    selectedCards,
    selectedPlayer,
    penaltyEvent,
    submitSecondsLeft,
    canPickCards,

    createOrJoinGame,
    addPlayer,
    removePlayer,
    loadGame,
    startOrPauseGame,
    resetGame,
    requestHint,
    clearCards,
    toggleCard,
    proceedWithSelectedPlayer,
    submitSet,
  };
});
