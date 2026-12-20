<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import {
  addKb,
  deleteKb,
  exportKb,
  getKb,
  importKb,
  organizeKb,
  searchKb,
  updateKb,
  type KbEntry,
  type KbHit,
  type KbStats,
} from "@/api/knowledge";
import { batchDeleteKb } from "@/api/ops";
import { confirm } from "@/app/confirm";
import { useInfiniteScroll } from "@/app/infinite";
import { ensurePageSize, uiPageSize } from "@/app/page-size";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpMenu from "@/ui/EpMenu.vue";
import Icon from "@/ui/Icon.vue";
import TagInput from "@/ui/TagInput.vue";
import { downloadJson, pickTextFile } from "@/utils/download";

type ScopeFilter = "all" | "global" | "private";

const FILTERS: { id: ScopeFilter; label: string }[] = [
  { id: "all", label: "kb_scope_all" },
  { id: "global", label: "kb_scope_global" },
  { id: "private", label: "kb_scope_chip_private" },
];

const { loading, busy, read, write } = useLoader();

const entries = ref<KbEntry[]>([]);
const stats = ref<KbStats>({ entries: 0, chunks: 0 });
const total = ref(0);
const offset = ref(0);
const query = ref("");
const scopeFilter = ref<ScopeFilter>("all");
const editorOpen = ref(false);
const editingId = ref("");
const form = reactive({
  title: "",
  content: "",
  source: "",
  triggers: [] as string[],
  priority: "",
  cooldown: "",
  scope: "",
});
const testQuery = ref("");
const hits = ref<KbHit[]>([]);
const tested = ref(false);
const organizing = ref(false);
const checked = ref<string[]>([]);
const selectMode = ref(false);

const keyword = computed(() => query.value.trim().toLowerCase());

const shown = computed(() =>
  entries.value.filter((entry) => {
    if (scopeFilter.value === "global" && entry.owner) return false;
    if (scopeFilter.value === "private" && !entry.owner) return false;
    if (!keyword.value) return true;
    return [entry.title, entry.content, entry.source].some((text) =>
      (text ?? "").toLowerCase().includes(keyword.value),
    );
  }),
);

const allChecked = computed(() =>
  shown.value.length > 0 && checked.value.length === shown.value.length,
);

function isChecked(id: string): boolean {
  return checked.value.includes(id);
}

function toggleCheck(id: string): void {
  checked.value = checked.value.includes(id)
    ? checked.value.filter((item) => item !== id)
    : [...checked.value, id];
}

function exitSelect(): void {
  selectMode.value = false;
  checked.value = [];
}

function toggleAll(): void {
  checked.value = allChecked.value ? [] : shown.value.map((entry) => entry.id);
}

async function deleteSelected(): Promise<void> {
  if (!checked.value.length) return;
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => batchDeleteKb(checked.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  checked.value = [];
  selectMode.value = false;
  await load(true);
}

function scopeLabel(entry: KbEntry): string {
  return entry.owner ? `${t("kb_scope_chip_private")} · ${entry.owner}` : t("kb_scope_global");
}

function triggerText(entry: KbEntry): string {
  const triggers = entry.triggers ?? [];
  return triggers.length ? triggers.join("、") : "—";
}

function openEditor(entry?: KbEntry): void {
  editingId.value = entry?.id ?? "";
  form.title = entry?.title ?? "";
  form.content = entry?.content ?? "";
  form.source = entry?.source ?? "";
  form.triggers = [...(entry?.triggers ?? [])];
  form.priority = entry?.priority != null ? String(entry.priority) : "";
  form.cooldown = entry?.cooldown_min != null ? String(entry.cooldown_min) : "";
  form.scope = entry?.owner ?? "";
  editorOpen.value = true;
}

async function save(): Promise<void> {
  if (!form.title.trim() || !form.content.trim()) {
    toast(t("kb_need_title_content"), "er");
    return;
  }
  const triggers = [...form.triggers];
  const data = editingId.value
    ? await write(() =>
        updateKb({
          id: editingId.value,
          title: form.title.trim(),
          content: form.content,
          source: form.source.trim(),
          triggers,
          scope: form.scope.trim(),
        }),
      )
    : await write(() =>
        addKb({
          title: form.title.trim(),
          content: form.content,
          source: form.source.trim(),
          triggers,
          priority: form.priority === "" ? 0 : Number(form.priority),
          cooldown_min: form.cooldown === "" ? null : Number(form.cooldown),
          scope: form.scope.trim(),
        }),
      );
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  editorOpen.value = false;
  await load(true);
}

async function remove(entry: KbEntry): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteKb(entry.id));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await load(true);
}

