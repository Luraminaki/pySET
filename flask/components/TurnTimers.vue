<template>
  <div class="d-flex justify-content-around">
    <div>
      <div :title="`A player penalty lasts for ${app.config.PENALTY_TIMEOUT_SECONDS} seconds`">
        Penalty time
      </div>
      <!-- One progressbar for everyone (its role is on BProgress): each player's share in their color. -->
      <BProgress
        :value="penaltyTotalValue"
        aria-label="Penalty time"
        :aria-valuetext="penaltyText"
      >
        <BProgressBar
          v-for="player in game.playersStats"
          :key="player.name"
          :value="penaltyBarValue(player.name)"
          :style="`background-color:${player.color}`"
        />
      </BProgress>
    </div>

    <div>
      <div :title="`Submitting duration is ${app.config.SUBMIT_TIMEOUT_SECONDS} seconds`">
        Submit time
      </div>
      <BProgress
        :value="submitRatio"
        :variant="submitVariant"
        aria-label="Submit time"
        :aria-valuetext="submitText"
        animated
        striped
      />
    </div>
  </div>
</template>

<script setup>
import { computed, onUnmounted, ref, watch } from 'vue';
import { useAppStore } from '~/stores/app.js';
import { useGameStore } from '~/stores/game.js';
import { GameStates } from '~/assets/states.js';

/** How long a penalty notice stays before fading, in milliseconds. */
const PENALTY_NOTICE_MS = 5000;
/** How often the penalty bars count down, in milliseconds. */
const PENALTY_TICK_MS = 500;
/** Below this share of the submit time left (percent), the submit bar turns red. */
const SUBMIT_DANGER_PERCENT = 33;
/** Below this share of the submit time left (percent), the submit bar turns yellow. */
const SUBMIT_WARNING_PERCENT = 66;

const app = useAppStore();
const game = useGameStore();
// Auto-imported by @bootstrap-vue-next/nuxt; its toasts render in the layout's BOrchestrator.
const toast = useToast();

// A full bar outside a submit turn.
const submitRatio = computed(() => {
  const secondsLeft = game.submitSecondsLeft ?? app.config.SUBMIT_TIMEOUT_SECONDS;
  return (secondsLeft * 100) / app.config.SUBMIT_TIMEOUT_SECONDS;
});
// What the bar shows, in words.
const submitText = computed(() => (game.submitSecondsLeft === null ? 'No submit turn' : `${Math.ceil(game.submitSecondsLeft)} seconds left`));
const submitVariant = computed(() => {
  if (submitRatio.value < SUBMIT_DANGER_PERCENT) {
    return 'danger';
  }
  return submitRatio.value < SUBMIT_WARNING_PERCENT ? 'warning' : 'success';
});

// Seconds of penalty left, by player name; a player without a penalty has no entry.
const penaltySecondsLeft = ref(new Map());
let penaltyTicker = null;

// Each player's bar takes an equal share of the whole, filled by the part of the penalty left.
const penaltyBarValue = (playerName) => {
  const secondsLeft = penaltySecondsLeft.value.get(playerName) ?? 0;
  return (100 / game.playersStats.length) * (secondsLeft / app.config.PENALTY_TIMEOUT_SECONDS);
};
const penaltyTotalValue = computed(() => game.playersStats.reduce((total, player) => total + penaltyBarValue(player.name), 0));
// What the bar shows, in words: who is penalised, and for how long.
const penaltyText = computed(() => {
  const penalties = [...penaltySecondsLeft.value].map(([playerName, secondsLeft]) => `${playerName}: ${Math.ceil(secondsLeft)} seconds left`);
  return penalties.length === 0 ? 'No penalty' : penalties.join(', ');
});

// Penalties only run while the game does (pauses don't count); a game back to NEW clears them.
const tickPenalties = () => {
  if (game.gameState === GameStates.NEW.name) {
    penaltySecondsLeft.value.clear();
  }
  else if (game.gameState === GameStates.RUNNING.name) {
    for (const [playerName, secondsLeft] of penaltySecondsLeft.value) {
      const left = secondsLeft - (PENALTY_TICK_MS / 1000);
      if (left <= 0) {
        penaltySecondsLeft.value.delete(playerName);
      }
      else {
        penaltySecondsLeft.value.set(playerName, left);
      }
    }
  }

  if (penaltySecondsLeft.value.size === 0) {
    clearInterval(penaltyTicker);
    penaltyTicker = null;
  }
};

const showPenaltyNotice = (playerName) => {
  const notice = toast.create({
    title: 'Penalty',
    body: `${app.config.PENALTY_TIMEOUT_SECONDS}s penalty applied to ${playerName}`,
    variant: 'warning',
    modelValue: PENALTY_NOTICE_MS,
    // bvn's countdown bar of the notice's own display time is an unlabelled progressbar, and its
    // progressProps can't label it: the penalty bar above already shows the time that matters.
    noProgress: true,
  });
  // The orchestrator keeps every toast it was given: drop this one once it has faded.
  notice.show().then(() => notice.destroy());
};

// Display only: the backend has already applied the penalty.
watch(() => game.penaltyEvent, (event) => {
  penaltySecondsLeft.value.set(event.playerName, app.config.PENALTY_TIMEOUT_SECONDS);
  penaltyTicker ??= setInterval(tickPenalties, PENALTY_TICK_MS);
  showPenaltyNotice(event.playerName);
});

onUnmounted(() => {
  clearInterval(penaltyTicker);
});
</script>
