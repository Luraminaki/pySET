<template>
  <div>
    <BNavbar
      toggleable="lg"
      :variant="app.theme"
    >
      <BNavbarBrand href="#">
        <h1>pySET</h1>
      </BNavbarBrand>
      <BNavbarNav>
        <BNavItem>GAME ID: {{ app.joinedGame?.id }}</BNavItem>
      </BNavbarNav>
      <BNavbarToggle target="nav-collapse" />

      <BCollapse
        id="nav-collapse"
        is-nav
      >
        <BNavbarNav class="ms-auto mb-2 mb-lg-0">
          <HRControl />
        </BNavbarNav>
      </BCollapse>
    </BNavbar>

    <ModalGenericMessage />
    <!-- Renders the toasts useToast() creates; mounted with the app, before any can be created. -->
    <BOrchestrator />

    <!-- A container gives the page a definite width for the game's columns to share; the bottom
         padding keeps the fixed status badges below from covering the end of the page. -->
    <div class="container mt-2 pb-4">
      <slot />
    </div>

    <div class="bottom d-flex justify-content-between">
      <div v-if="app.version">
        <span class="badge bg-dark">version</span>
        <span class="badge bg-info">{{ app.version }}</span>
      </div>

      <div v-if="app.maxGames !== null">
        <span class="badge bg-dark">games</span>
        <span :class="app.games.length < app.maxGames ? 'badge bg-success' : 'badge bg-danger'">{{ app.games.length }} / {{ app.maxGames }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from 'vue';
import { useAppStore } from '~/stores/app.js';

const app = useAppStore();

onMounted(async () => {
  app.initTheme();
  await app.loadConfig();
});
</script>

<style scoped>
.bottom {
  position: fixed;
  bottom: 0;
  left: 0;
  width: 100vw;
}
</style>
