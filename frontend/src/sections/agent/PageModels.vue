<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import { API_BASE, clearPageCache } from "@/api/client";
import { setConfig } from "@/api/config";
import {
  deleteProvider,
  enrichModels,
  getBreakers,
  getModels,
  resetBreaker,
  saveChain,
  saveProvider,
  testModel,
  toggleProvider,
  type Breaker,
  type ChainEntry,
  type PoolEntry,
  type PoolModel,
  type Provider,
  type ProviderPreset,
} from "@/api/models";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpModal from "@/ui/EpModal.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpSelect from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import { openSettings } from "@/sections/settings/drawer";
import { copyText } from "@/utils/copy";
import { fmtCost, fmtTokens } from "@/utils/format";
import ModelDrawer from "./ModelDrawer.vue";
import ProviderDrawer from "./ProviderDrawer.vue";

type Tab = "providers" | "chain";
type TestState = {
  status: "ok" | "er";
  text: string;
  ms?: number;
  maxMs?: number;
  at?: number;
  history?: number[];
  requested?: string;
  actual?: string;
  concurrency?: number;
  succeeded?: number;
  failed?: number;
  transferred?: boolean | number;
  models?: Record<string, number>;
  errors?: string[];
};

const TEST_STORE_KEY = "qvq_model_tests";

function readTests(): Record<string, TestState> {
  try {
    const data = JSON.parse(localStorage.getItem(TEST_STORE_KEY) ?? "{}");
    return data && typeof data === "object" ? (data as Record<string, TestState>) : {};
  } catch {
    return {};
  }
}

/** 列表里用标签展示的能力位 */
const CAP_CHIPS: { key: string; label: string }[] = [
  { key: "tool_call", label: "model_cap_tools" },
  { key: "reasoning", label: "model_cap_reason" },
  { key: "vision", label: "model_cap_vision" },
];

const { loading, busy, read, write } = useLoader();

const providers = ref<Provider[]>([]);
const chain = ref<ChainEntry[]>([]);
const pool = ref<PoolEntry[]>([]);
const presets = ref<ProviderPreset[]>([]);
const defaultModel = ref("");
const breakers = ref<Breaker[]>([]);

const tab = ref<Tab>("providers");
const currentId = ref("");
const tests = ref<Record<string, TestState>>(readTests());
const testing = ref<Record<string, boolean>>({});
const testControllers = new Map<string, AbortController>();
const dragIndex = ref(-1);

const providerOpen = ref(false);
const editingProvider = ref<Provider | null>(null);
const modelOpen = ref(false);
const modelProvider = ref<Provider | null>(null);
const editingModel = ref<PoolModel | null>(null);
/** 图标加载失败的提供商 id，之后改用首字母 */
const brokenLogos = ref<Record<string, boolean>>({});
const testDetail = ref<{ id: string; text: string } | null>(null);
const detailState = computed(() =>
  testDetail.value ? tests.value[testDetail.value.id] : undefined,
);
const detailHistory = computed(() => {
  const id = testDetail.value?.id;
  return id ? (tests.value[id]?.history ?? []) : [];
});
const detailModels = computed(() =>
  Object.entries(detailState.value?.models ?? {}).sort((a, b) => b[1] - a[1]),
);
const detailAverage = computed(() => {
  if (!detailHistory.value.length) return 0;
  return Math.round(detailHistory.value.reduce((sum, value) => sum + value, 0) / detailHistory.value.length);
});

/** 提供商图标对应的站点：预设里登记的域名，否则取 Base URL 的主机名并去掉 api. 前缀 */
function logoDomain(provider: Provider): string {
  const preset = presets.value.find((item) => item.id === provider.id);
  if (preset?.domain) return preset.domain;
  const host = /^https?:\/\/([^/:]+)/.exec(provider.base_url)?.[1];
  return host ? host.replace(/^api\./, "") : "";
}

function logoSrc(provider: Provider): string {
  // 演示站（mock.js）没有 logo 后端，直接用文字头像，避免请求 404
  if ((globalThis as { __QVQ_MOCK__?: boolean }).__QVQ_MOCK__ || brokenLogos.value[provider.id]) return "";
  const domain = logoDomain(provider);
  return domain ? `${API_BASE}/api/qvq/logo?domain=${encodeURIComponent(domain)}` : "";
}

