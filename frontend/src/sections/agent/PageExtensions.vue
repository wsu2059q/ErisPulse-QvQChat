<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, ref } from "vue";

import {
  approveExtension,
  disableExtension,
  enableExtension,
  getExtension,
  getRegistry,
  type Contribution,
  type ExtensionDetail,
  type ExtensionState,
  type ExtensionStatus,
  type RegistryPolicy,
} from "@/api/registry";
import {
  getOnboarding,
  getPluginSettings,
  setOnboarding,
  type OnboardingModule,
  type PluginModuleSettings,
} from "@/api/config";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import PluginSettingsDrawer from "./PluginSettingsDrawer.vue";
import { openSettings } from "@/sections/settings/drawer";
import { fmtDateTime } from "@/utils/format";

type Filter = "all" | "active" | "attention" | "disabled";

/** 归入「待处理」的状态 */
const ATTENTION: ExtensionState[] = ["pending_approval", "waiting_dependencies", "failed"];
const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "qvq.ext.filter.all" },
  { id: "active", label: "qvq.ext.state.active" },
  { id: "attention", label: "qvq.ext.filter.attention" },
  { id: "disabled", label: "qvq.ext.state.disabled" },
];
/** 详情里逐类列出的贡献 */
const CONTRIBUTION_KINDS = [
  "hooks",
  "prompts",
  "skills",
  "knowledge",
  "memories",
  "personas",
  "media",
  "providers",
] as const;
type ContributionKind = (typeof CONTRIBUTION_KINDS)[number];

const { loading, busy, read, write } = useLoader();

const extensions = ref<ExtensionStatus[]>([]);
const policy = ref<RegistryPolicy | null>(null);
const apiMajor = ref(0);
const pluginModules = ref<PluginModuleSettings[]>([]);
const onboarding = ref<OnboardingModule[]>([]);
const pluginOpen = ref(false);
const pluginInitial = ref("");
const filter = ref<Filter>("all");
const query = ref("");
const selected = ref("");
const detail = ref<ExtensionDetail | null>(null);

const keyword = computed(() => query.value.trim().toLowerCase());

const shown = computed(() =>
  extensions.value.filter((item) => {
    if (filter.value === "active" && item.state !== "active") return false;
    if (filter.value === "disabled" && item.state !== "disabled") return false;
    if (filter.value === "attention" && !ATTENTION.includes(item.state)) return false;
    if (!keyword.value) return true;
    return [item.id, item.name, item.description, item.module].some((text) =>
      (text ?? "").toLowerCase().includes(keyword.value),
    );
  }),
);

function countOf(state: ExtensionState): number {
  return extensions.value.filter((item) => item.state === state).length;
}

function filterCount(id: Filter): number {
  if (id === "all") return extensions.value.length;
  if (id === "active") return countOf("active");
  if (id === "disabled") return countOf("disabled");
  return ATTENTION.reduce((sum, state) => sum + countOf(state), 0);
}

function stateLabel(state: ExtensionState): string {
  return t(`qvq.ext.state.${state}`);
}

/** 状态文字的颜色：激活绿、失联红，其余为中性灰 */
function textOf(state: ExtensionState): string {
  if (state === "active") return "text-ok";
  if (state === "failed") return "text-er";
  return "muted";
}

function permLabel(name: string): string {
  return t(`qvq.permission.${name.replaceAll(".", "_")}`);
}

function permText(item: ExtensionStatus): string {
  const total = t("qvq.ext.perm_count").replace("{n}", String(item.permissions.length));
  return item.denied.length ? `${total} · ${t("qvq.ext.perm_denied_n").replace("{n}", String(item.denied.length))}` : total;
}

function kindLabel(item: ExtensionStatus): string {
  const kind = t(`qvq.ext.kind.${item.kind}`);
  return item.module ? `${kind} · ${item.module}` : kind;
}