async function exportAll(): Promise<void> {
  const data = await read(() => exportKb());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  downloadJson("qvqchat-kb.json", { entries: data.entries ?? [] });
}

async function importFile(): Promise<void> {
  const text = await pickTextFile("application/json,.json");
  if (!text) return;
  let items: KbEntry[] = [];
  try {
    const parsed = JSON.parse(text);
    items = Array.isArray(parsed) ? parsed : Array.isArray(parsed.entries) ? parsed.entries : [];
  } catch {
    toast(t("import_failed"), "er");
    return;
  }
  if (!items.length) {
    toast(t("import_nothing"), "er");
    return;
  }
  const data = await write(() => importKb(items));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("import_done").replace("{n}", String(data.added ?? 0)), "ok");
  await load(true);
}

async function organize(): Promise<void> {
  if (!(await confirm(t("organize_confirm")))) return;
  organizing.value = true;
  const data = await write(() => organizeKb());
  organizing.value = false;
  if (!isOk(data)) {
    toast(t("organize_fail").replace("{error}", String(data?.error ?? data?.__http)), "er");
    return;
  }
  toast(
    data.actions
      ? t("organize_done").replace("{report}", String(data.report))
      : t("organize_noop"),
    "ok",
  );
  await load(true);
}

async function runTest(): Promise<void> {
  const text = testQuery.value.trim();
  if (!text) return;
  const data = await read(() => searchKb(text));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  hits.value = data.hits ?? [];
  tested.value = true;
}

