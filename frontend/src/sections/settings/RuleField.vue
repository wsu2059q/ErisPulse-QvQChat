<script setup lang="ts">
import { computed, ref, watch } from "vue";

import { SECRET_MASK, type ConfigField, type SelectOption } from "@/api/config";
import { RULE_HINT_MAX_CHARS, SELECT_SEARCH_THRESHOLD } from "@/app/constants";
import { t } from "@/i18n";
import EpSelect from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import TagInput from "@/ui/TagInput.vue";
import Icon from "@/ui/Icon.vue";
import { descOf, splitHint, titleOf } from "./model";

const props = defineProps<{
  field: ConfigField;
  modelValue: unknown;
  error?: string;
  dirty?: boolean;
  showKey?: boolean;
}>();

const emit = defineEmits<{
  "update:modelValue": [value: unknown];
  revert: [];
}>();

/** 占满一行、排在说明下方的控件 */
const WIDE_WIDGETS = ["json", "list", "lines", "checks", "model_map", "tags"];

const reveal = ref(false);
const expanded = ref(false);
const buffer = ref("");
const focused = ref(false);

const choices = computed<string[]>(() => props.field.choices ?? []);

/** 列表项用可搜索的标签选择，允许自定义通配值；长文本行仍用文本域 */
const widget = computed(() => {
  const kind = props.field.widget || "text";
  if (kind === "list" || (kind === "lines" && choices.value.length)) return "tags";
  return kind;
});

const options = computed<SelectOption[]>(() =>
  (props.field.options ?? []).map((item) =>
    typeof item === "string" ? { label: item, value: item } : item,
  ),
);
const choiceOptions = computed<SelectOption[]>(() =>
  choices.value.map((item) => ({ label: item, value: item })),
);

const title = computed(() => titleOf(props.field));
const parts = computed(() => {
  const { hint, detail } = splitHint(descOf(props.field));
  if (hint.length <= RULE_HINT_MAX_CHARS) return { hint, detail };
  return {
    hint: `${hint.slice(0, RULE_HINT_MAX_CHARS)}…`,
    detail: [hint.slice(RULE_HINT_MAX_CHARS), detail].filter(Boolean).join(" "),
  };
});
const wide = computed(() => WIDE_WIDGETS.includes(widget.value));
/** 后端把已保存的 secret 值掩码返回，掩码不是可解析的 JSON */
const masked = computed(() => Boolean(props.field.secret) && props.modelValue === SECRET_MASK);
const message = computed(() => {
  if (props.error) return props.error;
  if (widget.value === "json" && typeof props.modelValue === "string" && !masked.value) {
    return t("settings_json_bad");
  }
  return "";
});
const placeholderOf = computed(() => props.field.placeholder || (masked.value ? t("settings_secret_saved") : ""));

const text = computed(() => (props.modelValue === null || props.modelValue === undefined ? "" : String(props.modelValue)));
const numberValue = computed<number | null>(() => {
  const value = props.modelValue;
  return value === null || value === undefined || value === "" ? null : Number(value);
});
const listValue = computed<string[]>(() =>
  Array.isArray(props.modelValue) ? props.modelValue.map(String) : [],
);
const mapValue = computed<Record<string, string>>(() =>
  props.modelValue && typeof props.modelValue === "object" && !Array.isArray(props.modelValue)
    ? (props.modelValue as Record<string, string>)
    : {},
);

const minimum = computed(() => (props.field.min == null ? undefined : Number(props.field.min)));
const maximum = computed(() => (props.field.max == null ? undefined : Number(props.field.max)));
const step = computed(() => (props.field.step == null ? undefined : Number(props.field.step)));
const searchable = computed(() => options.value.length > SELECT_SEARCH_THRESHOLD);

function format(value: unknown): string {
  if (widget.value === "json") {
    if (value === SECRET_MASK) return "";
    return typeof value === "string" ? value : JSON.stringify(value ?? {}, null, 2);
  }
  return Array.isArray(value) ? value.join("\n") : "";
}

// 焦点不在文本域时才用外部值覆盖缓冲，避免输入过程中光标跳动
watch(
  () => [props.modelValue, widget.value] as const,
  () => {
    if (!focused.value) buffer.value = format(props.modelValue);
  },
  { immediate: true },
);