const current = computed(
  () => providers.value.find((item) => item.id === currentId.value) ?? providers.value[0] ?? null,
);

const poolOptions = computed(() => pool.value.map((item) => ({ value: item.id, label: item.id })));

/** 调用链每一项的完整 id */
const chainIds = computed(() => chain.value.map((item) => `${item.provider}:${item.model.id}`));

/** 链首模型没有声明工具调用时提示 */
const topLacksTools = computed(() => {
  const top = pool.value.find((item) => item.id === chainIds.value[0]);
  return Boolean(top) && top?.capabilities.tool_call !== true;
});

const entryId = (providerId: string, modelId: string): string => `${providerId}:${modelId}`;

function rankOf(providerId: string, modelId: string): number {
  return chainIds.value.indexOf(entryId(providerId, modelId)) + 1;
}

/** 能力位：顶层取值优先，其次 capabilities 里的同名键 */
function capsOf(model: PoolModel): string[] {
  return CAP_CHIPS.filter((cap) => Boolean(model[cap.key] ?? model.capabilities?.[cap.key])).map((cap) =>
    t(cap.label),
  );
}

function priceOf(model: PoolModel): string {
  const cost = model.cost;
  if (!cost?.input && !cost?.output) return "-";
  return `${fmtCost((cost.input ?? 0) / 1e6)}/${fmtCost((cost.output ?? 0) / 1e6)}`;
}

function breakerOf(id: string): Breaker | undefined {
  return breakers.value.find((item) => item.model === id);
}

function breakerText(item: Breaker): string {
  return `${t("health_cooldown")} · ${t("qvq.models.fails").replace("{n}", String(item.fails))} · ${t("qvq.models.cooldown_left").replace("{s}", String(item.cooldown_left))}`;
}

function breakerTextOf(id: string): string {
  const item = breakerOf(id);
  return item ? breakerText(item) : "";
}

async function load(): Promise<void> {
  const data = await read(() => getModels());
  if (!isOk(data)) {
    toast(String(data?.error ?? ""), "er");
    return;
  }
  providers.value = data.providers ?? [];
  chain.value = data.chain ?? [];
  pool.value = data.models ?? [];
  presets.value = data.presets ?? [];
  defaultModel.value = data.default ?? "";
  const state = await getBreakers();
  breakers.value = state.breakers ?? [];
}

async function setDefault(value: string): Promise<void> {
  const data = await write(() => setConfig({ default_model: value }));
  if (!data?.ok) {
    toast(t("qvq.rules.save_failed"), "er");
    return;
  }
  clearPageCache("config");
  defaultModel.value = value;
  toast(t("models_default_set"), "ok");
}

/** 提供商的模型列表整体回写：不在列表里的模型会被移除 */
async function saveModels(provider: Provider, models: PoolModel[]): Promise<void> {
  const data = await write(() => saveProvider({ id: provider.id, models }));
  if (!data?.ok) {
    toast(String(data?.error ?? t("qvq.rules.save_failed")), "er");
    return;
  }
  await load();
}

function onToggleModel(provider: Provider, model: PoolModel, enabled: boolean): void {
  void saveModels(
    provider,
    provider.models.map((item) => (item.id === model.id ? { ...item, enabled } : item)),
  );
}

async function onRemoveModel(provider: Provider, model: PoolModel): Promise<void> {
  if (!(await confirm(t("model_delete_confirm")))) return;
  await saveModels(
    provider,
    provider.models.filter((item) => item.id !== model.id),
  );
}

async function onToggleProvider(provider: Provider, enabled: boolean): Promise<void> {
  const data = await write(() => toggleProvider(provider.id, enabled));
  if (!data?.ok) toast(String(data?.error ?? ""), "er");
  await load();
}

async function onRemoveProvider(provider: Provider): Promise<void> {
  if (!(await confirm(t("prov_delete_confirm")))) return;
  const data = await write(() => deleteProvider(provider.id));
  if (!data?.ok) {
    toast(String(data?.error ?? ""), "er");
    return;
  }
  if (currentId.value === provider.id) currentId.value = "";
  await load();
}

