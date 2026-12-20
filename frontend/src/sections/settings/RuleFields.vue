<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, watch } from "vue";

import { setConfig, type ConfigField } from "@/api/config";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpEmpty from "@/ui/EpEmpty.vue";
import Icon from "@/ui/Icon.vue";
import RuleField from "./RuleField.vue";
import { applySaved, fieldsOf, loadConfig } from "./model";
import type { RuleSection } from "./sections";

const props = withDefaults(
  defineProps<{
    groups: string[];
    sections?: RuleSection[];
    showKeys?: boolean;
    exact?: boolean;
    flat?: boolean;
  }>(),
  { sections: () => [], showKeys: false, exact: false, flat: false },
);

const emit = defineEmits<{ saved: [values: Record<string, unknown>] }>();

const { loading, busy, read, write } = useLoader();

const draft = reactive<Record<string, unknown>>({});
const opened = reactive<Record<string, boolean>>({});
const OPEN_STORE_PREFIX = "qvq_rules_open:";

function openKey(id: string): string {
  return `${OPEN_STORE_PREFIX}${props.groups.join(",")}:${id}`;
}

function storedOpen(id: string): boolean | null {
  try {
    const raw = sessionStorage.getItem(openKey(id));
    return raw === null ? null : raw === "1";
  } catch {
    return null;
  }
}

function isOpen(id: string): boolean {
  return props.exact || opened[id] !== false;
}

function toggleSection(id: string): void {
  opened[id] = !isOpen(id);
  try {
    sessionStorage.setItem(openKey(id), opened[id] ? "1" : "0");
  } catch {
    return;
  }
}
const initial = reactive<Record<string, unknown>>({});
const errors = reactive<Record<string, string>>({});

function clone<T>(value: T): T {
  return value && typeof value === "object" ? (JSON.parse(JSON.stringify(value)) as T) : value;
}

function isDirty(field: ConfigField): boolean {
  return JSON.stringify(draft[field.key]) !== JSON.stringify(initial[field.key]);
}

/** exact 为 true 时只保留归入小节的字段，用于搜索结果这类外部已经筛过的列表 */
const fields = computed(() => {
  const list = fieldsOf(props.groups);
  if (!props.exact) return list;
  const picked = new Set(props.sections.flatMap((section) => [...section.keys]));
  return list.filter((field) => picked.has(field.key));
});

const dirty = computed(() => fields.value.filter(isDirty));
const invalid = computed(() =>
  dirty.value.some((field) => {
    const value = draft[field.key];
    return value === "" || (field.widget === "json" && typeof value === "string");
  }),
);

/** 按小节归档；没落进任何小节的字段归入「其它」 */
const grouped = computed(() => {
  if (!props.sections.length) return [{ id: "", labelKey: "", fields: fields.value }];
  const placed = new Set<string>();
  const result: { id: string; labelKey: string; fields: ConfigField[] }[] = [];
  for (const section of props.sections) {
    const keys = new Set(section.keys);
    const items = fields.value.filter((field) => keys.has(field.key));
    items.forEach((field) => placed.add(field.key));
    result.push({ id: section.id, labelKey: section.labelKey, fields: items });
  }
  const rest = props.exact ? [] : fields.value.filter((field) => !placed.has(field.key));
  if (rest.length) result.push({ id: "other", labelKey: "group_other", fields: rest });
  return result.filter((section) => section.fields.length);
});

watch(
  grouped,
  (list) => {
    for (const [index, section] of list.entries()) {
      if (section.id in opened) continue;
      const stored = storedOpen(section.id);
      opened[section.id] = stored === null ? (list.length <= 4 ? true : index < 2) : stored;
    }
  },
  { immediate: true },
);

function resetField(field: ConfigField): void {
  initial[field.key] = clone(field.value);
  draft[field.key] = clone(field.value);
  delete errors[field.key];
}

// 配置项定义加载或被别处保存后，没有改动的字段跟随最新取值
watch(
  fields,
  (list) => {
    for (const field of list) {
      if (!(field.key in draft) || !isDirty(field)) resetField(field);
    }
  },
  { immediate: true },
);

function resetAll(): void {
  for (const field of fields.value) resetField(field);
}

async function save(): Promise<void> {
  const changed = dirty.value;
  for (const field of changed) {
    const value = draft[field.key];
    if (value === "") errors[field.key] = t("settings_invalid_value");
    else if (field.widget === "json" && typeof value === "string") errors[field.key] = t("settings_json_bad");
    else delete errors[field.key];
  }
  if (Object.keys(errors).length) {
    toast(t("settings_save_partial"), "er");
    return;
  }
  if (changed.some((field) => field.dangerous)) {
    const ok = await confirm(t("settings_confirm_body"), { title: t("settings_confirm_title"), danger: false });
    if (!ok) return;
  }
  const values: Record<string, unknown> = {};
  for (const field of changed) values[field.key] = clone(draft[field.key]);
  const data = await write(() => setConfig(values));
  if (!isOk(data)) {
    for (const [key, message] of Object.entries(data?.errors ?? {})) errors[key] = String(message);
    toast(data?.errors ? t("settings_save_partial") : t("qvq.rules.save_failed"), "er");
    return;
  }
  for (const field of changed) initial[field.key] = clone(draft[field.key]);
  applySaved(values);
  toast(t("settings_saved"), "ok");
  emit("saved", values);
}

