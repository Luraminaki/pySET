<template>
  <BButton
    variant="primary"
    @click="showDetails = !showDetails"
  >
    SHOW HISTORY
  </BButton>

  <BOffcanvas
    v-model="showDetails"
    placement="end"
  >
    <BRow
      v-for="(row, index) in props.playersStat.valid_sets"
      :key="index"
    >
      <p>SET n° {{ index + 1 }} (Found in {{ props.playersStat.answers_time[index] }} seconds):</p>
      <BCol
        v-for="card in row"
        :key="card"
      >
        <BCard
          :id="`history-card-${card}`"
          border-variant="secondary"
          no-body
        >
          <CardFace
            :card="card"
            :label="cardName(card)"
          />
        </BCard>
      </BCol>
    </BRow>
  </BOffcanvas>
</template>

<script setup>
import { ref } from 'vue';
import { cardName } from '~/assets/cards.js';

const props = defineProps({
  playersStat: { type: Object, required: false, default() { return {}; } },
});

const showDetails = ref(false);
</script>
