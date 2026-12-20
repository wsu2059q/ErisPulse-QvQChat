<script setup lang="ts">
import { computed, reactive, watch } from "vue";

import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { formValues, missingRequired, renderActionPrompt } from "./a2ui";
import type { A2uiNode } from "./types";

const props = defineProps<{ node: A2uiNode }>();
const emit = defineEmits<{ action: [text: string] }>();

const card = computed(() => (props.node.type === "card" ? props.node : null));
const stack = computed(() => (props.node.type === "row" || props.node.type === "column" ? props.node : null));
const textNode = computed(() => (props.node.type === "text" ? props.node : null));
const badge = computed(() => (props.node.type === "badge" ? props.node : null));
const image = computed(() => (props.node.type === "image" ? props.node : null));
const progress = computed(() => (props.node.type === "progress" ? props.node : null));
const table = computed(() => (props.node.type === "table" ? props.node : null));
const button = computed(() => (props.node.type === "button" ? props.node : null));
const form = computed(() => (props.node.type === "form" ? props.node : null));

const values = reactive<Record<string, string | boolean>>({});
watch(
  form,
  (current) => {
    for (const key of Object.keys(values)) delete values[key];
    if (current) Object.assign(values, formValues(current.fields));
  },
  { immediate: true },
);

function onChildAction(value: string): void {
  emit("action", value);
}

function textValue(id: string): string {
  const value = values[id];
  return typeof value === "string" ? value : "";
}

function boolValue(id: string): boolean {
  return Boolean(values[id]);
}

function setText(id: string, event: Event): void {
  const target = event.target as HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
  values[id] = target.value;
}

function setChecked(id: string, event: Event): void {
  values[id] = Boolean((event.target as HTMLInputElement).checked);
}

function submitForm(): void {
  const current = form.value;
  if (!current) return;
  const missing = missingRequired(current.fields, values);
  if (missing) {
    toast(t("a2ui_form_incomplete", { field: missing.label || missing.id }), "wr");
    return;
  }
  const prompt = renderActionPrompt(current.submit?.prompt ?? "", current.fields, values);
  if (prompt) emit("action", prompt);
}
</script>

