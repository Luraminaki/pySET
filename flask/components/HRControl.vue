<template>
  <BNavForm form-class="gap-1">
    <BButton
      :variant="navButtonVariant"
      type="button"
      @click="app.toggleTheme()"
    >
      <MdiIcon :path="app.theme === 'dark' ? mdiWeatherSunny : mdiWeatherNight" />
      {{ app.theme === 'dark' ? 'LIGHT' : 'DARK' }}
    </BButton>
    <BButton
      :variant="navButtonVariant"
      type="button"
      @click="showAbout = true"
    >
      <MdiIcon :path="mdiHelpCircle" />
      HELP
    </BButton>
    <BButton
      :disabled="disableReset"
      :variant="navButtonVariant"
      type="button"
      @click="showReset = true"
    >
      <MdiIcon :path="mdiReload" />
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
        <MdiIcon :path="mdiRestart" />
        SOFT
      </BButton>
      <BButton
        variant="warning"
        @click="reset(true)"
      >
        <MdiIcon :path="mdiRestartAlert" />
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
import { mdiHelpCircle, mdiReload, mdiRestart, mdiRestartAlert, mdiWeatherNight, mdiWeatherSunny } from '@mdi/js';
import { useAppStore } from '~/stores/app.js';
import { useGameStore } from '~/stores/game.js';
import { GameStates, PlayerStates } from '~/assets/states.js';

const app = useAppStore();
const game = useGameStore();

const showReset = ref(false);
const showAbout = ref(false);

// Outlined in the navbar's text color: light on the dark navbar, dark on the light one (each
// theme's navbar uses its own variant, see layouts/default.vue).
const navButtonVariant = computed(() => (app.theme === 'dark' ? 'outline-light' : 'outline-dark'));

const disableReset = computed(() => (!app.inGame ||
                                     game.gameState === GameStates.NEW.name ||
                                     game.playerState === PlayerStates.LOCKED.name));

const reset = async (hard) => {
  showReset.value = false;
  await game.resetGame(hard);
};
</script>