function showTestDetail(id: string): void {
  const state = tests.value[id];
  if (state) testDetail.value = { id, text: state.text };
}

function copyTestDetail(): void {
  if (!testDetail.value) return;
  copyText(testDetail.value.text, (ok) => toast(t(ok ? "audit_copied" : "copy"), ok ? "ok" : "er"));
}

function isTesting(id: string): boolean {
  return Boolean(testing.value[id]);
}

function persistTests(): void {
  try {
    localStorage.setItem(TEST_STORE_KEY, JSON.stringify(tests.value));
  } catch {
    return;
  }
}

async function onTest(id: string, concurrency = 1): Promise<void> {
  if (testing.value[id]) {
    testControllers.get(id)?.abort();
    return;
  }
  const controller = new AbortController();
  testControllers.set(id, controller);
  testing.value[id] = true;
  const data = await testModel(id, controller.signal, concurrency);
  testControllers.delete(id);
  testing.value[id] = false;
  if (data.__aborted) return;
  const history = [...(tests.value[id]?.history ?? [])];
  const now = Math.floor(Date.now() / 1000);
  if (concurrency > 1) {
    const succeeded = Number(data.succeeded ?? 0);
    const transferred = Number(data.transferred ?? 0);
    const avg = Number(data.avg_ms ?? data.ms ?? 0);
    if (avg) history.push(avg);
    tests.value[id] = {
      status: data.ok ? "ok" : "er",
      text: data.ok
        ? `${succeeded}/${data.concurrency ?? concurrency} · ${transferred ? t("model_test_transferred_n").replace("{n}", String(transferred)) : t("model_test_ok")}`
        : String(data.errors?.[0] ?? data.error ?? t("model_test_fail")),
      ms: avg,
      maxMs: Number(data.max_ms ?? avg ?? 0),
      at: now,
      history: history.slice(-12),
      requested: id,
      actual: "",
      concurrency: data.concurrency ?? concurrency,
      succeeded,
      failed: Number(data.failed ?? 0),
      transferred,
      models: data.models ?? {},
      errors: data.errors ?? [],
    };
  } else if (data?.ok) {
    const ms = Number(data.ms) || 0;
    if (ms) history.push(ms);
    const actual = String(data.model ?? id);
    const moved = Boolean(data.transferred);
    tests.value[id] = {
      status: "ok",
      text: moved
        ? `${t("model_test_moved")} · ${actual}`
        : `${t("model_test_ok")} · ${data.ms}ms`,
      ms,
      at: now,
      history: history.slice(-12),
      requested: id,
      actual,
      transferred: moved,
    };
  } else {
    tests.value[id] = {
      status: "er",
      text: String(data?.error ?? t("model_test_fail")),
      at: now,
      history: history.slice(-12),
      requested: id,
      actual: "",
    };
  }
  persistTests();
}

function runConcurrent(id: string): void {
  testDetail.value = null;
  void onTest(id, 3);
}

onBeforeUnmount(() => {
  for (const controller of testControllers.values()) controller.abort();
});

async function onEnrich(): Promise<void> {
  const data = await write(() => enrichModels());
  if (!data?.ok) {
    toast(String(data?.error ?? ""), "er");
    return;
  }
  toast(t("model_refresh_done").replace("{n}", String(data.updated ?? 0)), "ok");
  await load();
}

function moveChain(from: number, to: number): void {
  const list = chain.value;
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return;
  const next = [...list];
  const [item] = next.splice(from, 1);
  if (!item) return;
  next.splice(to, 0, item);
  chain.value = next;
  void persistChain(next);
}

async function persistChain(next: ChainEntry[]): Promise<void> {
  const data = await write(() =>
    saveChain(next.map((item) => ({ provider: item.provider, model: item.model.id }))),
  );
  if (!data?.ok) {
    toast(String(data?.error ?? ""), "er");
  } else {
    toast(t("orch_chain_saved"), "ok");
  }
  await load();
}

