<template>
  <div class="d-flex justify-content-around">
    <p>Drawing pile: {{ game.drawPile }} {{ game.drawPile > 1 ? "cards" : "card" }}</p>
    <p>{{ game.hintsRequested > 1 ? "Hints" : "Hint" }} requested: {{ game.hintsRequested }}</p>
  </div>

  <TurnTimers />

  <!-- GRID -->
  <BOverlay
    class="mt-3"
    :show="hideGrid"
    no-spinner
    variant="secondary"
    opacity="1"
    blur="5px"
  >
    <BOverlay
      :show="!game.canPickCards"
      no-spinner
      variant="transparent"
      opacity="0"
    >
      <!-- Narrow column gutters: on a phone, the room goes to the cards. -->
      <BRow
        v-for="(row, index) in game.grid"
        :key="index"
        class="gx-2"
      >
        <BCol
          v-for="card in row"
          :key="card"
        >
          <SetCard :card="card" />
        </BCol>
      </BRow>
    </BOverlay>
  </BOverlay>
  <!-- /GRID -->

  <TurnControl />
</template>

<script setup>
import { computed, onMounted } from 'vue';
import { useGameStore } from '~/stores/game.js';
import { GameStates } from '~/assets/states.js';

const game = useGameStore();

const hideGrid = computed(() => (game.gameState === GameStates.PAUSED.name ||
                                 game.gameState === GameStates.NEW.name));

onMounted(async () => {
  await game.loadGame(true);
});
</script>
