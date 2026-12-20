<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, ref } from "vue";

import { deleteAudit, getAudit, type AuditEntry } from "@/api/ops";
import { useInfiniteScroll } from "@/app/infinite";
import { useLoader } from "@/app/loader";
import { ensurePageSize, uiPageSize } from "@/app/page-size";
import { confirm } from "@/app/confirm";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { ensureSessionNames } from "@/app/sessionNames";
import ChatLabel from "@/ui/ChatLabel.vue";
import EpDate from "@/ui/EpDate.vue";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpSelect from "@/ui/EpSelect.vue";
import EpMenu from "@/ui/EpMenu.vue";
import Icon from "@/ui/Icon.vue";
import { copyText } from "@/utils/copy";
import { downloadText } from "@/utils/download";
import { fmtDateTime } from "@/utils/format";

const DAY_SECONDS = 86400;

const { loading, busy, read, write } = useLoader();

const entries = ref<AuditEntry[]>([]);
const total = ref(0);
const offset = ref(0);
const tool = ref("");
const keyword = ref("");
const since = ref("");
const until = ref("");
const selected = ref<AuditEntry | null>(null);
const checked = ref<number[]>([]);
const selectMode = ref(false);

const tools = computed(() => {
  const seen = new Set<string>();
  for (const entry of entries.value) if (entry.tool) seen.add(entry.tool);
  if (tool.value) seen.add(tool.value);
  return [...seen].sort();
});

const toolOptions = computed(() => [
  { value: "", label: t("audit_tool_all") },
  ...tools.value.map((name) => ({ value: name, label: name })),
]);

const allChecked = computed(() =>
  entries.value.length > 0 && checked.value.length === entries.value.length,
);

function isChecked(index: number): boolean {
  return checked.value.includes(offset.value - entries.value.length + index);
}

function toggleCheck(index: number): void {
  const value = offset.value - entries.value.length + index;
  checked.value = checked.value.includes(value)
    ? checked.value.filter((item) => item !== value)
    : [...checked.value, value];
}

function exitSelect(): void {
  selectMode.value = false;
  checked.value = [];
}

function toggleAll(): void {
  const base = offset.value - entries.value.length;
  checked.value = allChecked.value ? [] : entries.value.map((_, index) => base + index);
}

