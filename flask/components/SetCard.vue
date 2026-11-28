<template>
  <button
    :id="`card-${card}`"
    type="button"
    :class="['card', 'p-0', borderClass]"
    :aria-pressed="selected"
    :disabled="!game.canPickCards"
    @click="game.toggleCard(card)"
  >
    <img
      class="card-img"
      :src="`/cards/${card}.png`"
      :alt="hinted ? `${cardName(card)}, hinted` : cardName(card)"
    >
  </button>
</template>

<script setup>
import { computed } from 'vue';
import { cardName } from '~/assets/cards.js';
import { useGameStore } from '~/stores/game.js';

const props = defineProps({
  card: { type: Number, required: true },
});

const game = useGameStore();

const selected = computed(() => game.selectedCards.includes(props.card));
const hinted = computed(() => game.hintedCards.includes(props.card));
const borderClass = computed(() => {
  if (selected.value) {
    return 'border-info';
  }
  return hinted.value ? 'border-warning' : 'border-secondary';
});
</script>

<style scoped>
.card {
  width: 100%;
  border-width: 3px !important;
  margin-block: 2px !important;
}

.card:hover {
  border-color: cyan !important;
}
</style>