function onBuffer(event: Event): void {
  buffer.value = (event.target as HTMLTextAreaElement).value;
  if (widget.value !== "json") {
    emit(
      "update:modelValue",
      buffer.value.split("\n").map((line) => line.trim()).filter(Boolean),
    );
    return;
  }
  const source = buffer.value.trim();
  if (!source) {
    emit("update:modelValue", {});
    return;
  }
  try {
    emit("update:modelValue", JSON.parse(source));
  } catch {
    emit("update:modelValue", buffer.value);
  }
}

function onText(event: Event): void {
  emit("update:modelValue", (event.target as HTMLInputElement).value);
}

function onNumber(event: Event): void {
  const raw = (event.target as HTMLInputElement).value;
  emit("update:modelValue", raw.trim() ? Number(raw) : "");
}

function toggle(option: string): void {
  const next = new Set(listValue.value);
  if (next.has(option)) next.delete(option);
  else next.add(option);
  emit("update:modelValue", [...next]);
}

function setKind(kind: string, value: string): void {
  const next = { ...mapValue.value };
  if (value) next[kind] = value;
  else delete next[kind];
  emit("update:modelValue", next);
}
</script>

<template>
  <div class="rule" :class="{ 'is-wide': wide, 'is-error': Boolean(message) }">
    <div class="rule-main">
      <div class="rule-head">
        <button
          v-if="dirty"
          type="button"
          class="rule-revert"
          :title="$t('cf_revert')"
          :aria-label="$t('cf_revert')"
          @click="emit('revert')"
        >
          <Icon name="arrow-up" :size="11" />
        </button>
        <span class="rule-title">{{ title }}</span>
        <span v-if="field.dangerous" class="rule-danger">
          {{ $t("settings_dangerous") }}
        </span>
        <code v-if="showKey" class="rule-key">{{ field.key }}</code>
      </div>
      <p v-if="parts.hint" class="rule-hint">{{ parts.hint }}</p>
      <button v-if="parts.detail" type="button" class="rule-more" @click="expanded = !expanded">
        {{ $t(expanded ? "cf_detail_less" : "cf_detail_more") }}
        <Icon name="chevron-down" :size="12" />
      </button>
      <p v-if="parts.detail && expanded" class="rule-detail">{{ parts.detail }}</p>
      <p v-if="message" class="rule-error">{{ message }}</p>
    </div>

    <div class="rule-control">
      <EpSwitch
        v-if="widget === 'switch'"
        :model-value="Boolean(modelValue)"
        :label="title"
        @update:model-value="emit('update:modelValue', $event)"
      />
      <input
        v-else-if="widget === 'number'"
        type="number"
        class="ep-input rule-number"
        :value="numberValue ?? ''"
        :min="minimum"
        :max="maximum"
        :step="step"
        :placeholder="field.placeholder || ''"
        @input="onNumber"
      />
      <div v-else-if="widget === 'slider'" class="rule-slider">
        <input
          type="range"
          :value="numberValue ?? minimum ?? 0"
          :min="minimum ?? 0"
          :max="maximum"
          :step="step ?? 0.05"
          :aria-label="title"
          @input="onNumber"
        />
        <input
          type="number"
          class="ep-input rule-number"
          :value="numberValue ?? ''"
          :min="minimum"
          :max="maximum"
          :step="step"
          @input="onNumber"
        />
      </div>
      <EpSelect
        v-else-if="widget === 'select'"
        :model-value="text"
        :options="options"
        :searchable="searchable"
        @update:model-value="emit('update:modelValue', $event)"
      />
      <EpSelect
        v-else-if="widget === 'text' && choices.length"
        :model-value="text"
        :options="choiceOptions"
        searchable
        clearable
        :placeholder="field.placeholder || $t('cf_inherit')"
        @update:model-value="emit('update:modelValue', $event || '')"
      />
      <div v-else-if="widget === 'text'" class="rule-secret">
        <input
          class="ep-input"
          :type="field.secret && !reveal ? 'password' : 'text'"
          :value="text"
          :placeholder="field.placeholder || ''"
          autocomplete="off"
          :spellcheck="false"
          @input="onText"
        />
        <button
          v-if="field.secret"
          type="button"
          class="btn btn-icon btn-ghost"
          :aria-label="$t(reveal ? 'settings_hide' : 'settings_show')"
          @click="reveal = !reveal"
        >
          <Icon :name="reveal ? 'eye' : 'lock'" :size="14" />
        </button>
      </div>
      <TagInput
        v-else-if="widget === 'tags'"
        :model-value="listValue"
        :options="choices"
        :aria-label="title"
        :placeholder="$t('qvq.rules.add_item')"
        @update:model-value="emit('update:modelValue', $event)"
      />
      <div v-else-if="widget === 'checks'" class="rule-checks">
        <label v-for="option in options" :key="option.value" class="ep-check">
          <input
            type="checkbox"
            :checked="listValue.includes(option.value)"
            @change="toggle(option.value)"
          />
          <span>{{ option.label }}</span>
        </label>
      </div>
      <div v-else-if="widget === 'model_map'" class="rule-map">
        <div v-for="kind in field.items ?? []" :key="kind" class="rule-map-row">
          <span class="rule-map-kind">{{ $t(`task_kind_${kind}`) }}</span>
          <EpSelect
            :model-value="mapValue[kind] ?? ''"
            :options="choiceOptions"
            searchable
            clearable
            :placeholder="$t('cf_inherit')"
            @update:model-value="(value) => setKind(kind, value)"
          />
        </div>
      </div>
      <textarea
        v-else
        class="ep-input rule-area"
        :value="buffer"
        rows="4"
        :spellcheck="false"
        :placeholder="placeholderOf"
        @focus="focused = true"
        @blur="focused = false"
        @input="onBuffer"
      />
    </div>
  </div>
