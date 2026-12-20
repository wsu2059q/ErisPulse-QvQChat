<script setup lang="ts">
import { computed, ref } from "vue";

import { t } from "@/i18n";
import EpMenu from "./EpMenu.vue";
import Icon from "./Icon.vue";

const props = withDefaults(defineProps<{ modelValue: string; placeholder?: string; title?: string }>(), {
  placeholder: "",
  title: "",
});
const emit = defineEmits<{ "update:modelValue": [value: string] }>();

const menu = ref<InstanceType<typeof EpMenu> | null>(null);

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

function toKey(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function parse(value: string): Date {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return match ? new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3])) : new Date();
}

const view = ref(parse(props.modelValue));
const todayKey = toKey(new Date());

const weekdays = Array.from({ length: 7 }, (_, index) =>
  new Intl.DateTimeFormat(undefined, { weekday: "narrow" }).format(new Date(2024, 0, 1 + index)),
);

const title = computed(() => {
  try {
    return new Intl.DateTimeFormat(undefined, { year: "numeric", month: "long" }).format(view.value);
  } catch {
    return `${view.value.getFullYear()}-${pad(view.value.getMonth() + 1)}`;
  }
});

const cells = computed(() => {
  const first = new Date(view.value.getFullYear(), view.value.getMonth(), 1);
  const offset = (first.getDay() + 6) % 7;
  const start = new Date(first);
  start.setDate(1 - offset);
  return Array.from({ length: 42 }, (_, index) => {
    const date = new Date(start);
    date.setDate(start.getDate() + index);
    return date;
  });
});

function shift(delta: number): void {
  view.value = new Date(view.value.getFullYear(), view.value.getMonth() + delta, 1);
}

function pick(date: Date): void {
  emit("update:modelValue", toKey(date));
  menu.value?.close();
}

function clear(): void {
  emit("update:modelValue", "");
  menu.value?.close();
}

function today(): void {
  emit("update:modelValue", todayKey);
  menu.value?.close();
}
</script>

<template>
  <EpMenu ref="menu">
    <template #trigger="{ toggle, open }">
      <button type="button" class="date-trigger" :class="{ 'is-open': open }" :title="title || undefined" @click="toggle">
        <span class="date-label" :class="{ 'is-placeholder': !modelValue }">
          {{ modelValue || placeholder }}
        </span>
        <Icon name="calendar" :size="15" class="date-icon" />
      </button>
    </template>
    <div class="date-panel">
      <div class="date-head">
        <button type="button" class="btn btn-icon btn-ghost btn-xs" :aria-label="t('qvq.action.prev')" @click="shift(-1)">
          <Icon name="chevron-left" :size="14" />
        </button>
        <span class="date-title">{{ title }}</span>
        <button type="button" class="btn btn-icon btn-ghost btn-xs" :aria-label="t('qvq.action.next')" @click="shift(1)">
          <Icon name="chevron-right" :size="14" />
        </button>
      </div>
      <div class="date-week">
        <span v-for="label in weekdays" :key="label">{{ label }}</span>
      </div>
      <div class="date-grid">
        <button
          v-for="date in cells"
          :key="toKey(date)"
          type="button"
          class="date-cell"
          :class="{
            outside: date.getMonth() !== view.getMonth(),
            today: toKey(date) === todayKey,
            selected: toKey(date) === modelValue,
          }"
          @click="pick(date)"
        >
          {{ date.getDate() }}
        </button>
      </div>
      <div class="date-foot">
        <button type="button" class="btn btn-xs btn-ghost" @click="clear">{{ t("date_clear") }}</button>
        <button type="button" class="btn btn-xs btn-ghost" @click="today">{{ t("date_today") }}</button>
      </div>
    </div>
  </EpMenu>
</template>

<style scoped>
.date-trigger {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 36px;
  padding: 6px 12px;
  border: none;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  color: var(--tx-p);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition:
    background-color var(--dur-hover) var(--ease-smooth),
    box-shadow var(--dur-hover) var(--ease-smooth);
}

.date-trigger:hover,
.date-trigger.is-open {
  background: var(--bg-t);
  box-shadow: 0 0 0 3px var(--accent-ring);
}

.date-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.date-label.is-placeholder {
  color: var(--tx-t);
}

.date-icon {
  flex-shrink: 0;
  color: var(--tx-t);
}

.date-panel {
  width: 248px;
}

.date-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 6px;
}

.date-title {
  font-size: 13px;
  font-weight: 600;
}

.date-week,
.date-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 2px;
}

.date-week span {
  padding: 4px 0;
  font-size: 11px;
  color: var(--tx-t);
  text-align: center;
}

.date-cell {
  height: 30px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--tx-p);
  font-size: 12px;
  cursor: pointer;
  transition:
    background-color var(--dur-fast) var(--ease-smooth),
    color var(--dur-fast) var(--ease-smooth);
}

.date-cell:hover {
  background: var(--accent-soft);
}

.date-cell.outside {
  color: var(--tx-t);
  opacity: 0.6;
}

.date-cell.today {
  box-shadow: inset 0 0 0 1px var(--accent-ring);
}

.date-cell.selected {
  background: var(--accent-fill);
  color: #ffffff;
}

.date-foot {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
}
</style>
