<template>
  <!-- Side by side from the lg breakpoint; below it (phones, portrait tablets) the players panel
       goes under the board, which keeps the width its 3 cards per row need. From md, both stop
       at 9 of 12 columns, so the board's cards stay short enough to fit a tablet's screen. -->
  <div class="row g-3 pt-2 justify-content-center">
    <div class="col-12 col-md-9 col-lg-5">
      <BCard
        title="SET"
        class="h-100"
        body-class="p-2 p-sm-3"
      >
        <SetGrid />
      </BCard>
    </div>

    <div class="col-12 col-md-9 col-lg-4">
      <BCard
        :title="game.playersStats.length <= 1 ? 'PLAYER' : 'PLAYERS'"
        class="h-100"
      >
        <PlayerCRUD />

        <div class="mt-3" />

        <PlayerScore />
      </BCard>
    </div>
  </div>
</template>

<script setup>
import { useGameStore } from '~/stores/game.js';

const game = useGameStore();
</script>