async function onResetBreaker(id: string): Promise<void> {
  const data = await write(() => resetBreaker(id));
  if (!data?.ok) {
    toast(String(data?.error ?? ""), "er");
    return;
  }
  toast(t("breakers_reset_done"), "ok");
  const state = await getBreakers();
  breakers.value = state.breakers ?? [];
}

function openProvider(provider: Provider | null): void {
  editingProvider.value = provider;
  providerOpen.value = true;
}

function openModel(provider: Provider, model: PoolModel | null): void {
  modelProvider.value = provider;
  editingModel.value = model;
  modelOpen.value = true;
}

function onModelSave(model: PoolModel): void {
  modelOpen.value = false;
  const provider = modelProvider.value;
  if (!provider) return;
  const exists = provider.models.some((item) => item.id === model.id);
  void saveModels(provider, exists ? provider.models.map((item) => (item.id === model.id ? model : item)) : [...provider.models, model]);
}

onMounted(load);
</script>

<template>
  <div class="models">
    <div class="card">
      <div class="card-header models-head">
        <div class="models-default">
          <span class="muted">{{ $t("models_default") }}</span>
          <EpSelect
            :model-value="defaultModel"
            :options="poolOptions"
            searchable
            clearable
            :placeholder="$t('model_auto')"
            @update:model-value="setDefault"
          />
        </div>
        <span class="spacer" />
        <div class="view-toggle">
          <button
            type="button"
            class="view-btn"
            :class="{ active: tab === 'providers' }"
            @click="tab = 'providers'"
          >
            {{ $t("qvq.models.tab.providers") }}
          </button>
          <button type="button" class="view-btn" :class="{ active: tab === 'chain' }" @click="tab = 'chain'">
            {{ $t("qvq.models.tab.chain") }}
          </button>
        </div>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button type="button" class="menu-item" :disabled="busy" @click="onEnrich">
            {{ $t("model_refresh") }}
          </button>
          <button
            type="button"
            class="menu-item"
            @click="openSettings(['model'], $t('qvq.rules.related'))"
          >
            {{ $t("qvq.rules.related") }}
          </button>
        </EpMenu>
        <button type="button" class="btn btn-sm btn-primary" @click="openProvider(null)">
          {{ $t("prov_add") }}
        </button>
      </div>
    </div>

    <div v-if="tab === 'providers'" class="models-body">
      <aside class="card models-side">
        <div v-for="n in 3" v-if="loading && !providers.length" :key="n" class="skeleton skeleton-block" />
        <button
          v-for="provider in providers"
          :key="provider.id"
          type="button"
          class="prov-row"
          :class="{ active: current?.id === provider.id }"
          @click="currentId = provider.id"
        >
          <img
            v-if="logoSrc(provider)"
            class="prov-logo"
            :src="logoSrc(provider)"
            alt=""
            loading="lazy"
            decoding="async"
            @error="brokenLogos[provider.id] = true"
          />
          <span v-else class="prov-logo prov-logo-text">{{ (provider.name || provider.id).slice(0, 1) }}</span>
          <div class="prov-row-main">
            <div class="prov-row-title truncate">
              {{ provider.name || provider.id }}
              <span v-if="!provider.enabled" class="text-wr">{{ $t("prov_off") }}</span>
            </div>
            <div class="prov-row-sub truncate">{{ provider.base_url }}</div>
            <div class="prov-row-meta muted num">
              {{ provider.models.length }} {{ $t("prov_models") }} ·
              {{ provider.api_key_masked || $t("prov_key_empty") }}
            </div>
          </div>
        </button>
        <EpEmpty v-if="!loading && !providers.length" :desc="$t('prov_none')" />
      </aside>

      <section class="card models-main">
        <template v-if="current">
          <div class="card-header">
            <div class="models-title">
              <img
                v-if="logoSrc(current)"
                class="prov-logo"
                :src="logoSrc(current)"
                alt=""
                decoding="async"
                @error="brokenLogos[current.id] = true"
              />
              <span v-else class="prov-logo prov-logo-text">{{ (current.name || current.id).slice(0, 1) }}</span>
              <div class="models-title-text">
              <div class="models-name truncate">{{ current.name || current.id }}</div>
              <code class="models-url truncate">{{ current.base_url }}</code>
              </div>
            </div>
            <span class="spacer" />
            <EpSwitch
              :model-value="current.enabled"
              :label="$t('on')"
              :disabled="busy"
              @update:model-value="(value) => current && onToggleProvider(current, value)"
            />
            <EpMenu>
              <template #trigger="{ toggle }">
                <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                  <Icon name="more" :size="16" />
                </button>
              </template>
              <button type="button" class="menu-item" @click="openProvider(current)">
                {{ $t("prov_edit") }}
              </button>
              <button type="button" class="menu-item" @click="openModel(current, null)">
                {{ $t("prov_add_model") }}
              </button>
              <div class="menu-sep" />
              <button type="button" class="menu-item is-danger" @click="onRemoveProvider(current)">
                {{ $t("prov_delete") }}
              </button>
            </EpMenu>
          </div>

          <div v-if="current.models.length" class="row-list models-list">
            <div v-for="model in current.models" :key="model.id" class="row-card model-row">
              <div class="row-main">
                <div class="row-title model-title">
                  <code class="model-id truncate">{{ model.id }}</code>
                  <span v-if="defaultModel === entryId(current.id, model.id)" class="chip model-default">
                    {{ $t("prov_default_badge") }}
                  </span>
                </div>
                <div v-if="model.notes" class="row-sub truncate">{{ model.notes }}</div>
                <div class="row-sub num">
                  {{ model.context_length ? fmtTokens(model.context_length) : "-" }}
                  · {{ model.max_output_tokens ? fmtTokens(model.max_output_tokens) : "-" }}
                  · {{ priceOf(model) }}
                  <template v-if="capsOf(model).length"> · {{ capsOf(model).join(" · ") }}</template>
                  <template v-if="model.max_concurrency">
                    · {{ $t("model_max_conc") }} {{ model.max_concurrency }}
                  </template>
                  <template v-if="rankOf(current.id, model.id)"> · #{{ rankOf(current.id, model.id) }}</template>
                </div>
              </div>
              <div class="row-actions model-actions">
                <button
                  v-if="tests[entryId(current.id, model.id)]"
                  type="button"
                  class="model-test model-test-btn"
                  :class="{
                    'is-er': tests[entryId(current.id, model.id)]?.status === 'er',
                    'is-moved': tests[entryId(current.id, model.id)]?.transferred,
                  }"
                  :title="tests[entryId(current.id, model.id)]?.text"
                  @click="showTestDetail(entryId(current.id, model.id))"
                >
                  {{ tests[entryId(current.id, model.id)]?.status === "er" ? $t("model_test_fail") : tests[entryId(current.id, model.id)]?.text }}
                </button>
                <EpSwitch
                  :model-value="model.enabled !== false"
                  :label="model.id"
                  :disabled="busy"
                  @update:model-value="(value) => current && onToggleModel(current, model, value)"
                />
                <EpMenu>
                  <template #trigger="{ toggle }">
                    <button type="button" class="btn btn-icon btn-ghost btn-xs" :aria-label="$t('chat_more')" @click="toggle">
                      <Icon name="more" :size="14" />
                    </button>
                  </template>
                  <button
                    type="button"
                    class="menu-item"
                    @click="onTest(entryId(current.id, model.id))"
                  >
                    {{ isTesting(entryId(current.id, model.id)) ? $t("cancel") : $t("prov_test") }}
                  </button>
                  <button
                    type="button"
                    class="menu-item"
                    :disabled="isTesting(entryId(current.id, model.id))"
                    @click="onTest(entryId(current.id, model.id), 3)"
                  >
                    {{ $t("model_test_concurrent_n").replace("{n}", "3") }}
                  </button>
                  <button type="button" class="menu-item" @click="setDefault(entryId(current.id, model.id))">
                    {{ $t("prov_set_default") }}
                  </button>
                  <button type="button" class="menu-item" @click="openModel(current, model)">
                    {{ $t("model_manage") }}
                  </button>
                  <div class="menu-sep" />
                  <button type="button" class="menu-item is-danger" @click="onRemoveModel(current, model)">
                    {{ $t("del") }}
                  </button>
                </EpMenu>
              </div>
            </div>
          </div>
          <div v-else class="row-empty"><EpEmpty :desc="$t('model_none')" /></div>
        </template>
        <EpEmpty v-else-if="!loading" :desc="$t('models_empty')" />
      </section>
    </div>

    <div v-else class="card">
      <div class="card-header">
        <span class="card-title">{{ $t("orch_model_chain") }}</span>
        <span class="muted models-chain-hint">{{ $t("orch_chain_hint") }}</span>
      </div>
      <p v-if="topLacksTools" class="models-warn">{{ $t("orch_chain_top_no_tools") }}</p>
      <div class="card-body chain-list">
        <div
          v-for="(item, index) in chain"
          :key="entryId(item.provider, item.model.id)"
          class="chain-row"
          draggable="true"
          @dragstart="dragIndex = index"
          @dragover.prevent
          @drop="moveChain(dragIndex, index)"
        >
          <span class="chain-rank num">{{ index + 1 }}</span>
          <Icon name="list" :size="14" class="chain-grip" />
          <div class="chain-main">
            <div class="chain-title">
              <code class="model-id">{{ item.model.id }}</code>
              <span v-if="defaultModel === entryId(item.provider, item.model.id)" class="text-accent model-default">
                {{ $t("prov_default_badge") }}
              </span>
            </div>
            <div class="chain-sub muted truncate">{{ item.name }} · {{ item.base_url }}</div>
          </div>
          <span
            v-if="breakerTextOf(entryId(item.provider, item.model.id))"
            class="chip chip-wr chain-breaker"
            :title="$t('orch_cool_reset_tip')"
            @click="onResetBreaker(entryId(item.provider, item.model.id))"
          >
            {{ breakerTextOf(entryId(item.provider, item.model.id)) }}
          </span>
          <button
            v-if="tests[entryId(item.provider, item.model.id)]"
            type="button"
            class="model-test model-test-btn"
            :class="{
              'is-er': tests[entryId(item.provider, item.model.id)]?.status === 'er',
              'is-moved': tests[entryId(item.provider, item.model.id)]?.transferred,
            }"
            :title="tests[entryId(item.provider, item.model.id)]?.text"
            @click="showTestDetail(entryId(item.provider, item.model.id))"
          >
            {{ tests[entryId(item.provider, item.model.id)]?.status === "er" ? $t("model_test_fail") : tests[entryId(item.provider, item.model.id)]?.text }}
          </button>
          <button
            type="button"
            class="btn btn-icon btn-ghost btn-xs"
            :aria-label="$t('qvq.action.up')"
            :disabled="index === 0"
            @click="moveChain(index, index - 1)"
          >
            <Icon name="arrow-up" :size="13" />
          </button>
          <button
            type="button"
            class="btn btn-icon btn-ghost btn-xs"
            :aria-label="$t('qvq.action.down')"
            :disabled="index === chain.length - 1"
            @click="moveChain(index, index + 1)"
          >
            <Icon name="arrow-down" :size="13" />
          </button>
          <button
            type="button"
            class="btn btn-xs btn-ghost"
            @click="onTest(entryId(item.provider, item.model.id))"
          >
            {{ isTesting(entryId(item.provider, item.model.id)) ? $t("cancel") : $t("prov_test") }}
          </button>
        </div>
        <p v-if="!loading && !breakers.length" class="muted chain-note">{{ $t("qvq.models.no_breaker") }}</p>
      </div>
      <EpEmpty v-if="!loading && !chain.length" :desc="$t('models_empty')" />
    </div>

    <EpModal :open="Boolean(testDetail)" :title="$t('prov_test')" @close="testDetail = null">
      <pre class="test-error mono">{{ testDetail?.text }}</pre>
      <div v-if="detailState?.requested" class="test-summary">
        <div class="test-route">
          <span class="muted">{{ $t("model_test_requested") }}</span>
          <code>{{ detailState.requested }}</code>
          <span v-if="detailState.actual && detailState.actual !== detailState.requested" class="test-moved">
            → {{ detailState.actual }}
          </span>
        </div>
        <div v-if="(detailState.concurrency ?? 1) > 1" class="test-batch">
          {{
            $t("model_test_succeeded")
              .replace("{ok}", String(detailState.succeeded ?? 0))
              .replace("{n}", String(detailState.concurrency ?? 0))
          }}
          · {{
            $t("model_test_avg_max")
              .replace("{avg}", String(detailState.ms ?? 0))
              .replace("{max}", String(detailState.maxMs ?? detailState.ms ?? 0))
          }}
          <template v-if="detailState.transferred">
            · {{ $t("model_test_transferred_n").replace("{n}", String(detailState.transferred)) }}
          </template>
        </div>
        <div v-if="detailModels.length" class="test-history-values num">
          <span v-for="[name, count] in detailModels" :key="name" class="chip">{{ name }} × {{ count }}</span>
        </div>
        <div v-if="detailState.errors?.length" class="test-errors">
          <div class="muted">{{ $t("model_test_errors") }}</div>
          <pre v-for="(message, index) in detailState.errors" :key="index" class="test-error mono">{{ message }}</pre>
        </div>
      </div>
      <div v-if="detailHistory.length" class="test-history">
        <div class="muted test-history-head">
          {{ $t("model_test_history").replace("{n}", String(detailHistory.length)) }}
          · {{ $t("model_test_avg").replace("{ms}", String(detailAverage)) }}
        </div>
        <div class="test-history-values num">
          <span v-for="(ms, index) in detailHistory" :key="index" class="chip">{{ ms }}ms</span>
        </div>
      </div>
      <template #footer>
        <button
          v-if="testDetail"
          type="button"
          class="btn btn-secondary"
          @click="runConcurrent(testDetail.id)"
        >
          {{ $t("model_test_concurrent_n").replace("{n}", "3") }}
        </button>
        <button type="button" class="btn btn-secondary" @click="testDetail = null">{{ $t("qvq.action.close") }}</button>
        <button type="button" class="btn btn-primary" @click="copyTestDetail">{{ $t("audit_copy") }}</button>
      </template>
    </EpModal>

    <ProviderDrawer
      :open="providerOpen"
      :provider="editingProvider"
      :presets="presets"
      @close="providerOpen = false"
      @saved="providerOpen = false; load()"
    />
    <ModelDrawer
      :open="modelOpen"
      :provider="modelProvider"
      :model="editingModel"
      @close="modelOpen = false"
      @save="onModelSave"
    />
  </div>