async function deleteSelected(): Promise<void> {
  if (!checked.value.length) return;
  if (!(await confirm(t("audit_delete_confirm").replace("{n}", String(checked.value.length))))) return;
  const data = await write(() => deleteAudit({ indexes: checked.value }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  checked.value = [];
  selectMode.value = false;
  offset.value = 0;
  await load(true);
}

function detailText(entry: AuditEntry): string {
  const value = entry.detail;
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function prettyEntry(entry: AuditEntry): string {
  try {
    return JSON.stringify(entry, null, 2);
  } catch {
    return String(entry);
  }
}

function toTs(value: string): number {
  if (!value) return 0;
  const ts = new Date(`${value}T00:00:00`).getTime() / 1000;
  return Number.isFinite(ts) ? ts : 0;
}

async function load(reset = true): Promise<void> {
  const begin = reset ? 0 : offset.value;
  const data = await read(() =>
    getAudit({
      limit: uiPageSize.value,
      offset: begin,
      tool: tool.value,
      keyword: keyword.value.trim(),
      since: toTs(since.value),
      until: until.value ? toTs(until.value) + DAY_SECONDS - 1 : 0,
    }),
  );
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  const page = data.entries ?? [];
  entries.value = reset ? page : [...entries.value, ...page];
  total.value = data.total ?? 0;
  offset.value = begin + page.length;
  checked.value = [];
}

const { sentinel } = useInfiniteScroll(
  () => offset.value < total.value && !loading.value,
  () => load(false),
);
void sentinel;

function applyFilters(): void {
  offset.value = 0;
  void load(true);
}

function last24h(): void {
  const moment = new Date(Date.now() - DAY_SECONDS * 1000);
  since.value = moment.toISOString().slice(0, 10);
  until.value = "";
  applyFilters();
}

function copyEntry(entry: AuditEntry): void {
  copyText(prettyEntry(entry), (ok) => toast(t(ok ? "audit_copied" : "copy"), ok ? "ok" : "er"));
}

function exportCsv(): void {
  const head = ["time", "tool", "user_id", "chat_key", "detail"];
  const quote = (value: string) => `"${value.replaceAll('"', '""')}"`;
  const lines = entries.value.map((entry) =>
    [
      fmtDateTime(entry.ts),
      entry.tool ?? "",
      entry.user_id ?? "",
      entry.chat_key ?? "",
      detailText(entry),
    ]
      .map((value) => quote(String(value)))
      .join(","),
  );
  downloadText("qvqchat-audit.csv", `${head.join(",")}\n${lines.join("\n")}`, "text/csv");
}

async function clearAll(): Promise<void> {
  if (!(await confirm(t("audit_clear_confirm")))) return;
  const data = await write(() => deleteAudit({ clear: true }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("audit_cleared"), "ok");
  offset.value = 0;
  await load();
}

onMounted(async () => {
  await ensurePageSize();
  void ensureSessionNames().catch(() => undefined);
  await load(true);
});
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(total)) }}</span>
      <div class="audit-select">
        <EpSelect v-model="tool" :options="toolOptions" searchable @update:model-value="applyFilters" />
      </div>
      <div class="ep-search">
        <input v-model="keyword" class="ep-input" :placeholder="$t('audit_filter')" @keydown.enter="applyFilters" />
      </div>
      <div class="audit-date">
        <EpDate
          :model-value="since"
          :placeholder="$t('audit_since')"
          :title="$t('audit_since')"
          @update:model-value="(value: string) => { since = value; applyFilters(); }"
        />
      </div>
      <div class="audit-date">
        <EpDate
          :model-value="until"
          :placeholder="$t('audit_until')"
          :title="$t('audit_until')"
          @update:model-value="(value: string) => { until = value; applyFilters(); }"
        />
      </div>
      
      <div class="toolbar-end">
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button type="button" class="menu-item" @click="last24h">{{ $t("audit_last24h") }}</button>
        <button type="button" class="menu-item" @click="exportCsv">{{ $t("audit_export") }}</button>
        <button v-if="!selectMode" type="button" class="menu-item" @click="selectMode = true">{{ $t("select_mode") }}</button>
        <template v-else>
          <button type="button" class="menu-item" @click="toggleAll">{{ $t(allChecked ? "audit_clear_selection" : "audit_select_page") }}</button>
          <button type="button" class="menu-item is-danger" :disabled="busy || !checked.length" @click="deleteSelected">
            {{ $t("audit_delete_selected") }}{{ checked.length ? ` · ${checked.length}` : "" }}
          </button>
          <button type="button" class="menu-item" @click="exitSelect">{{ $t("select_exit") }}</button>
        </template>
        <button type="button" class="menu-item" :disabled="loading" @click="load(true)">{{ $t("refresh") }}</button>
        <div class="menu-sep" />
        <button type="button" class="menu-item is-danger" :disabled="busy || !total" @click="clearAll">
          {{ $t("audit_clear") }}
        </button>
      </EpMenu>
      </div>
    </div>

    <section class="list-panel">
      <div v-if="entries.length" class="audit-head muted" :class="{ 'is-select': selectMode }">
        <span v-if="selectMode" />
        <span class="audit-time">{{ $t("col_time") }}</span>
        <span class="audit-tool">{{ $t("col_tool") }}</span>
        <span class="audit-user">{{ $t("col_user") }}</span>
        <span class="audit-chat">{{ $t("col_chatkey") }}</span>
        <span class="audit-detail">{{ $t("audit_col_detail") }}</span>
      </div>
      <div v-if="loading && !entries.length" class="audit-rows">
        <div v-for="n in 6" :key="n" class="skeleton skeleton-text" />
      </div>
      <div v-else-if="entries.length" class="audit-rows">
        <div
          v-for="(entry, index) in entries"
          :key="`${entry.ts}-${index}`"
          class="audit-row"
          :class="{ 'is-select': selectMode }"
          role="button"
          tabindex="0"
          @click="selectMode ? toggleCheck(index) : (selected = entry)"
          @keydown.enter="selectMode ? toggleCheck(index) : (selected = entry)"
        >
          <label v-if="selectMode" class="audit-check" @click.stop>
            <input type="checkbox" :checked="isChecked(index)" @change="toggleCheck(index)" />
          </label>
          <span class="muted num audit-time">{{ fmtDateTime(entry.ts) }}</span>
          <span class="mono audit-tool">{{ entry.tool }}</span>
          <span class="muted mono audit-user">{{ entry.user_id || "—" }}</span>
          <span class="truncate audit-chat">
            <ChatLabel v-if="entry.chat_key" :chat-key="entry.chat_key" />
            <span v-else class="muted">—</span>
          </span>
          <span class="muted audit-detail">{{ detailText(entry) }}</span>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("audit_empty") }}</div>
    </section>

    <div ref="sentinel" class="scroll-sentinel">
      <span v-if="loading && entries.length" class="spinner" />
      <span v-else-if="offset >= total && entries.length" class="muted">{{ $t("list_end") }}</span>
    </div>

    <EpDrawer :open="Boolean(selected)" :title="selected?.tool ?? ''" width="560px" @close="selected = null">
      <div v-if="selected">
        <div class="audit-facts">
          <div><span class="muted">{{ $t("col_time") }}</span><span class="num">{{ fmtDateTime(selected.ts) }}</span></div>
          <div><span class="muted">{{ $t("col_user") }}</span><span class="mono">{{ selected.user_id || "—" }}</span></div>
          <div class="audit-kv">
            <span class="muted">{{ $t("col_chatkey") }}</span>
            <ChatLabel v-if="selected.chat_key" :chat-key="selected.chat_key" detail />
            <span v-else class="mono">—</span>
          </div>
        </div>
        <pre class="audit-json mono">{{ prettyEntry(selected) }}</pre>
      </div>
      <template v-if="selected" #footer>
        <button type="button" class="btn btn-secondary" @click="selected = null">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" @click="copyEntry(selected)">
          {{ $t("audit_copy") }}
        </button>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