</template>

<style scoped>
.rule {
  display: flex;
  gap: 20px;
  padding: 12px 0;
}

.rule + .rule {
  border-top: 1px solid var(--bd);
}

.rule.is-wide {
  flex-direction: column;
  gap: 10px;
}

.rule-main {
  flex: 1;
  min-width: 0;
}

.rule-control {
  flex-shrink: 0;
  width: 240px;
}

.rule-control :deep(.ep-select-root) {
  display: flex;
  flex: 1 1 auto;
  width: 100%;
}

.rule.is-wide .rule-control {
  width: 100%;
}

.rule-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  color: var(--tx-p);
  font-size: 14px;
  font-weight: 600;
}

.rule-revert {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border: none;
  border-radius: 50%;
  background: var(--accent-soft);
  color: var(--accent);
  cursor: pointer;
}

.rule-danger {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--er-c);
  font-size: 12px;
  font-weight: 600;
}

.rule-key {
  padding: 1px 6px;
  border-radius: var(--radius-xs);
  background: var(--bg-s);
  color: var(--tx-t);
  font-family: ui-monospace, SFMono-Regular, "Cascadia Mono", Consolas, monospace;
  font-size: 11px;
}

.rule-hint,
.rule-detail {
  margin-top: 4px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--tx-s);
}

.rule-detail {
  color: var(--tx-t);
}

.rule-more {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
  padding: 0;
  border: none;
  background: none;
  color: var(--tx-t);
  font-size: 12px;
  cursor: pointer;
}

.rule-more:hover {
  color: var(--accent);
}

.rule-error {
  margin-top: 6px;
  color: var(--er-c);
  font-size: 12px;
}

.rule.is-error .ep-input {
  border-color: var(--er-bd);
}

.rule-number {
  width: 100%;
}

.rule-slider {
  display: flex;
  align-items: center;
  gap: 10px;
}

.rule-slider input[type="range"] {
  flex: 1;
  accent-color: var(--accent);
}

.rule-slider .rule-number {
  width: 96px;
}

.rule-secret {
  display: flex;
  gap: 6px;
}

.rule-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.rule-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  max-width: 100%;
  padding: 3px 4px 3px 10px;
  border: 1px solid color-mix(in srgb, var(--accent) 30%, transparent);
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--tx-p);
  font-size: 12px;
  font-weight: 600;
}

.rule-tag-x {
  display: inline-flex;
  padding: 2px;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.rule-tag-x:hover {
  background: color-mix(in srgb, var(--accent) 18%, transparent);
}

.rule-tag-add {
  width: 160px;
}

.rule-checks {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
}

.rule-map {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rule-map-row {
  display: grid;
  grid-template-columns: 120px minmax(0, 1fr);
  align-items: center;
  gap: 10px;
  font-size: 13px;
}

.rule-area {
  width: 100%;
  min-height: 84px;
  font-family: ui-monospace, SFMono-Regular, "Cascadia Mono", Consolas, monospace;
  font-size: 12.5px;
  line-height: 1.55;
  resize: vertical;
}

@media (max-width: 640px) {
  .rule {
    flex-direction: column;
    gap: 10px;
  }

  .rule-control {
    width: 100%;
  }

  .rule-map-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