</template>

<style scoped>
.models {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.models-head {
  flex-wrap: wrap;
  gap: 10px;
}

.models-default {
  display: flex;
  flex: 0 1 auto;
  flex-wrap: nowrap;
  align-items: center;
  gap: 10px;
  min-width: 0;
  font-size: 13px;
}

.models-default > span {
  flex-shrink: 0;
}

.models-default > :last-child {
  width: 240px;
  max-width: 100%;
}

.models-body {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.models-side {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 8px;
}

.prov-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 10px;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--tx-p);
  text-align: left;
  cursor: pointer;
  transition: background-color 0.15s var(--ease-smooth);
}

.prov-row:hover {
  background: var(--bg-s);
}

.prov-row.active {
  background: var(--accent-soft);
}

.prov-row-main {
  flex: 1;
  min-width: 0;
}

/* 提供商图标：站点 favicon，取不到时显示首字母 */
.prov-logo {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 34px;
  height: 34px;
  padding: 4px;
  border-radius: 10px;
  background: var(--bg-t);
  object-fit: contain;
}

.prov-row .prov-logo {
  margin-top: 2px;
  background: var(--bg-t);
}

.prov-logo-text {
  padding: 0;
  background: var(--accent-soft);
  color: var(--tx-p);
  font-size: 15px;
  font-weight: 600;
}