/** 状态下面的一行说明 */
function detailOf(item: ExtensionStatus): string {
  if (item.state === "waiting_dependencies" && item.detail) {
    return t("qvq.ext.waiting_for").replace("{modules}", item.detail);
  }
  if (item.state === "pending_approval" && item.detail) {
    return t("qvq.ext.pending_for").replace(
      "{permissions}",
      item.detail.split(",").map(permLabel).join("、"),
    );
  }
  return item.state === "failed" ? item.error : "";
}

function withheldReason(reason: string): string {
  if (reason === "duplicate") return t("qvq.ext.withheld.duplicate");
  const conflict = /^name_conflict:(.+)$/.exec(reason);
  if (conflict?.[1]) return t("qvq.ext.withheld.conflict").replace("{owner}", conflict[1]);
  const missing = /^permission:(.+)$/.exec(reason);
  if (missing?.[1]) {
    return t("qvq.ext.withheld.permission").replace(
      "{permissions}",
      missing[1].split(",").map(permLabel).join("、"),
    );
  }
  return reason;
}

const kinds = computed(() =>
  CONTRIBUTION_KINDS.map((kind) => ({
    kind,
    items: detail.value?.contributions?.[kind] ?? [],
  })).filter((entry) => entry.items.length > 0),
);

const dropped = computed(() =>
  Object.entries(detail.value?.extension.dropped ?? {}).filter(([, count]) => count > 0),
);

/** 详情顶部的事实行 */
const facts = computed(() => {
  const item = detail.value?.extension;
  if (!item) return [];
  const dash = "-";
  return [
    { label: t("qvq.ext.section.status"), value: stateLabel(item.state) },
    { label: t("qvq.ext.col.source"), value: kindLabel(item) },
    { label: t("qvq.ext.version"), value: item.version || dash },
    { label: t("qvq.ext.section.permissions"), value: permText(item) },
    { label: t("qvq.ext.section.tools"), value: String(detail.value?.tools?.length ?? 0) },
    {
      label: t("qvq.ext.activated"),
      value: item.activated_at ? fmtDateTime(item.activated_at) : dash,
    },
    {
      label: t("qvq.ext.requires"),
      value: item.requires_modules?.join(", ") || dash,
    },
    { label: "API", value: `Harness API ${item.api_version}` },
  ];
});

function itemTitle(item: Contribution): string {
  const value = item.name ?? item.title ?? item.id ?? item.kind ?? item.capability ?? item.content;
  return String(value ?? "");
}

function itemMeta(kind: ContributionKind, item: Contribution): string[] {
  const target = item.module ? `${String(item.module)}.${String(item.service ?? "")}` : t("qvq.ext.local");
  const brief = (value: unknown) => String(value ?? "").slice(0, 120);
  if (kind === "hooks") {
    return [
      `${t("qvq.ext.hook.point")} ${String(item.point ?? "")}`,
      `${t("qvq.ext.hook.priority")} ${String(item.priority ?? 0)}`,
      target,
    ];
  }
  if (kind === "prompts") return [String(item.kind ?? ""), brief(item.text)];
  if (kind === "skills") return [brief(item.description)];
  if (kind === "knowledge") return [[item.source, item.priority].filter(Boolean).join(" · "), brief(item.content)];
  if (kind === "memories") return [String(item.category ?? ""), brief(item.content)];
  if (kind === "personas") return [String((item.data as Record<string, unknown> | undefined)?.name ?? "")];
  if (kind === "media") return [String(item.mode ?? ""), item.service ? String(item.service) : target];
  return [item.service ? String(item.service) : target, brief(item.description)];
}

async function load(): Promise<void> {
  const data = await read(() => getRegistry());
  if (!isOk(data)) {
    toast(t("qvq.rules.save_failed"), "er");
    return;
  }
  extensions.value = data.extensions ?? [];
  policy.value = data.policy ?? null;
  apiMajor.value = data.api_major ?? 0;
}

async function loadDetail(): Promise<void> {
  if (!selected.value) {
    detail.value = null;
    return;
  }
  const id = selected.value;
  const data = await getExtension(id);
  if (selected.value === id) detail.value = isOk(data) ? data : null;
}

function open(id: string): void {
  selected.value = id;
  void loadDetail();
}