async function load(reset = true): Promise<void> {
  const begin = reset ? 0 : offset.value;
  const data = await read(() => getKb({ limit: uiPageSize.value, offset: begin }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  const page = data.entries ?? [];
  entries.value = reset ? page : [...entries.value, ...page];
  total.value = data.total ?? 0;
  offset.value = begin + page.length;
  stats.value = data.stats ?? { entries: 0, chunks: 0 };
  checked.value = [];
}

const { sentinel } = useInfiniteScroll(
  () => offset.value < total.value && !loading.value,
  () => load(false),
);
void sentinel;

onMounted(async () => {
  await ensurePageSize();
  await load(true);
});
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(entries.length)) }}</span>
      <div class="view-toggle">
        <button
          v-for="item in FILTERS"
          :key="item.id"
          type="button"
          class="view-btn"
          :class="{ active: scopeFilter === item.id }"
          @click="scopeFilter = item.id"
        >
          {{ $t(item.label) }}
        </button>
      </div>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('kb_search_ph')" />
      </div>
      
      <div class="toolbar-end">
      <button type="button" class="btn btn-sm btn-primary" @click="openEditor()">
        <Icon name="plus" :size="14" />
        {{ $t("kb_add") }}
      </button>
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button type="button" class="menu-item" :disabled="busy || organizing" @click="organize">
          {{ organizing ? $t("organize_running") : $t("organize_run") }}
        </button>
        <button type="button" class="menu-item" @click="importFile">{{ $t("kb_import") }}</button>
        <button type="button" class="menu-item" :disabled="loading" @click="exportAll">{{ $t("kb_export") }}</button>
        <button v-if="!selectMode" type="button" class="menu-item" @click="selectMode = true">{{ $t("select_mode") }}</button>
        <template v-else>
          <button type="button" class="menu-item" @click="toggleAll">{{ $t(allChecked ? "audit_clear_selection" : "audit_select_page") }}</button>
          <button type="button" class="menu-item is-danger" :disabled="busy || !checked.length" @click="deleteSelected">
            {{ $t("audit_delete_selected") }}{{ checked.length ? ` · ${checked.length}` : "" }}
          </button>
          <button type="button" class="menu-item" @click="exitSelect">{{ $t("select_exit") }}</button>
        </template>
        <div class="menu-sep" />
        <button type="button" class="menu-item" :disabled="loading" @click="load(true)">{{ $t("refresh") }}</button>
      </EpMenu>
      </div>
    </div>

    <div v-if="loading && !entries.length" class="row-list">
      <div v-for="n in 5" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="shown.length" class="row-list">
      <div v-for="entry in shown" :key="entry.id" class="row-card is-clickable" role="button" tabindex="0" @click="selectMode ? toggleCheck(entry.id) : openEditor(entry)" @keydown.enter="selectMode ? toggleCheck(entry.id) : openEditor(entry)">
        <label v-if="selectMode" class="row-check" @click.stop>
          <input type="checkbox" :checked="isChecked(entry.id)" @change="toggleCheck(entry.id)" />
        </label>
        <div class="row-main">
          <div class="row-title truncate" :title="entry.title">{{ entry.title }}</div>
          <div class="row-sub truncate">{{ entry.content }}</div>
          <div class="row-sub">
            <span v-if="entry.source">{{ entry.source }} · </span>{{ scopeLabel(entry) }}
            <span v-if="entry.triggers?.length"> · {{ triggerText(entry) }}</span>
          </div>
        </div>
        <div class="row-actions" @click.stop>
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button type="button" class="menu-item" @click="openEditor(entry)">{{ $t("edit") }}</button>
            <button type="button" class="menu-item is-danger" :disabled="busy" @click="remove(entry)">
              {{ $t("del") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t(keyword ? 'no_matches' : 'kb_list_empty')" /></div>
    <div ref="sentinel" class="scroll-sentinel">
      <span v-if="loading && entries.length" class="spinner" />
      <span v-else-if="offset >= total && entries.length" class="muted">{{ $t("list_end") }}</span>
    </div>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("kb_test_btn") }}</span>
      </div>
      <div class="row kb-test-row">
        <input v-model="testQuery" class="ep-input" :placeholder="$t('kb_test_ph')" @keydown.enter="runTest" />
        <button type="button" class="btn btn-sm btn-secondary" :disabled="loading" @click="runTest">
          {{ $t("kb_test_run") }}
        </button>
      </div>
      <div v-if="hits.length" class="kb-hits">
        <div v-for="hit in hits" :key="hit.id" class="kb-hit">
          <div class="kb-hit-title">
            <span>{{ hit.title }}</span>
            <span class="muted num">{{ $t("participation_score") }} {{ hit.score }}</span>
          </div>
          <div class="kb-hit-snippet muted">{{ hit.snippet }}</div>
        </div>
      </div>
      <div v-else-if="tested" class="muted kb-test-none">{{ $t("kb_test_none") }}</div>
    </section>

    <EpDrawer
      :open="editorOpen"
      :title="editingId ? $t('kb_edit') : $t('kb_add')"
      width="600px"
      @close="editorOpen = false"
    >
      <div class="kb-form">
        <div class="field">
          <label class="field-label">{{ $t("kb_title_label") }}</label>
          <input v-model="form.title" class="ep-input" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("kb_content_label") }}</label>
          <textarea v-model="form.content" class="ep-input kb-content" />
        </div>
        <div class="form-grid cols-2">
          <div class="field">
            <label class="field-label">{{ $t("kb_source_label") }}</label>
            <input v-model="form.source" class="ep-input" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("kb_scope_label") }}</label>
            <input v-model="form.scope" class="ep-input mono" :placeholder="$t('kb_scope_ph')" />
          </div>
        </div>
        <div class="field">
          <span class="field-label">{{ $t("kb_triggers_label") }}</span>
          <TagInput v-model="form.triggers" :placeholder="$t('kb_triggers_ph')" :aria-label="$t('kb_triggers_label')" />
        </div>
        <div v-if="!editingId" class="form-grid cols-2">
          <div class="field">
            <label class="field-label">{{ $t("kb_priority_label") }}</label>
            <input v-model="form.priority" type="number" class="ep-input" placeholder="0" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("kb_cooldown_label") }}</label>
            <input v-model="form.cooldown" type="number" class="ep-input" />
          </div>
        </div>
      </div>

      <template #footer>
        <button type="button" class="btn btn-secondary" @click="editorOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="save">
          <span v-if="busy" class="spinner" />
          {{ $t("save") }}
        </button>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
.panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.kb-test-row {
  margin-top: 10px;
  align-items: center;
}

.kb-test-row .ep-input {
  flex: 1;
}

.kb-test-none {
  margin-top: 10px;
  font-size: 12px;
}

.kb-hits {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 14px;
}

.kb-hit {
  padding: 12px 16px;
  border-radius: var(--radius-md);
  background: var(--bg-t);
  box-shadow: inset 0 1px 0 var(--card-highlight);
}

.kb-hit-title {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  font-weight: 600;
}

.kb-hit-snippet {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.7;
  overflow-wrap: anywhere;
}

.row-check {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
}

.row-check input {
  width: 15px;
  height: 15px;
  accent-color: var(--accent-fill);
  cursor: pointer;
}

.kb-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.kb-content {
  min-height: 220px;
}
</style>