.prov-row-title {
  font-size: 14px;
  font-weight: 600;
}

.prov-row-sub,
.prov-row-meta {
  margin-top: 2px;
  font-size: 12px;
  color: var(--tx-t);
}

.models-main {
  min-width: 0;
}

.models-list {
  gap: 0;
  padding: 16px 0 0;
}

.models-list .row-card {
  padding: 12px 2px;
  border-radius: 0;
  border-bottom: 1px solid var(--bd);
  background: transparent;
  box-shadow: none;
}

.models-list .row-card:last-child {
  border-bottom: 0;
}

.models-list .row-card:hover {
  transform: none;
  box-shadow: none;
}

.models-title {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: 1;
  min-width: 0;
}

.models-title-text {
  min-width: 0;
}

.models-name {
  font-size: 15px;
  font-weight: 600;
}

.models-url {
  font-size: 12px;
  color: var(--tx-t);
}

/* 固定布局：列宽不随单元格内容（如测速结果）变化 */
.models-table {
  min-width: 760px;
  table-layout: fixed;
}

.models-table th:nth-child(1) {
  width: 24%;
}

.models-table th:nth-child(2) {
  width: 9%;
}

.models-table th:nth-child(3) {
  width: 11%;
}

.models-table th:nth-child(4) {
  width: 11%;
}

