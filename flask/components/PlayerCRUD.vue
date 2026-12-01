<template>
  <div class="d-flex justify-content-around">
    <BButton
      variant="success"
      :disabled="disableAdd"
      @click="showAddPlayer = true"
    >
      <MdiIcon :path="mdiPlusCircleOutline" />
      Add player
    </BButton>
  </div>

  <BModal
    v-model="showAddPlayer"
    title="ADD"
    :ok-disabled="!validPlayer"
    @shown="nameInput?.focus()"
    @ok="addPlayer()"
    @cancel="resetForm()"
  >
    <div class="d-flex justify-content-around">
      <label
        for="inputPlayerName"
        class="visually-hidden"
      >Player name</label>
      <BFormInput
        id="inputPlayerName"
        ref="nameInput"
        v-model="playerName"
        :state="validPlayerName && uniquePlayerName"
        type="text"
        :maxlength="app.config.PLAYER_NAME_MAX_CHARS"
        :placeholder="`Player name (${PLAYER_NAME_MIN_CHARS} characters minimum)`"
      />
      <label
        for="inputPlayerColor"
        class="visually-hidden"
      >Player color</label>
      <BFormInput
        id="inputPlayerColor"
        v-model="playerColor"
        :state="uniquePlayerColor"
        type="color"
      />
    </div>
  </BModal>
</template>

<script setup>
import { computed, ref, useTemplateRef } from 'vue';
import { mdiPlusCircleOutline } from '@mdi/js';
import { useAppStore } from '~/stores/app.js';
import { useGameStore } from '~/stores/game.js';
import { GameStates, PlayerStates } from '~/assets/states.js';

/** Shortest player name, once stripped: the backend's PLAYER_NAME_MIN_CHARS. */
const PLAYER_NAME_MIN_CHARS = 3;
/** Color the form starts with. */
const DEFAULT_COLOR = '#000000';

const app = useAppStore();
const game = useGameStore();

const showAddPlayer = ref(false);
const nameInput = useTemplateRef('nameInput');

const disableAdd = computed(() => (game.playersStats.length === app.config.MAX_PLAYERS ||
                                   game.gameState !== GameStates.NEW.name ||
                                   game.playerState === PlayerStates.LOCKED.name));

const playerColor = ref(DEFAULT_COLOR);
const uniquePlayerColor = computed(() => !game.playersStats.some((player) => player.color === playerColor.value));

const playerName = ref('');
// The name the backend keeps: it strips it, then checks it (rejecting, never truncating).
const trimmedPlayerName = computed(() => playerName.value.trim());
const uniquePlayerName = computed(() => !game.playersStats.some((player) => player.name === trimmedPlayerName.value));
const validPlayerName = computed(() => (trimmedPlayerName.value.length >= PLAYER_NAME_MIN_CHARS &&
                                        trimmedPlayerName.value.length <= app.config.PLAYER_NAME_MAX_CHARS));

const validPlayer = computed(() => (validPlayerName.value && uniquePlayerName.value && uniquePlayerColor.value));

const resetForm = () => {
  playerName.value = '';
  playerColor.value = DEFAULT_COLOR;
};

const addPlayer = async () => {
  const name = trimmedPlayerName.value;
  const color = playerColor.value;
  resetForm();
  await game.addPlayer(name, color);
};
</script>
