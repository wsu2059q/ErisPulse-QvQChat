<script setup lang="ts">
import { onBeforeUnmount, onMounted } from "vue";

import Icon from "./Icon.vue";

const props = withDefaults(
  defineProps<{ open: boolean; title?: string; wide?: boolean; closable?: boolean }>(),
  { title: "", wide: false, closable: true },
);
const emit = defineEmits<{ close: [] }>();

function onKey(event: KeyboardEvent): void {
  if (event.key !== "Escape" || !props.open) return;
  if (props.closable) emit("close");
}

onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-overlay" @mousedown.self="closable && emit('close')">
      <div
        class="modal-box"
        :class="{ 'is-wide': wide }"
        role="dialog"
        aria-modal="true"
        :aria-label="title || undefined"
      >
        <div v-if="title || $slots.header || closable" class="modal-head">
          <slot name="header">
            <h2 class="modal-title">{{ title }}</h2>
          </slot>
          <button
            v-if="closable"
            type="button"
            class="btn btn-icon btn-ghost"
            :aria-label="$t('qvq.action.close')"
            @click="emit('close')"
          >
            <Icon name="x" />
          </button>
        </div>
        <div class="modal-text">
          <slot />
        </div>
        <div v-if="$slots.footer" class="modal-actions">
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