.audit-select {
  width: 150px;
}

.audit-date {
  width: 132px;
}

.audit-rows {
  display: flex;
  flex-direction: column;
}

.audit-head,
.audit-row {
  display: grid;
  grid-template-columns: 140px 150px 90px 170px minmax(0, 1fr);
  gap: 12px;
  align-items: center;
  width: 100%;
}

.audit-head.is-select,
.audit-row.is-select {
  grid-template-columns: 20px 140px 150px 90px 170px minmax(0, 1fr);
}

.audit-head {
  padding: 2px 4px 8px;
  border-bottom: 1px solid var(--bd);
  font-size: 11px;
}

.audit-row {
  padding: 10px 4px;
  border: none;
  border-bottom: 1px solid var(--bd);
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background-color var(--dur-hover) var(--ease-smooth);
}

.audit-check {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
}

.audit-check input {
  width: 15px;
  height: 15px;
  accent-color: var(--accent-fill);
  cursor: pointer;
}

.audit-row:last-child {
  border-bottom: none;
}

.audit-row:hover {
  background: var(--accent-soft);
}

.audit-time,
.audit-user,
.audit-chat,
.audit-detail {
  min-width: 0;
  overflow: hidden;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.audit-tool {
  min-width: 0;
  overflow: hidden;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 860px) {
  .audit-head {
    display: none;
  }

  .audit-row {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 6px 10px;
  }

  .audit-row.is-select {
    grid-template-columns: 20px minmax(0, 1fr) auto;
  }

  .audit-check {
    grid-row: 1 / span 2;
  }

  .audit-tool {
    grid-column: 2;
    grid-row: 1;
    text-align: right;
  }

  .audit-user,
  .audit-chat {
    display: none;
  }

  .audit-detail {
    grid-column: 1 / -1;
    grid-row: 2;
  }

  .audit-row.is-select .audit-detail {
    grid-column: 2 / -1;
  }
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

.pager {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 2px;
}

.audit-facts {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 14px;
  font-size: 13px;
}

.audit-facts > div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.audit-json {
  max-height: 420px;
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