async function apply(
  action: (id: string) => ReturnType<typeof approveExtension>,
  id: string,
  question: string,
): Promise<void> {
  if (question && !(await confirm(question))) return;
  const data = await write(() => action(id));
  if (!isOk(data)) {
    toast(String(data?.error ?? t("qvq.rules.save_failed")), "er");
    return;
  }
  toast(t("qvq.ext.done").replace("{state}", stateLabel(data.state ?? "registered")), "ok");
  await Promise.all([load(), loadDetail()]);
}

function onApprove(item: ExtensionStatus): void {
  const question = t("qvq.ext.approve_confirm").replace("{name}", item.name || item.id);
  void apply(approveExtension, item.id, question);
}

function onDisable(item: ExtensionStatus): void {
  const question = t("qvq.ext.disable_confirm").replace("{name}", item.name || item.id);
  void apply(disableExtension, item.id, question);
}

function onEnable(item: ExtensionStatus): void {
  void apply(enableExtension, item.id, "");
}

async function loadPlugins(): Promise<void> {
  const data = await read(() => getPluginSettings());
  if (isOk(data)) pluginModules.value = data.modules ?? [];
}

async function loadOnboarding(): Promise<void> {
  const data = await read(() => getOnboarding());
  if (isOk(data)) onboarding.value = data.modules ?? [];
}

function openPlugin(module = ""): void {
  pluginInitial.value = module;
  pluginOpen.value = true;
}

