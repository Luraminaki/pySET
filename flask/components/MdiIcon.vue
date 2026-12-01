<template>
  <!-- Sized and placed like the @mdi/font glyph it replaces: a 1em square that dips 0.125em
       under the text baseline, as the font's glyph box did.
       Decorative only: the button's text names the action. Styled inline rather than in a
       <style> block, which Vite would ship as one more stylesheet request. -->
  <svg
    width="1em"
    height="1em"
    viewBox="0 0 24 24"
    fill="currentColor"
    style="vertical-align: -0.125em"
    aria-hidden="true"
    focusable="false"
  >
    <path :d="path" />
  </svg>
</template>

<script setup>
defineProps({
  /** The icon's SVG path, one of @mdi/js's named exports (e.g. mdiReload). */
  path: { type: String, required: true },
});
</script>
