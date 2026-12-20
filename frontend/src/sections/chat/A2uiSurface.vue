<script setup lang="ts">
import A2uiNode from "./A2uiNode.vue";
import type { A2uiSurface } from "./types";

defineProps<{ surface: A2uiSurface }>();
const emit = defineEmits<{ action: [text: string] }>();

function onNodeAction(value: string): void {
  emit("action", value);
}
</script>

<template>
  <section v-if="surface && Array.isArray(surface.components)" class="a2ui">
    <header v-if="surface.title" class="a2ui-title">{{ surface.title }}</header>
    <A2uiNode v-for="(node, i) in surface.components" :key="i" :node="node" @action="onNodeAction" />
  </section>
</template>

<style scoped>
.a2ui {
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 100%;
  max-width: 640px;
  margin-top: 10px;
}

.a2ui-title {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--tx-t);
  text-transform: uppercase;
}
</style>
