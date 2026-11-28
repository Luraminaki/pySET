<template>
  <div>
    <BModal
      :model-value="!app.inGame"
      title="Create / Join"
      no-close-on-backdrop
      no-close-on-esc
      no-header-close
      no-footer
    >
      <BAlert
        :model-value="app.lostGameNotice !== ''"
        variant="warning"
      >
        {{ app.lostGameNotice }}
      </BAlert>
      <BAccordion>
        <BAccordionItem
          title="NEW"
          visible
        >
          <label
            for="new-game-id"
            class="visually-hidden"
          >Game ID</label>
          <BFormInput
            id="new-game-id"
            v-model="formGameID"
            :state="validGameID"
            type="text"
            :maxlength="app.config.SESSION_NAME_MAX_CHARS"
            :placeholder="`Game ID (${GAME_ID_MIN_CHARS} characters minimum)`"
          />
          <label
            for="new-game-password"
            class="visually-hidden"
          >Game password</label>
          <BFormInput
            id="new-game-password"
            v-model="formGameSecret"
            class="mt-1"
            type="password"
            :maxlength="app.config.SESSION_NAME_MAX_CHARS"
            placeholder="Password (Leave empty if free to join)"
          />
          <BButton
            class="mt-2"
            pill
            :disabled="!validGameID || !validGameSecret"
            @click="game.createOrJoinGame(formGameID, formGameSecret)"
          >
            CREATE / JOIN
          </BButton>
        </BAccordionItem>
        <BAccordionItem
          v-for="listedGame in app.games"
          :key="listedGame.game_id"
          :title="(listedGame.has_secret ? '🔒' : '') + listedGame.game_id"
        >
          <template v-if="listedGame.has_secret">
            <label
              :for="`password-${listedGame.game_id}`"
              class="visually-hidden"
            >Password of {{ listedGame.game_id }}</label>
            <BFormInput
              :id="`password-${listedGame.game_id}`"
              v-model="formGameSecret"
              type="password"
              :maxlength="app.config.SESSION_NAME_MAX_CHARS"
              placeholder="Password"
            />
          </template>
          <BButton
            class="mt-2"
            pill
            :disabled="listedGame.has_secret && (formGameSecret.trim() === '' || !validGameSecret)"
            @click="game.createOrJoinGame(listedGame.game_id, listedGame.has_secret ? formGameSecret : '')"
          >
            JOIN
          </BButton>
        </BAccordionItem>
      </BAccordion>
    </BModal>

    <SetGame v-if="app.inGame" />
  </div>
</template>

<script setup>
import { computed, ref } from 'vue';
import { useAppStore } from '~/stores/app.js';
import { useGameStore } from '~/stores/game.js';

/**
 * Shortest game id the form accepts. A client-side rule only: the backend takes any non-empty id
 * (after stripping it).
 */
const GAME_ID_MIN_CHARS = 3;

const app = useAppStore();
const game = useGameStore();

// The form, not the joined game: what's typed here only becomes the game's credentials once
// joining succeeds (see app.enterGame).
const formGameID = ref('');
const formGameSecret = ref('');

// The backend strips the id and the secret, then rejects (never truncates) an over-long one.
const validGameID = computed(() => {
  const length = formGameID.value.trim().length;
  return length >= GAME_ID_MIN_CHARS && length <= app.config.SESSION_NAME_MAX_CHARS;
});
const validGameSecret = computed(() => (formGameSecret.value.trim().length <= app.config.SESSION_NAME_MAX_CHARS));
</script>
