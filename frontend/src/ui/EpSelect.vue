<script setup lang="ts">
import { computed, ref } from "vue";

import Icon from "./Icon.vue";
import EpMenu from "./EpMenu.vue";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

const props = withDefaults(
  defineProps<{
    modelValue: string;
    options: SelectOption[];
    placeholder?: string;
    searchable?: boolean;
    disabled?: boolean;
    clearable?: boolean;
  }>(),
  { placeholder: "", searchable: false, disabled: false, clearable: false },
);
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const menu = ref<InstanceType<typeof EpMenu> | null>(null);
const query = ref("");

const selected = computed(() => props.options.find((option) => option.value === props.modelValue));
const filtered = computed(() => {
  const needle = query.value.trim().toLowerCase();
  if (!needle) return props.options;
  return props.options.filter((option) => option.label.toLowerCase().includes(needle));
});

function pick(value: string): void {
  emit("update:modelValue", value);
  query.value = "";
  menu.value?.close();
}

function onTriggerKey(event: KeyboardEvent): void {
  if (event.key === "Enter" || event.key === "ArrowDown") {
    event.preventDefault();
    menu.value?.toggle();
  }
}

defineExpose({ open: () => void menu.value?.toggle() });
</script>

<template>
  <EpMenu ref="menu" class="ep-select-root">
    <template #trigger="{ toggle, open }">
      <button
        type="button"
        class="ep-input ep-select"
        :class="{ 'is-open': open, 'is-disabled': disabled }"
        :disabled="disabled"
        :aria-haspopup="'listbox'"
        :aria-expanded="open"
        @click="toggle"
        @keydown="onTriggerKey"
      >
        <span class="ep-select-label" :class="{ 'is-placeholder': !selected }">
          {{ selected ? selected.label : placeholder }}
        </span>
        <span class="ep-select-icons">
          <span
            v-if="clearable && selected"
            class="ep-select-clear"
            role="button"
            :aria-label="$t('clear')"
            @click.stop="pick('')"
          >
            <Icon name="x" :size="14" />
          </span>
          <Icon name="chevron-down" :size="14" />
        </span>
      </button>
    </template>
    <div v-if="searchable" class="ep-select-search">
      <input v-model="query" class="ep-input" :placeholder="$t('search_ph')" />
    </div>
    <div role="listbox">
      <button
        v-for="option in filtered"
        :key="option.value"
        type="button"
        class="menu-item ep-select-option"
        :class="{ 'is-selected': option.value === modelValue }"
        :disabled="option.disabled"
        role="option"
        :aria-selected="option.value === modelValue"
        @click="pick(option.value)"
      >
        <span class="truncate">{{ option.label }}</span>
        <Icon v-if="option.value === modelValue" name="check" :size="14" class="text-accent" />
      </button>
      <div v-if="!filtered.length" class="menu-label">{{ $t("mention_none") }}</div>
    </div>
  </EpMenu>
</template>

<style scoped>
/* 根节点占满父容器，长文案在按钮内截断 */
.ep-select-root {
  display: flex;
  width: 100%;
  max-width: 100%;
  min-width: 0;
}

.ep-select {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  text-align: left;
  cursor: pointer;
}

.ep-select.is-disabled {
  cursor: not-allowed;
}

.ep-select-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ep-select-label.is-placeholder {
  color: var(--tx-t);
}

.ep-select-icons {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--tx-t);
}

.ep-select-clear {
  display: inline-flex;
  padding: 2px;
  border-radius: 50%;
  color: var(--tx-t);
}

.ep-select-clear:hover {
  color: var(--tx-p);
  background: var(--bg-s);
}

.ep-select-search {
  padding: 4px 4px 8px;
}

.ep-select-option.is-selected {
  color: var(--accent);
  background: var(--accent-soft);
}
</style>