async function toggleOnboarding(module: string, injected: boolean): Promise<void> {
  const data = await write(() => setOnboarding({ [module]: injected }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await loadOnboarding();
}

onMounted(() => {
  void load();
  void loadPlugins();
  void loadOnboarding();
});
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <div class="view-toggle">
        <button
          v-for="item in FILTERS"
          :key="item.id"
          type="button"
          class="view-btn"
          :class="{ active: filter === item.id }"
          @click="filter = item.id"
        >
          {{ $t(item.label) }} <span class="num filter-count">{{ filterCount(item.id) }}</span>
        </button>
      </div>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('search_ph')" />
      </div>
      
      <div class="toolbar-end">
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button type="button" class="menu-item" @click="openSettings(['eco'], $t('qvq.ext.policy'))">
          {{ $t("qvq.ext.policy") }}
        </button>
        <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
      </EpMenu>
      </div>
    </div>

    <div v-if="loading && !extensions.length" class="row-list">
      <div v-for="n in 5" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="shown.length" class="row-list">
      <div
        v-for="item in shown"
        :key="item.id"
        class="row-card is-clickable"
        role="button"
        tabindex="0"
        @click="open(item.id)"
        @keydown.enter="open(item.id)"
      >
        <div class="row-main">
          <div class="row-title ext-title-line">
            <span class="truncate" :title="item.name || item.id">{{ item.name || item.id }}</span>
            <span v-if="item.kind !== 'builtin'" class="chip">{{ kindLabel(item) }}</span>
          </div>
          <div class="row-sub mono truncate">{{ item.id }}</div>
          <div v-if="detailOf(item)" class="row-sub truncate" :class="textOf(item.state)">
            {{ detailOf(item) }}
          </div>
        </div>
        <span class="row-meta">
          {{ permText(item) }} · {{ $t("qvq.ext.section.tools") }} {{ item.tools ?? 0 }}
        </span>
        <span class="row-meta" :class="textOf(item.state)">{{ $t(`qvq.ext.state.${item.state}`) }}</span>
        <div class="row-actions" @click.stop>
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button v-if="item.state === 'pending_approval'" type="button" class="menu-item" :disabled="busy" @click="onApprove(item)">
              {{ $t("qvq.ext.approve") }}
            </button>
            <button v-else-if="item.state === 'disabled'" type="button" class="menu-item" :disabled="busy" @click="onEnable(item)">
              {{ $t("qvq.ext.enable") }}
            </button>
            <button v-else-if="item.state === 'active'" type="button" class="menu-item" :disabled="busy" @click="onDisable(item)">
              {{ $t("qvq.ext.disable") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t('qvq.ext.empty')" /></div>

  <div class="list-panel">
    <div class="panel-head">
      <span class="panel-title">{{ $t("plugin_settings_title") }}</span>
    </div>
    <div v-if="pluginModules.length" class="plugin-list">
      <div v-for="item in pluginModules" :key="item.module" class="plugin-row">
        <div class="plugin-row-main">
          <div class="plugin-row-title truncate">{{ item.title || item.module }}</div>
          <code class="mono muted truncate">{{ item.module }}</code>
        </div>
        <button type="button" class="btn btn-xs btn-secondary" @click="openPlugin(item.module)">
          {{ $t("plugin_cfg") }}
        </button>
      </div>
    </div>
    <div v-else class="muted empty-hint">{{ $t("plugin_settings_empty") }}</div>
  </div>

  <div v-if="onboarding.length" class="list-panel">
    <div class="panel-head">
      <span class="panel-title">{{ $t("onboard_title") }}</span>
    </div>
    <div class="onboard-list">
      <div v-for="item in onboarding" :key="item.module" class="onboard-row">
        <div class="onboard-main">
          <div class="plugin-row-title truncate">{{ item.module }}</div>
          <div class="muted onboard-preview truncate">{{ item.preview }}</div>
        </div>
        <span class="muted num onboard-count">
          {{ $t("onboard_prompts_n").replace("{n}", String(item.count)) }}
        </span>
        <EpSwitch
          :model-value="item.injected"
          :disabled="busy"
          @update:model-value="(value: boolean) => toggleOnboarding(item.module, value)"
        />
      </div>
    </div>
  </div>

  </div>

  <PluginSettingsDrawer
    :open="pluginOpen"
    :modules="pluginModules"
    :initial="pluginInitial"
    @close="pluginOpen = false"
    @saved="loadPlugins"
  />

  <EpDrawer
    :open="Boolean(selected)"
    :title="detail?.extension.name || selected"
    width="min(580px, 100vw)"
    @close="selected = ''"
  >
    <template #header>
      <div class="ext-dhead">
        <div class="drawer-title truncate">{{ detail?.extension.name || selected }}</div>
        <code v-if="detail" class="ext-id">{{ detail.extension.id }}</code>
      </div>
    </template>

    <div v-if="detail" class="ext-detail-body">
      <p v-if="detail.extension.description" class="ext-desc">{{ detail.extension.description }}</p>

      <div class="ext-facts">
        <div v-for="fact in facts" :key="fact.label" class="ext-fact">
          <span class="muted">{{ fact.label }}</span>
          <span class="num">{{ fact.value }}</span>
        </div>
        <p v-if="detailOf(detail.extension)" class="ext-note">{{ detailOf(detail.extension) }}</p>
      </div>

      <section class="ext-section">
        <h3 class="ext-sub">{{ $t("qvq.ext.section.permissions") }}</h3>
        <div v-for="item in detail.permissions ?? []" :key="item.name" class="ext-perm">
          <Icon :name="item.granted ? 'check' : 'x'" :size="14" :class="item.granted ? 'text-ok' : 'text-er'" />
          <span>{{ $t(`qvq.permission.${item.name.replaceAll('.', '_')}`) }}</span>
          <code class="ext-id">{{ item.name }}</code>
          <span class="spacer" />
          <span class="muted">{{ $t(item.granted ? "qvq.ext.granted" : "qvq.ext.denied") }}</span>
        </div>
      </section>

      <section class="ext-section">
        <h3 class="ext-sub">
          {{ $t("qvq.ext.section.tools") }}
          <span class="muted num">{{ (detail.tools ?? []).length }}</span>
        </h3>
        <p v-if="!detail.tools?.length" class="muted">{{ $t("qvq.ext.no_tools") }}</p>
        <div v-for="tool in detail.tools ?? []" :key="tool.name" class="ext-item">
          <div class="ext-item-head">
            <code class="ext-id">{{ tool.name }}</code>
            <span class="chip">{{ tool.access }}</span>
            <span class="ext-item-meta truncate">
              {{ tool.permissions.map(permLabel).join("、") }}
            </span>
          </div>
          <div v-if="tool.description" class="ext-item-desc truncate" :title="tool.description">
            {{ tool.description }}
          </div>
          <div v-if="tool.withheld" class="ext-item-desc muted">{{ withheldReason(tool.withheld) }}</div>
        </div>
      </section>

      <section class="ext-section">
        <h3 class="ext-sub">{{ $t("qvq.ext.section.contributions") }}</h3>
        <p v-if="!kinds.length" class="muted">{{ $t("qvq.ext.no_contrib") }}</p>
        <template v-for="entry in kinds" :key="entry.kind">
          <h4 class="ext-kind muted">
            {{ $t(`qvq.ext.count.${entry.kind}`).replace("{n}", String(entry.items.length)) }}
          </h4>
          <div v-for="(item, index) in entry.items" :key="index" class="ext-item">
            <div class="ext-item-head truncate">{{ itemTitle(item) }}</div>
            <div v-for="line in itemMeta(entry.kind, item)" :key="line" class="ext-item-meta truncate">
              {{ line }}
            </div>
          </div>
        </template>
        <div v-if="detail.contributions?.panel" class="ext-item">
          <div class="ext-item-head">{{ $t("qvq.ext.count.panel") }}</div>
        </div>
        <div v-for="line in detail.contributions?.rejected ?? []" :key="line" class="ext-item-desc muted">
          {{ line }}
        </div>
      </section>

      <section v-if="dropped.length" class="ext-section">
        <h3 class="ext-sub">{{ $t("qvq.ext.section.dropped") }}</h3>
        <div class="ext-facts">
          <div v-for="[kind, count] in dropped" :key="kind" class="ext-fact">
            <span>{{ $t(`qvq.ext.count.${kind}`).replace("{n}", String(count)) }}</span>
          </div>
        </div>
      </section>
    </div>
    <div v-else-if="selected" class="skeleton skeleton-block" />

    <template v-if="detail" #footer>
      <button
        v-if="detail.extension.state === 'pending_approval'"
        type="button"
        class="btn btn-primary"
        :disabled="busy"
        @click="onApprove(detail.extension)"
      >
        {{ $t("qvq.ext.approve") }}
      </button>
      <button
        v-if="detail.extension.state === 'disabled'"
        type="button"
        class="btn btn-secondary"
        :disabled="busy"
        @click="onEnable(detail.extension)"
      >
        {{ $t("qvq.ext.enable") }}
      </button>
      <button
        v-if="detail.extension.state === 'active'"
        type="button"
        class="btn btn-danger"
        :disabled="busy"
        @click="onDisable(detail.extension)"
      >
        {{ $t("qvq.ext.disable") }}
      </button>
    </template>
  </EpDrawer>
</template>

<style scoped>
.ext-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
}

.filter-count {
  margin-left: 3px;
  font-size: 11px;
  color: var(--tx-t);
}

.panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.plugin-list,
.onboard-list {
  display: flex;
  flex-direction: column;
  margin-top: 8px;
}

.plugin-row,
.onboard-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 2px;
  border-bottom: 1px solid var(--bd);
}

.plugin-row:last-child,
.onboard-row:last-child {
  border-bottom: none;
}

.plugin-row-main,
.onboard-main {
  flex: 1;
  min-width: 0;
}

.plugin-row-title {
  font-size: 13px;
  font-weight: 600;
}

.onboard-preview {
  margin-top: 2px;
  font-size: 12px;
}

.onboard-count {
  flex-shrink: 0;
  font-size: 12px;
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

.ext-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ext-fact {
  font-size: 12px;
  color: var(--tx-t);
}

.ext-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ext-sub {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
}

.ext-id {
  min-width: 0;
  overflow-wrap: anywhere;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--tx-t);
}

.ext-kind {
  font-size: 12px;
  font-weight: 600;
}

.ext-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
}

.ext-item-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13px;
}

.ext-item-meta {
  font-size: 12px;
  color: var(--tx-t);
}

.ext-item-desc {
  font-size: 12.5px;
  color: var(--tx-s);
}

.ext-item-desc.muted {
  color: var(--tx-t);
}
</style>
