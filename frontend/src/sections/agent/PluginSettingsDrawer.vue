<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, reactive, ref, watch } from "vue";

import {
  savePluginSettings,
  type ConfigField,
  type PluginFieldMeta,
  type PluginModuleSettings,
} from "@/api/config";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpSelect from "@/ui/EpSelect.vue";
import RuleField from "@/sections/settings/RuleField.vue";

const props = defineProps<{ open: boolean; modules: PluginModuleSettings[]; initial?: string }>();
const emit = defineEmits<{ close: []; saved: [] }>();

const { busy, write } = useLoader();

const activeId = ref("");
const draft = reactive<Record<string, unknown>>({});
const initialValues = reactive<Record<string, unknown>>({});
const errors = reactive<Record<string, string>>({});

const moduleOptions = computed(() =>
  props.modules.map((item) => ({ value: item.module, label: item.title || item.module })),
);

const active = computed(() => props.modules.find((item) => item.module === activeId.value));

const drawerTitle = computed(() => active.value?.title || active.value?.module || t("plugin_settings_title"));

function clone<T>(value: T): T {
  return value && typeof value === "object" ? (JSON.parse(JSON.stringify(value)) as T) : value;
}

function widgetOf(meta: PluginFieldMeta): ConfigField["widget"] {
  if (meta.widget) return meta.widget as ConfigField["widget"];
  const type = String(meta.type || "string");
  if (type === "integer" || type === "number") return "number";
  if (type === "boolean") return "switch";
  if (type === "array" || type === "object") return "json";
  return "text";
}

function toField(key: string, meta: PluginFieldMeta, values: Record<string, unknown>): ConfigField {
  return {
    key,
    value: key in values ? values[key] : meta.default ?? null,
    description: String(meta.description ?? ""),
    group: String(meta.group ?? ""),
    order: Number(meta.order ?? 0),
    widget: widgetOf(meta),
    options: meta.options ?? null,
    type: String(meta.type || "string"),
    min: meta.min ?? null,
    max: meta.max ?? null,
    step: meta.step ?? null,
    placeholder: meta.placeholder ?? null,
    secret: Boolean(meta.secret),
    dangerous: false,
    items: null,
    choices: null,
  };
}

const fields = computed<ConfigField[]>(() => {
  const item = active.value;
  if (!item) return [];
  const entries = Object.entries(item.schema.fields ?? {}).map(([key, meta]) =>
    toField(key, meta, item.values ?? {}),
  );
  return entries.sort((a, b) => a.order - b.order || a.key.localeCompare(b.key));
});

const groups = computed(() => {
  const item = active.value;
  if (!item) return [] as { id: string; label: string; fields: ConfigField[] }[];
  const order = item.schema.groups ?? [];
  const labels: Record<string, string> = {
    ...(item.schema.meta?.group_labels ?? {}),
    ...(item.schema.group_labels ?? {}),
  };
  const ids = [...order, ...fields.value.map((field) => field.group).filter((id) => id && !order.includes(id))];
  const unique = [...new Set(ids)];
  if (!unique.length) unique.push("");
  return unique
    .map((id) => ({
      id,
      label: labels[id] || id || t("group_other"),
      fields: fields.value.filter((field) => field.group === id),
    }))
    .filter((group) => group.fields.length);
});

const dirtyKeys = computed(() =>
  fields.value
    .filter((field) => JSON.stringify(draft[field.key]) !== JSON.stringify(initialValues[field.key]))
    .map((field) => field.key),
);

const invalid = computed(() =>
  fields.value.some(
    (field) => draft[field.key] === "" || (field.widget === "json" && typeof draft[field.key] === "string"),
  ),
);

function seed(item: PluginModuleSettings | undefined): void {
  for (const key of Object.keys(draft)) delete draft[key];
  for (const key of Object.keys(initialValues)) delete initialValues[key];
  for (const key of Object.keys(errors)) delete errors[key];
  if (!item) return;
  for (const field of fields.value) {
    const value = clone(field.value);
    draft[field.key] = value;
    initialValues[field.key] = clone(field.value);
  }
}

function revert(field: ConfigField): void {
  draft[field.key] = clone(initialValues[field.key]);
  delete errors[field.key];
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    activeId.value = props.initial || props.modules[0]?.module || "";
    seed(active.value);
  },
  { immediate: true },
);

watch(activeId, () => {
  seed(active.value);
});

watch(
  () => props.modules,
  () => {
    if (props.open && active.value) seed(active.value);
  },
);

async function save(): Promise<void> {
  const item = active.value;
  if (!item || !dirtyKeys.value.length || invalid.value) return;
  const values: Record<string, unknown> = {};
  for (const key of dirtyKeys.value) values[key] = draft[key];
  const data = await write(() => savePluginSettings(item.module, values));
  if (!data) return;
  if (!isOk(data) || !data.ok) {
    for (const key of Object.keys(errors)) delete errors[key];
    for (const [key, message] of Object.entries(data.errors ?? {})) errors[key] = String(message);
    const first = Object.values(data.errors ?? {})[0];
    toast(String(first ?? data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  emit("saved");
  seed(item);
}
</script>

<template>
  <EpDrawer :open="open" :title="drawerTitle" width="600px" @close="emit('close')">
    <div class="plugin-form">
      <EpSelect v-if="modules.length > 1" v-model="activeId" :options="moduleOptions" searchable />
      <div v-if="!modules.length">
        <EpEmpty :desc="$t('plugin_settings_empty')" />
      </div>
      <template v-else>
        <div v-if="active" class="plugin-module-id mono muted">{{ active.module }}</div>
        <section v-for="group in groups" :key="group.id" class="plugin-group">
          <div class="plugin-group-title">{{ group.label }}</div>
          <RuleField
            v-for="field in group.fields"
            :key="field.key"
            :field="field"
            :model-value="draft[field.key]"
            :error="errors[field.key]"
            :dirty="dirtyKeys.includes(field.key)"
            @update:model-value="(value: unknown) => (draft[field.key] = value)"
            @revert="revert(field)"
          />
        </section>
      </template>
    </div>

    <template #footer>
      <button type="button" class="btn btn-secondary" @click="emit('close')">{{ $t("cancel") }}</button>
      <button
        type="button"
        class="btn btn-primary"
        :disabled="busy || !dirtyKeys.length || invalid"
        @click="save"
      >
        <span v-if="busy" class="spinner" />
        {{ $t("save") }}
      </button>
    </template>
  </EpDrawer>
</template>

<style scoped>
.plugin-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.plugin-module-id {
  margin-top: -6px;
  font-size: 12px;
}

.plugin-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.plugin-group-title {
  font-size: 13px;
  font-weight: 600;
}
</style>
