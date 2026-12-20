<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, ref, watch } from "vue";

import { getTools, refreshTools, type ToolInfo } from "@/api/agent";
import { setConfig, translateItems } from "@/api/config";
import { useLoader } from "@/app/loader";
import { lang } from "@/i18n";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import Icon from "@/ui/Icon.vue";

const { loading, busy, read, write } = useLoader();

const tools = ref<ToolInfo[]>([]);
const disabled = ref<string[]>([]);
const riskLabel = ref("");
const origin = ref("");
const query = ref("");
const selected = ref<ToolInfo | null>(null);
const translations = ref<Record<string, string>>({});

const keyword = computed(() => query.value.trim().toLowerCase());

const origins = computed(() => {
  const seen = new Map<string, string>();
  for (const tool of tools.value) seen.set(tool.origin, tool.origin_label || tool.origin);
  return [...seen.entries()].map(([value, label]) => ({ value, label }));
});

const shown = computed(() =>
  tools.value.filter((tool) => {
    if (origin.value && tool.origin !== origin.value) return false;
    if (!keyword.value) return true;
    return [tool.name, tool.label, tool.description].some((text) =>
      (text ?? "").toLowerCase().includes(keyword.value),
    );
  }),
);

/** 命中禁用名单的通配项；精确命中返回工具名 */
function wildcardOf(tool: ToolInfo): string {
  return disabled.value.find((entry) => entry === tool.name || tool.name.startsWith(entry)) ?? "";
}

function isDisabled(tool: ToolInfo): boolean {
  return Boolean(wildcardOf(tool));
}

function exactDisabled(tool: ToolInfo): boolean {
  return disabled.value.includes(tool.name);
}

async function toggle(tool: ToolInfo, enabled: boolean): Promise<void> {
  const next = disabled.value.filter((entry) => entry !== tool.name);
  if (!enabled) next.push(tool.name);
  const data = await write(() => setConfig({ disabled_tools: next }));
  if (!isOk(data) || data.errors) {
    toast(String(data?.error ?? Object.values(data?.errors ?? {})[0] ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  disabled.value = next;
}

async function refresh(): Promise<void> {
  const data = await write(() => refreshTools());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

function paramsText(tool: ToolInfo): string {
  const schema = tool.parameters ?? {};
  return Object.keys(schema).length ? JSON.stringify(schema, null, 2) : t("tools_no_params");
}

async function translateAll(): Promise<void> {
  if (lang.value === "en" || !tools.value.length) {
    translations.value = {};
    return;
  }
  const items: { id: string; text: string }[] = [];
  for (const tool of tools.value) {
    if (tool.label) items.push({ id: `${tool.name}|label`, text: tool.label });
    if (tool.description) items.push({ id: `${tool.name}|desc`, text: tool.description });
  }
  if (!items.length) return;
  try {
    const data = await translateItems(lang.value, items);
    if (isOk(data)) translations.value = data.translations ?? {};
  } catch {
    translations.value = {};
  }
}

function labelOf(tool: ToolInfo): string {
  return translations.value[`${tool.name}|label`] || tool.label;
}

function descOf(tool: ToolInfo): string {
  return translations.value[`${tool.name}|desc`] || tool.description;
}

async function load(): Promise<void> {
  const data = await read(() => getTools());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  tools.value = data.tools ?? [];
  disabled.value = data.disabled ?? [];
  riskLabel.value = data.risk ?? "";
  void translateAll();
}

watch(lang, () => {
  void translateAll();
});

onMounted(load);
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(shown.length)) }}</span>
      <div class="view-toggle">
        <button type="button" class="view-btn" :class="{ active: !origin }" @click="origin = ''">
          {{ $t("inbox_filter_all") }}
        </button>
        <button
          v-for="item in origins"
          :key="item.value"
          type="button"
          class="view-btn"
          :class="{ active: origin === item.value }"
          @click="origin = item.value"
        >
          {{ item.label }}
        </button>
      </div>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('tools_filter')" />
      </div>
      
      <div class="toolbar-end">
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button type="button" class="menu-item" :disabled="busy" @click="refresh">{{ $t("tools_refresh") }}</button>
        <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
      </EpMenu>
      </div>
    </div>

    <div v-if="loading && !tools.length" class="row-list">
      <div v-for="n in 6" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="shown.length" class="row-list">
      <div v-for="tool in shown" :key="tool.name" class="row-card is-clickable" role="button" tabindex="0" @click="selected = tool" @keydown.enter="selected = tool">
        <div class="row-main">
          <div class="row-title truncate" :title="tool.label">{{ labelOf(tool) }}</div>
          <div v-if="tool.label !== tool.name" class="row-sub mono truncate">{{ tool.name }}</div>
          <div class="row-sub truncate" :title="tool.description">{{ descOf(tool) }}</div>
        </div>
        <span class="row-meta">{{ tool.origin_label }}</span>
        <span v-if="tool.danger" class="row-meta text-er">{{ riskLabel }}</span>
        <span v-else class="row-meta mono">{{ tool.access }}</span>
        <div class="row-actions" @click.stop>
          <EpSwitch
            :model-value="!isDisabled(tool)"
            :disabled="busy || (isDisabled(tool) && !exactDisabled(tool))"
            :label="tool.name"
            @update:model-value="(value: boolean) => toggle(tool, value)"
          />
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t(keyword ? 'no_matches' : 'tools_empty')" /></div>

    <EpDrawer :open="Boolean(selected)" :title="selected ? labelOf(selected) : ''" width="520px" @close="selected = null">
      <template v-if="selected">
        <div class="facts">
          <div><span class="muted">{{ $t("skills_name") }}</span><code class="mono">{{ selected.name }}</code></div>
          <div><span class="muted">{{ $t("skills_source") }}</span><span>{{ selected.origin_label }}</span></div>
          <div><span class="muted">{{ $t("tools_access") }}</span><span class="mono">{{ selected.access }}</span></div>
          <div>
            <span class="muted">{{ riskLabel }}</span>
            <span :class="selected.danger ? 'text-er' : 'muted'">{{ selected.danger ? riskLabel : "—" }}</span>
          </div>
        </div>
        <div class="tool-desc-text">{{ descOf(selected) }}</div>
        <div class="field">
          <label class="field-label">JSON Schema</label>
          <pre class="params mono">{{ paramsText(selected) }}</pre>
        </div>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
.facts {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 14px;
  font-size: 13px;
}

.facts > div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.tool-desc-text {
  margin-bottom: 14px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--tx-s);
}

.params {
  max-height: 320px;
  margin: 0;
  padding: 14px 16px;
  overflow: auto;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
</style>