<template>
  <div v-if="card" class="a2ui-card">
    <header v-if="card.title || card.subtitle" class="a2ui-card-head">
      <div v-if="card.title" class="a2ui-card-title">{{ card.title }}</div>
      <div v-if="card.subtitle" class="a2ui-card-subtitle">{{ card.subtitle }}</div>
    </header>
    <A2uiNode v-for="(child, i) in card.children ?? []" :key="i" :node="child" @action="onChildAction" />
  </div>

  <div v-else-if="stack" class="a2ui-stack" :class="stack.type === 'row' ? 'is-row' : 'is-column'">
    <A2uiNode v-for="(child, i) in stack.children ?? []" :key="i" :node="child" @action="onChildAction" />
  </div>

  <pre v-else-if="textNode && textNode.variant === 'code'" class="a2ui-text is-code" :class="`tone-${textNode.tone ?? 'default'}`">{{ textNode.text }}</pre>
  <p v-else-if="textNode" class="a2ui-text" :class="[`is-${textNode.variant ?? 'body'}`, `tone-${textNode.tone ?? 'default'}`]">
    {{ textNode.text }}
  </p>

  <div v-else-if="badge" class="a2ui-badge-wrap">
    <span class="a2ui-badge" :class="`tone-${badge.tone ?? 'default'}`">{{ badge.text }}</span>
  </div>

  <hr v-else-if="node.type === 'divider'" class="a2ui-divider" />

  <img
    v-else-if="image"
    class="a2ui-image"
    :src="image.src"
    :alt="image.alt ?? ''"
    :style="image.height ? { height: `${image.height}px` } : undefined"
    loading="lazy"
    referrerpolicy="no-referrer"
  />

  <div v-else-if="progress" class="a2ui-progress">
    <div class="a2ui-progress-head">
      <span>{{ progress.label ?? "" }}</span>
      <span class="num">{{ Math.round(progress.value) }}%</span>
    </div>
    <div class="a2ui-progress-track">
      <span class="a2ui-progress-fill" :style="{ width: `${Math.max(0, Math.min(100, progress.value))}%` }" />
    </div>
  </div>

  <div v-else-if="table" class="a2ui-table-wrap">
    <table class="a2ui-table">
      <thead>
        <tr>
          <th v-for="(col, i) in table.columns" :key="i">{{ col }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, ri) in table.rows" :key="ri">
          <td v-for="(cell, ci) in row" :key="ci">{{ cell }}</td>
        </tr>
      </tbody>
    </table>
    <div v-if="table.caption" class="a2ui-caption">{{ table.caption }}</div>
  </div>

  <button
    v-else-if="button"
    type="button"
    class="a2ui-btn"
    :class="`v-${button.variant ?? 'secondary'}`"
    :disabled="button.disabled"
    @click="emit('action', button.prompt)"
  >
    {{ button.label }}
  </button>

  <form v-else-if="form" class="a2ui-form" @submit.prevent="submitForm">
    <label
      v-for="field in form.fields"
      :key="field.id"
      class="a2ui-field"
      :class="{ 'is-check': field.type === 'checkbox' }"
    >
      <span v-if="field.type !== 'checkbox'" class="a2ui-field-label">
        {{ field.label || field.id }}<span v-if="field.required" class="a2ui-req">*</span>
      </span>
      <textarea
        v-if="field.type === 'input' && field.multiline"
        :value="textValue(field.id)"
        class="a2ui-input"
        :placeholder="field.placeholder ?? ''"
        rows="3"
        @input="setText(field.id, $event)"
      />
      <input
        v-else-if="field.type === 'input'"
        :value="textValue(field.id)"
        class="a2ui-input"
        :placeholder="field.placeholder ?? ''"
        @input="setText(field.id, $event)"
      />
      <select
        v-else-if="field.type === 'select'"
        :value="textValue(field.id)"
        class="a2ui-input"
        @change="setText(field.id, $event)"
      >
        <option v-for="opt in field.options ?? []" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
      </select>
      <template v-else>
        <input
          type="checkbox"
          class="a2ui-check"
          :checked="boolValue(field.id)"
          @change="setChecked(field.id, $event)"
        />
        <span class="a2ui-check-label">{{ field.label || field.id }}</span>
      </template>
    </label>
    <div class="a2ui-form-actions">
      <button type="submit" class="a2ui-btn" :class="`v-${form.submit?.variant ?? 'primary'}`">
        {{ form.submit?.label ?? "Submit" }}
      </button>
    </div>
  </form>
</template>

<style scoped>
.a2ui-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  border: 1px solid var(--bd);
  border-radius: var(--radius-lg, 14px);
  background: var(--bg-t);
  box-shadow: var(--shadow-card);
}

.a2ui-card-head {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.a2ui-card-title {
  font-size: 14px;
  font-weight: 650;
  color: var(--tx-p);
  line-height: 1.35;
}

.a2ui-card-subtitle {
  font-size: 12px;
  color: var(--tx-t);
  line-height: 1.4;
}

.a2ui-stack {
  display: flex;
  gap: 10px;
}

.a2ui-stack.is-row {
  flex-direction: row;
  align-items: center;
  flex-wrap: wrap;
}

.a2ui-stack.is-column {
  flex-direction: column;
}

.a2ui-text {
  font-size: 14px;
  line-height: 1.55;
  color: var(--tx-p);
  white-space: pre-wrap;
  word-break: break-word;
  margin: 0;
}

.a2ui-text.is-title {
  font-size: 17px;
  font-weight: 650;
  line-height: 1.35;
}

.a2ui-text.is-subtitle {
  font-size: 15px;
  font-weight: 500;
  color: var(--tx-s);
}

.a2ui-text.is-caption {
  font-size: 12px;
  color: var(--tx-t);
}

.a2ui-text.is-code {
  padding: 10px 12px;
  border-radius: var(--radius-md, 10px);
  background: var(--bg-s);
  border: 1px solid var(--bd);
  font-size: 12.5px;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  line-height: 1.5;
  overflow-x: auto;
  white-space: pre;
}

.a2ui-text.tone-muted {
  color: var(--tx-t);
}

.a2ui-text.tone-ok {
  color: var(--ok-c);
}

.a2ui-text.tone-warn {
  color: var(--wr-c);
}

.a2ui-text.tone-error {
  color: var(--er-c);
}

.a2ui-text.tone-info {
  color: var(--pr-c);
}

.a2ui-badge-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.a2ui-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: var(--radius-pill, 999px);
  border: 1px solid var(--bd);
  background: var(--accent-soft);
  color: var(--tx-s);
  font-size: 12px;
  line-height: 1.5;
  white-space: nowrap;
}

