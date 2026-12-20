<script setup lang="ts">
import { computed, ref } from "vue";

import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";

const props = withDefaults(
  defineProps<{
    modelValue: string[];
    options?: string[];
    placeholder?: string;
    ariaLabel?: string;
    allowCustom?: boolean;
  }>(),
  { options: () => [], placeholder: "", ariaLabel: "", allowCustom: true },
);

const emit = defineEmits<{ "update:modelValue": [value: string[]] }>();

const query = ref("");
const selected = computed(() => props.modelValue.map(String));
const selectedSet = computed(() => new Set(selected.value));

const available = computed(() => {
  const needle = query.value.trim().toLowerCase();
  return [...new Set(props.options)].filter(
    (option) => !selectedSet.value.has(option) && (!needle || option.toLowerCase().includes(needle)),
  );
});

function update(next: string[]): void {
  emit("update:modelValue", [...new Set(next)]);
}

function toggle(option: string): void {
  update(selectedSet.value.has(option)
    ? selected.value.filter((item) => item !== option)
    : [...selected.value, option]);
}

function remove(item: string): void {
  update(selected.value.filter((entry) => entry !== item));
}

function add(): void {
  if (!props.allowCustom) return;
  const items = query.value
    .split(/[,，\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
  if (!items.length) return;
  update([...selected.value, ...items]);
  query.value = "";
}

function onInput(event: Event): void {
  query.value = (event.target as HTMLInputElement).value;
}

function onKey(event: KeyboardEvent): void {
  if (event.isComposing) return;
  if (event.key === "Enter") {
    event.preventDefault();
    add();
  } else if (event.key === "Backspace" && !query.value && selected.value.length) {
    remove(selected.value[selected.value.length - 1]!);
  }
}
</script>

<template>
  <div class="tag-input">
    <div v-if="selected.length" class="tag-selected">
      <span v-for="item in selected" :key="item" class="tag-chip" :title="item">
        <span class="tag-chip-text">{{ item }}</span>
        <button type="button" class="tag-chip-x" :aria-label="`${t('del')} ${item}`" @click="remove(item)">
          <Icon name="x" :size="11" />
        </button>
      </span>
    </div>
    <div class="tag-entry">
      <input
        class="ep-input"
        :value="query"
        :placeholder="placeholder"
        :aria-label="ariaLabel || placeholder"
        :spellcheck="false"
        @input="onInput"
        @keydown="onKey"
      />
      <button v-if="allowCustom && query.trim()" type="button" class="btn btn-sm btn-secondary" @click="add">
        {{ t("tag_add") }}
      </button>
    </div>
    <div v-if="available.length" class="tag-options">
      <button
        v-for="option in available"
        :key="option"
        type="button"
        class="tag-option"
        :aria-label="option"
        @click="toggle(option)"
      >
        {{ option }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.tag-input {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}

.tag-selected {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.tag-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 4px 5px 4px 10px;
  border: 1px solid var(--bd);
  border-radius: var(--radius-pill);
  background: var(--bg-s);
  color: var(--tx-p);
  font-size: 12px;
  line-height: 1.4;
}

.tag-chip-text {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tag-chip-x {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--tx-t);
  cursor: pointer;
}

.tag-chip-x:hover {
  background: var(--accent-soft);
  color: var(--accent);
}

.tag-entry {
  display: flex;
  align-items: center;
  gap: 8px;
}

.tag-entry .ep-input {
  min-height: 38px;
  padding: 8px 12px;
  font-size: 13px;
}

.tag-options {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 150px;
  padding: 8px;
  overflow-y: auto;
  border: 1px solid var(--bd);
  border-radius: var(--radius-md);
  background: var(--bg-s);
}

.tag-option {
  padding: 4px 10px;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  background: var(--bg-t);
  color: var(--tx-s);
  font-size: 12px;
  line-height: 1.4;
  cursor: pointer;
  transition:
    background-color var(--dur-fast) var(--ease-smooth),
    border-color var(--dur-fast) var(--ease-smooth),
    color var(--dur-fast) var(--ease-smooth);
}

.tag-option:hover {
  border-color: var(--accent);
  background: var(--accent-soft);
  color: var(--accent);
}
</style>
