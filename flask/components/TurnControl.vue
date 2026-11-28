<template>
  <div class="mt-4 d-flex justify-content-between">
    <BButton
      :variant="buttonGameStateFlavor.variant"
      :disabled="!canToggleGameState"
      @click="game.startOrPauseGame()"
    >
      {{ buttonGameStateFlavor.text }}
    </BButton>
    <BButton
      v-if="game.canPickCards"
      :variant="canSendSet ? 'success' : 'outline-success'"
      :disabled="!canSendSet"
      @click="game.submitSet(game.selectedPlayer, [...game.selectedCards])"
    >
      Submit SET
    </BButton>
    <BButton
      v-else
      variant="info"
      :disabled="!canCallSet"
      @click="callSet()"
    >
      SET!
    </BButton>
    <BButton
      variant="outline-primary"
      :disabled="disableHint"
      @click="game.requestHint()"
    >
      HINT
    </BButton>
  </div>

  <p
    v-if="game.playersStats.length === 0"
    class="add-player-hint"
  >
    Add at least one player to start
  </p>

  <BModal
    v-model="showSelectPlayer"
    title="Select player"
    no-close-on-backdrop
    no-close-on-esc
    no-footer
  >
    <div class="d-flex justify-content-between">
      <BButton
        v-for="player in humanPlayers"
        :key="player.name"
        pill
        @click="onPlayerPicked(player.name)"
      >
        {{ player.name }}
      </BButton>
    </div>
  </BModal>
</template>

<script setup>
import { computed, ref } from 'vue';
import { SET_SIZE, useGameStore } from '~/stores/game.js';
import { GameStates, PlayerStates } from '~/assets/states.js';

const game = useGameStore();

const showSelectPlayer = ref(false);

const hasPlayers = computed(() => game.playersStats.length !== 0);
const isRunning = computed(() => game.gameState === GameStates.RUNNING.name);
const isIdle = computed(() => game.playerState === PlayerStates.IDLE.name);

const canToggleGameState = computed(() => (isIdle.value &&
                                           [GameStates.NEW.name, GameStates.RUNNING.name, GameStates.PAUSED.name].includes(game.gameState) &&
                                           hasPlayers.value));
const disableHint = computed(() => (!isRunning.value ||
                                    game.playerState === PlayerStates.SUBMITTING.name ||
                                    game.playerState === PlayerStates.LOCKED.name));
const canCallSet = computed(() => (isIdle.value && isRunning.value && hasPlayers.value));
const canSendSet = computed(() => (game.canPickCards && isRunning.value && hasPlayers.value &&
                                   game.selectedCards.length === SET_SIZE));

// Start - Pause button cosmetic changes
const buttonGameStateFlavor = computed(() => {
  switch (game.gameState) {
    case GameStates.RUNNING.name:
      return { variant: 'warning', text: 'PAUSE' };
    case GameStates.PAUSED.name:
      return { variant: 'success', text: 'RESUME' };
    case GameStates.NEW.name:
      return { variant: 'success', text: 'START' };
    default:
      return { variant: 'secondary', text: 'LOCKED' };
  }
});

const humanPlayers = computed(() => game.playersStats.filter((player) => !player.is_ai));

const onPlayerPicked = async (playerName) => {
  showSelectPlayer.value = false;
  await game.proceedWithSelectedPlayer(playerName);
};

// A single human player calls SET on their own; with several, the game pauses while they say who
// called it.
const callSet = async () => {
  game.clearCards();

  if (humanPlayers.value.length === 1) {
    await onPlayerPicked(humanPlayers.value[0].name);
    return;
  }

  if (isRunning.value) {
    const resp = await game.startOrPauseGame();
    if (!resp.status) {
      return;
    }
  }

  showSelectPlayer.value = true;
};
</script>

<style scoped>
.btn {
  width: 30% !important;
}

.add-player-hint {
  color: red;
  font-size: 0.63rem;
  margin-bottom: 0;
  margin-top: 0;
}
</style>