.a2ui-badge.tone-ok {
  background: var(--ok-bg);
  border-color: var(--ok-bd);
  color: var(--ok-c);
}

.a2ui-badge.tone-warn {
  background: var(--wr-bg);
  border-color: var(--wr-bd);
  color: var(--wr-c);
}

.a2ui-badge.tone-error {
  background: var(--er-bg);
  border-color: var(--er-bd);
  color: var(--er-c);
}

.a2ui-badge.tone-info {
  background: var(--pr-bg);
  border-color: var(--pr-bd);
  color: var(--pr-c);
}

.a2ui-badge.tone-muted {
  color: var(--tx-t);
}

.a2ui-divider {
  width: 100%;
  height: 1px;
  border: 0;
  background: var(--bd);
}

.a2ui-image {
  display: block;
  max-width: 100%;
  max-height: 360px;
  border-radius: var(--radius-md, 10px);
  object-fit: contain;
  background: var(--bg-s);
}

.a2ui-progress {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.a2ui-progress-head {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 12px;
  color: var(--tx-t);
}

.a2ui-progress-track {
  height: 6px;
  border-radius: 999px;
  background: var(--accent-soft);
  overflow: hidden;
}

.a2ui-progress-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--accent-fill);
}

.a2ui-table-wrap {
  display: flex;
  flex-direction: column;
  gap: 6px;
  overflow-x: auto;
}

.a2ui-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.a2ui-table th,
.a2ui-table td {
  padding: 6px 10px;
  border-bottom: 1px solid var(--bd);
  text-align: left;
  vertical-align: top;
  word-break: break-word;
}

.a2ui-table th {
  color: var(--tx-t);
  font-weight: 550;
  white-space: nowrap;
}

.a2ui-table tr:last-child td {
  border-bottom: 0;
}

.a2ui-caption {
  font-size: 12px;
  color: var(--tx-t);
}

.a2ui-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: var(--radius-md, 10px);
  border: 1px solid var(--bd);
  background: var(--bg-s);
  color: var(--tx-p);
  font-size: 13px;
  font-weight: 500;
  line-height: 1.5;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease, opacity 0.15s ease;
}

.a2ui-btn:hover {
  border-color: var(--bd-h);
  background: var(--accent-soft);
}

.a2ui-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.a2ui-btn.v-primary {
  border-color: transparent;
  background: var(--accent-fill);
  color: #fff;
}

.a2ui-btn.v-primary:hover {
  background: var(--accent-fill-h);
}

.a2ui-btn.v-ghost {
  border-color: transparent;
  background: transparent;
  color: var(--accent);
}

.a2ui-btn.v-danger {
  border-color: var(--er-bd);
  background: var(--er-bg);
  color: var(--er-c);
}

.a2ui-btn.v-danger:hover {
  border-color: var(--er-c);
}

.a2ui-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.a2ui-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--tx-s);
}

.a2ui-field.is-check {
  flex-direction: row;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--tx-p);
}

.a2ui-field-label {
  font-weight: 500;
}

.a2ui-req {
  margin-left: 2px;
  color: var(--er-c);
}

.a2ui-input {
  width: 100%;
  min-width: 0;
  padding: 7px 10px;
  border: 1px solid var(--bd);
  border-radius: var(--radius-md, 10px);
  background: var(--bg-s);
  color: var(--tx-p);
  font-size: 13px;
  line-height: 1.5;
  outline: none;
}

.a2ui-input:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px var(--accent-ring);
}

.a2ui-check {
  width: 15px;
  height: 15px;
  accent-color: var(--accent);
}

.a2ui-form-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
