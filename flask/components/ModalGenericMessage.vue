<template>
  <BModal
    v-model="app.message.show"
    :title="app.message.title"
    ok-only
    no-close-on-backdrop
    no-close-on-esc
  >
    {{ app.message.text }}
  </BModal>
</template>

<script setup>
import { useAppStore } from '~/stores/app.js';

const app = useAppStore();
</script>
