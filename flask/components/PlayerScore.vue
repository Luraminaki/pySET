<template>
  <BAccordion>
    <BAccordionItem
      v-for="player in game.playersStats"
      :key="player.name"
      :title="player.name"
    >
      <ul>
        <li>
          Player color:
          <span
            class="swatch"
            role="img"
            :aria-label="`Color ${player.color}`"
            :style="`background-color: ${player.color}`"
          />
        </li>
        <li>Type: {{ player.is_ai ? "AI" : "Human" }}</li>
        <!-- TODO(dead?): AI players can't be added through the API yet; `difficulty` is a string, null for a human. -->
        <li v-if="player.is_ai">
          Difficulty: {{ player.difficulty?.toUpperCase() }}
        </li>
        <li>Valid {{ player.number_valid_sets > 1 ? 'submits' : 'submit' }}: {{ player.number_valid_sets }}</li>
        <li>Failed {{ player.number_invalid_sets > 1 ? 'submits' : 'submit' }}: {{ player.number_invalid_sets }}</li>
        <li>Average submit time: {{ player.average_answers_time }} seconds</li>
        <li v-if="player.number_valid_sets > 0">
          <ScoreDetails :players-stat="player" />
        </li>
        <li v-if="showRemove">
          <BButton
            :disabled="disableRemove"
            size="sm"
            variant="warning"
            :aria-label="`Delete player ${player.name}`"
            @click="askRemove(player.name)"
          >
            <i
              class="mdi mdi-trash-can"
              aria-hidden="true"
            />
            DELETE PLAYER
          </BButton>
        </li>
      </ul>
    </BAccordionItem>
  </BAccordion>

  <BModal
    v-model="showRemovePlayer"
    title="REMOVE"
    @ok="game.removePlayer(playerToRemove)"
  >
    Remove player {{ playerToRemove }}?
  </BModal>
</template>

<script setup>
import { computed, ref } from 'vue';
import { useGameStore } from '~/stores/game.js';
import { GameStates, PlayerStates } from '~/assets/states.js';

const game = useGameStore();

const showRemovePlayer = ref(false);
const playerToRemove = ref('');

const showRemove = computed(() => (game.gameState === GameStates.NEW.name));
const disableRemove = computed(() => (game.playersStats.length === 0 ||
                                      game.gameState !== GameStates.NEW.name ||
                                      game.playerState === PlayerStates.LOCKED.name));

const askRemove = (playerName) => {
  playerToRemove.value = playerName;
  showRemovePlayer.value = true;
};
</script>

<style scoped>
.swatch {
  display: inline-block;
  width: 2rem;
  height: 1rem;
  vertical-align: middle;
  border: 1px solid var(--bs-border-color);
}
</style>