.models-table th:nth-child(5) {
  width: 11%;
}

.models-table th:nth-child(6) {
  width: 7%;
}

.models-table th:nth-child(7) {
  width: 9%;
}

.model-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.model-id {
  color: var(--tx-p);
  font-family: var(--font-mono);
  font-size: 13px;
}

.model-default {
  font-size: 12px;
  font-weight: 600;
}

.model-notes {
  max-width: 260px;
  margin-top: 2px;
  font-size: 12px;
  color: var(--tx-t);
}

.models-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
}

.model-test-btn {
  padding: 0;
  border: none;
  background: transparent;
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.test-summary {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}

.test-route {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 12px;
}

.test-route code {
  font-family: var(--font-mono);
  font-size: 12px;
}

.test-moved {
  color: var(--wr-c);
  font-weight: 600;
}

.test-batch {
  color: var(--tx-s);
  font-size: 12px;
}

.test-errors .test-error {
  max-height: 160px;
  margin-top: 4px;
}

.test-history {
  margin-top: 12px;
}

.test-history-head {
  font-size: 12px;
}

.test-history-values {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}

.test-error {
  max-height: 50vh;
  margin: 0;
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
  overflow: auto;
}

.model-actions {
  flex: 0 0 auto;
  min-width: 0;
}

.model-actions .model-test {
  flex: 0 1 180px;
  max-width: 180px;
}

.model-row {
  min-width: 0;
  overflow: hidden;
}

.chain-row {
  min-width: 0;
}

.model-test {
  min-width: 0;
  flex: 1;
  max-width: 100%;
  overflow: hidden;
  color: var(--ok-c);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.model-test.is-er {
  color: var(--er-c);
}

.model-test.is-moved {
  color: var(--wr-c);
}

.models-chain-hint {
  font-size: 12.5px;
}

.models-warn {
  margin: 0 20px;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--wr-bg);
  color: var(--wr-c);
  font-size: 13px;
}

.chain-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.chain-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  transition: background-color var(--dur-hover) var(--ease-smooth);
}

