<template>
  <BNavForm class="d-flex">
    <BButton
      variant="outline-light"
      type="button"
      @click="app.toggleTheme()"
    >
      <i
        :class="app.theme === 'dark' ? 'mdi mdi-weather-sunny' : 'mdi mdi-weather-night'"
        aria-hidden="true"
      />
      {{ app.theme === 'dark' ? 'LIGHT' : 'DARK' }}
    </BButton>
    <BButton
      variant="outline-light"
      type="button"
      @click="showAbout = true"
    >
      <i
        class="mdi mdi-help-circle"
        aria-hidden="true"
      />
      HELP
    </BButton>
    <BButton
      :disabled="disableReset"
      variant="outline-light"
      type="button"
      @click="showReset = true"
    >
      <i
        class="mdi mdi-reload"
        aria-hidden="true"
      />
      RESET
    </BButton>
  </BNavForm>

  <BModal
    v-model="showReset"
    title="Reset game?"
    ok-only
    ok-title="Cancel"
  >
    <div class="d-flex justify-content-around">
      <BButton @click="reset(false)">
        <i
          class="mdi mdi-restart"
          aria-hidden="true"
        />
        SOFT
      </BButton>
      <BButton
        variant="warning"
        @click="reset(true)"
      >
        <i
          class="mdi mdi-restart-alert"
          aria-hidden="true"
        />
        HARD
      </BButton>
    </div>
  </BModal>

  <BModal
    v-model="showAbout"
    title="About SET!"
    ok-only
    scrollable
  >
    <AboutGame />
  </BModal>
</template>

<script setup>
import { computed, ref } from 'vue';
import { useAppStore } from '~/stores/app.js';
import { useGameStore } from '~/stores/game.js';
import { GameStates, PlayerStates } from '~/assets/states.js';

const app = useAppStore();
const game = useGameStore();

const showReset = ref(false);
const showAbout = ref(false);

const disableReset = computed(() => (!app.inGame ||
                                     game.gameState === GameStates.NEW.name ||
                                     game.playerState === PlayerStates.LOCKED.name));

const reset = async (hard) => {
  showReset.value = false;
  await game.resetGame(hard);
};
</script>
