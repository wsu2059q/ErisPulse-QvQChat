<script setup lang="ts">
import { onBeforeUnmount, onMounted } from "vue";

import Icon from "./Icon.vue";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title?: string;
    width?: string;
    height?: string;
    top?: string;
    bottom?: string;
    busy?: boolean;
  }>(),
  { title: "", width: "", height: "", top: "", bottom: "", busy: false },
);
const emit = defineEmits<{ close: [] }>();

function requestClose(): void {
  if (!props.busy) emit("close");
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape" && props.open) requestClose();
}

onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="drawer-overlay" @mousedown="requestClose" />
    <aside
      v-if="open"
      class="drawer"
      :class="{ 'is-busy': busy }"
      :style="[
        width ? { width: `min(${width}, 100vw)` } : undefined,
        height ? { height, maxHeight: height } : undefined,
        top ? { top } : undefined,
        bottom ? { bottom } : undefined,
      ]"
      role="dialog"
      aria-modal="true"
      :aria-busy="busy"
      :aria-label="title || undefined"
    >
      <div class="drawer-head">
        <slot name="header">
          <h2 class="drawer-title">{{ title }}</h2>
        </slot>
        <button
          type="button"
          class="btn btn-icon btn-ghost"
          :disabled="busy"
          :aria-label="$t('qvq.action.close')"
          @click="requestClose"
        >
          <Icon name="x" />
        </button>
      </div>
      <div class="drawer-body">
        <div class="drawer-content">
          <slot />
        </div>
      </div>
      <div v-if="$slots.footer" class="drawer-foot">
        <slot name="footer" />
      </div>
    </aside>
  </Teleport>
</template>