.chain-row:hover {
  background: var(--accent-soft);
}

.chain-rank {
  flex-shrink: 0;
  width: 22px;
  color: var(--accent);
  font-weight: 600;
  text-align: center;
}

.chain-grip {
  flex-shrink: 0;
  color: var(--tx-t);
  cursor: grab;
}

.chain-main {
  flex: 1;
  min-width: 0;
}

.chain-title {
  display: flex;
  align-items: center;
  gap: 8px;
}

.chain-sub {
  margin-top: 2px;
  font-size: 12px;
}

.chain-breaker {
  cursor: pointer;
}

.chain-note {
  margin: 0;
  font-size: 12.5px;
  text-align: center;
}

@media (max-width: 860px) {
  .models-body {
    grid-template-columns: minmax(0, 1fr);
  }

  .models-default {
    flex: 1 1 240px;
  }

  .models-default > :last-child {
    width: 200px;
  }
}

@media (max-width: 1240px) {
  .models-main > .card-header {
    flex-wrap: wrap;
  }

  .models-title {
    flex-basis: 100%;
  }

  .models-main > .card-header .spacer {
    display: none;
  }
}

@media (max-width: 1060px) {
  .models-body {
    grid-template-columns: minmax(0, 1fr);
  }

  .models-default {
    flex: 1 1 240px;
  }
}

@media (max-width: 720px) {
  .models-list {
    padding: 12px;
  }
}
</style>