onMounted(() => {
  void read(() => loadConfig());
});

defineExpose({
  dirtyCount: computed(() => dirty.value.length),
  reset: resetAll,
});
</script>

<template>
  <div class="rules" :class="{ 'is-flat': flat }">
    <div v-if="loading && !fields.length" class="rules-skeleton">
      <div v-for="n in 5" :key="n" class="skeleton skeleton-block" />
    </div>
    <EpEmpty v-else-if="!grouped.length" :desc="$t('settings_no_match')" />

    <section v-for="section in grouped" :key="section.id" :class="flat ? 'rule-section' : 'card'">
      <button
        v-if="section.labelKey"
        type="button"
        class="section-toggle"
        :class="flat ? 'rule-section-head' : 'card-header'"
        :aria-expanded="isOpen(section.id)"
        @click="toggleSection(section.id)"
      >
        <span class="card-title">{{ $t(section.labelKey) }}</span>
        <span class="muted num">{{ section.fields.length }}</span>
        <Icon :name="isOpen(section.id) ? 'chevron-down' : 'chevron-right'" :size="14" class="muted" />
      </button>
      <div
        v-if="isOpen(section.id)"
        class="rule-list"
        :class="[flat ? 'rule-section-body' : 'card-body', { 'is-single': section.fields.length === 1 }]"
      >
        <RuleField
          v-for="field in section.fields"
          :key="field.key"
          :field="field"
          :model-value="draft[field.key]"
          :error="errors[field.key]"
          :dirty="isDirty(field)"
          :show-key="showKeys"
          @update:model-value="(value) => (draft[field.key] = value)"
          @revert="resetField(field)"
        />
      </div>
    </section>

    <div v-if="dirty.length" class="rule-bar card">
      <span class="num">{{ dirty.length }} {{ $t("settings_unsaved_items") }}</span>
      <span class="spacer" />
      <button type="button" class="btn btn-secondary" :disabled="busy" @click="resetAll">
        {{ $t("settings_reset") }}
      </button>
      <button type="button" class="btn btn-primary" :disabled="busy || invalid" @click="save">
        <span v-if="busy" class="spinner" />
        {{ $t("save") }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.rules {
  display: flex;
  flex-direction: column;
  gap: 14px;
  container-type: inline-size;
}

.rules-skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rule-section {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rule-section + .rule-section {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--bd);
}

.rule-section-head {
  width: 100%;
  padding: 4px 0;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.rule-section-head .card-title {
  flex: 1;
}

.rule-section-body {
  padding: 0;
}

.rules.is-flat .rule-bar {
  border-radius: var(--radius-md);
  box-shadow: none;
}

.section-toggle {
  width: 100%;
  border: none;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.section-toggle .card-title {
  flex: 1;
}

.section-toggle:hover {
  color: var(--tx-p);
}

.rule-list > :deep(.rule + .rule) {
  margin-top: 0;
}

.rule-list > :deep(.rule:first-child) {
  padding-top: 0;
}

.rule-list > :deep(.rule:last-child) {
  padding-bottom: 0;
}

.rule-bar {
  position: sticky;
  bottom: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  font-size: 13px;
  box-shadow: var(--shadow-hover);
  animation: barIn 0.18s var(--ease-smooth) both;
}

.rule-bar > span:first-child {
  font-weight: 600;
  color: var(--tx-p);
}

@container (min-width: 980px) {
  .rule-list {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    column-gap: 32px;
  }

  .rule-list > :deep(.rule) {
    padding: 12px 0;
    border-bottom: 1px solid var(--bd);
  }

  .rule-list > :deep(.rule + .rule) {
    border-top: none;
  }

  .rule-list > :deep(.rule.is-wide),
  .rule-list.is-single > :deep(.rule) {
    grid-column: 1 / -1;
  }

  .rule-list > :deep(.rule-control) {
    width: 210px;
  }
}

@container (max-width: 620px) {
  .rule-list > :deep(.rule) {
    flex-direction: column;
    gap: 10px;
  }

  .rule-list > :deep(.rule .rule-control) {
    width: 100%;
  }

  .rule-list > :deep(.rule-map-row) {
    grid-template-columns: minmax(0, 1fr);
  }
}

@keyframes barIn {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
}
</style>
