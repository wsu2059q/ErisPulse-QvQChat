<script setup lang="ts">
withDefaults(defineProps<{ title?: string; desc?: string }>(), {
  title: "",
  desc: "",
});
</script>

<template>
  <div class="empty-state">
    <div v-if="title" class="empty-title">{{ title }}</div>
    <div v-if="desc" class="empty-desc">{{ desc }}</div>
    <div v-if="$slots.default" class="empty-action">
      <slot />
    </div>
  </div>
</template>
