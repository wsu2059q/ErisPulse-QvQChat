<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import {
  cleanupStorage,
  deleteStorageKeys,
  deleteTrash,
  getMigrations,
  getStorage,
  getStorageEntry,
  getStorageKeys,
  getTrash,
  importData,
  importZip,
  resetAll,
  restoreTrash,
  runMigrations,
  slimStorage,
  type MigrationReport,
  type StorageFileDir,
  type StorageOverview,
  type ExportJob,
  type TrashItem,
} from "@/api/ops";
import { confirm } from "@/app/confirm";
import { cancelExport, downloadExport, exportJobs, refreshExportJobs, startExport } from "@/app/exportJobs";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpModal from "@/ui/EpModal.vue";
import EpSelect from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import Icon from "@/ui/Icon.vue";
import { fmtDuration, fmtNum, fmtSize, fmtTs } from "@/utils/format";

const { loading, busy, read, write } = useLoader();

const overview = ref<StorageOverview>({});
const migrationReport = ref<MigrationReport | null>(null);
const trash = ref<TrashItem[]>([]);
const retentionDays = ref(0);
const resetOpen = ref(false);
const resetMode = ref("reset");
const resetSelected = ref<string[]>([]);
const resetConfig = ref(false);
const domainOpen = ref(false);
const domainId = ref("");
const exportOpen = ref(false);
const exportFormat = ref("json");
const exportSanitize = ref(false);
const exportSelected = ref<string[]>([]);
const importOpen = ref(false);
const importSections = ref<string[]>([]);
const importFiles = ref<string[]>([]);
const importStrategies = reactive<Record<string, string>>({});
const importPayload = ref<{ kind: "json"; data: Record<string, unknown> } | { kind: "zip"; b64: string } | null>(null);
const keys = ref<{ key: string; bytes: number }[]>([]);
const entry = ref<{ key: string; value: string; truncated: boolean; bytes: number } | null>(null);

const domains = computed(() => overview.value.domains ?? []);
const files = computed<StorageFileDir[]>(() => overview.value.files ?? []);

function domainLabel(id: string): string {
  return t(`storage_d_${id.replaceAll("-", "_")}`);
}

function resetDomainLabel(id: string): string {
  const key = `reset_o_${id}`;
  const label = t(key);
  return label === key ? domainLabel(id) : label;
}

const resetDomains = computed(() => domains.value.filter((domain) => domain.id !== "other"));

const resetModes = computed(() => [
  { value: "reset", label: t("reset_mode_reset") },
  { value: "keep", label: t("reset_mode_keep") },
]);

function openReset(): void {
  resetMode.value = "reset";
  resetSelected.value = [];
  resetConfig.value = false;
  resetOpen.value = true;
}

function toggleDomain(id: string): void {
  resetSelected.value = resetSelected.value.includes(id)
    ? resetSelected.value.filter((item) => item !== id)
    : [...resetSelected.value, id];
}

async function runReset(): Promise<void> {
  const allIds = resetDomains.value.map((domain) => domain.id);
  const scopes =
    resetMode.value === "reset"
      ? [...resetSelected.value]
      : allIds.filter((id) => !resetSelected.value.includes(id));
  if (!scopes.length && !resetConfig.value) {
    toast(t("reset_none"), "er");
    return;
  }
  if (!(await confirm(t("reset_confirm")))) return;
  const data = await write(() => resetAll(scopes, resetConfig.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("reset_done").replace("{n}", String(data.removed ?? 0)), "ok");
  resetOpen.value = false;
  await load();
}

function stepLabel(id: string): string {
  return t(`migration_step_${id}`);
}

function triggerLabel(trigger: string): string {
  return t(trigger === "startup" ? "migration_via_startup" : "migration_via_manual");
}

async function migrate(): Promise<void> {
  const data = await write(() => runMigrations());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  migrationReport.value = data.report;
  toast(t("saved"), "ok");
}

const EXPORT_STRUCTURED: { id: string; labelKey: string }[] = [
  { id: "models", labelKey: "qvq.page.models" },
  { id: "personas", labelKey: "nav_personas" },
  { id: "tasks", labelKey: "nav_tasks" },
  { id: "memory", labelKey: "nav_memory" },
  { id: "skills", labelKey: "nav_skills" },
  { id: "mcp", labelKey: "nav_mcp" },
  { id: "config", labelKey: "qvq.section.settings" },
];

const exportOptions = computed(() => [
  ...EXPORT_STRUCTURED.map((item) => ({ id: item.id, label: t(item.labelKey) })),
  ...domains.value.map((domain) => ({ id: domain.id, label: domainLabel(domain.id) })),
]);

const importSectionOptions = computed(() =>
  importSections.value.map((id) => {
    const structured = EXPORT_STRUCTURED.find((item) => item.id === id);
    return { id, label: structured ? t(structured.labelKey) : domainLabel(id) };
  }),
);

const strategyOptions = computed(() => [
  { value: "overwrite", label: t("import_overwrite") },
  { value: "append", label: t("import_append") },
  { value: "skip", label: t("import_skip") },
]);

function openExport(): void {
  exportFormat.value = "json";
  exportSanitize.value = false;
  exportSelected.value = exportOptions.value.map((item) => item.id);
  exportOpen.value = true;
}

function toggleExport(id: string): void {
  exportSelected.value = exportSelected.value.includes(id)
    ? exportSelected.value.filter((item) => item !== id)
    : [...exportSelected.value, id];
}

async function runExport(): Promise<void> {
  if (!exportSelected.value.length) {
    toast(t("storage_export_scope_hint"), "er");
    return;
  }
  exportOpen.value = false;
  await exportFile(exportFormat.value as "json" | "zip", exportSanitize.value, exportSelected.value);
}

function sectionsOfPayload(data: Record<string, unknown>): string[] {
  return ["models", "personas", "tasks", "memory", "skills", "mcp", "config", "storage"]
    .filter((key) => {
      const value = data[key];
      return Array.isArray(value)
        ? value.length > 0
        : Boolean(value && typeof value === "object" && Object.keys(value).length);
    });
}

function expiresText(item: TrashItem): string {
  if (item.expires_in < 0) return "—";
  const days = Math.floor(item.expires_in / 86400);
  const hours = Math.floor((item.expires_in % 86400) / 3600);
  return days ? `${days} ${t("trash_days")}` : `${hours}h`;
}

async function openDomain(id: string): Promise<void> {
  domainId.value = id;
  entry.value = null;
  domainOpen.value = true;
  const data = await read(() => getStorageKeys(id));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  keys.value = data.keys ?? [];
}

async function openEntry(key: string): Promise<void> {
  const data = await read(() => getStorageEntry(key));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  entry.value = data;
}

async function removeKey(key: string): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteStorageKeys([key]));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  entry.value = null;
  await Promise.all([openDomain(domainId.value), load()]);
}

async function clearDomain(id: string): Promise<void> {
  if (!(await confirm(t("storage_confirm_clear").replace("{d}", domainLabel(id))))) return;
  const data = await write(() => cleanupStorage([id]));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("storage_cleared").replace("{n}", String(data.removed ?? 0)), "ok");
  await load();
}

async function slim(): Promise<void> {
  const data = await write(() => slimStorage());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("storage_slim_done").replace("{n}", String(data.slimmed ?? 0)), "ok");
  await load();
}

async function restore(item: TrashItem): Promise<void> {
  const data = await write(() => restoreTrash(item.token));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("sess_restore_done"), "ok");
  await load();
}

async function removeTrashItem(item: TrashItem): Promise<void> {
  await write(() => deleteTrash(item.token));
  await load();
}

async function exportFile(format: "json" | "zip", sanitize: boolean, scopes: string[] = []): Promise<void> {
  const ok = await write(() => startExport({ format, sanitize, domains: scopes }));
  toast(ok ? t("export_job_started") : String(t("export_job_failed")), ok ? "ok" : "er");
}

async function exportAction(job: ExportJob, download = false): Promise<void> {
  try {
    if (download) await downloadExport(job);
    else await cancelExport(job);
  } catch (error) {
    toast(String(error), "er");
  }
}

function isActiveExport(job: ExportJob): boolean {
  return job.status === "queued" || job.status === "running";
}

function stageLabel(stage: string): string {
  if (stage === "scan") return t("export_job_scan");
  if (stage === "collect") return t("export_job_collect");
  if (stage === "pack") return t("export_job_pack");
  return stage;
}

function jobState(job: ExportJob): string {
  if (job.status === "queued") return t("export_job_queued");
  if (job.status === "running") return `${stageLabel(job.stage)} · ${Math.round(job.progress * 100)}%`;
  if (job.status === "done") return t("export_job_ready");
  if (job.status === "failed") return job.error ? `${t("export_job_failed")}：${job.error}` : t("export_job_failed");
  return t("export_job_cancelled");
}

function jobMeta(job: ExportJob): string {
  if (job.status === "running") {
    if (job.eta_secs != null) return t("export_job_ready_eta", { eta: fmtDuration(job.eta_secs, t) });
    return job.files ? t("export_job_files", { n: job.files, size: fmtSize(job.bytes) }) : "";
  }
  if (job.status === "done") {
    const left = fmtDuration(job.expires_at - Date.now() / 1000, t);
    return left ? `${fmtSize(job.size)} · ${t("export_job_valid", { eta: left })}` : fmtSize(job.size);
  }
  return fmtTs(job.created_at);
}

function readAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const buffer = reader.result as ArrayBuffer;
      const bytes = new Uint8Array(buffer);
      let binary = "";
      for (let i = 0; i < bytes.length; i += 8192) {
        binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
      }
      resolve(btoa(binary));
    };
    reader.onerror = () => reject(reader.error);
    reader.readAsArrayBuffer(file);
  });
}

async function importFile(): Promise<void> {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = ".json,.zip";
  input.onchange = async () => {
    const file = input.files?.[0];
    if (!file) return;
    const isZip = file.name.toLowerCase().endsWith(".zip");
    if (isZip) {
      const b64 = await readAsBase64(file);
      const peek = await read(() => importZip(b64, { peek: true }));
      if (!isOk(peek)) {
        toast(String(peek?.error ?? `HTTP ${peek?.__http}`), "er");
        return;
      }
      importPayload.value = { kind: "zip", b64 };
      importSections.value = peek.sections ?? [];
      importFiles.value = peek.files ?? [];
    } else {
      const text = await file.text();
      let parsed: Record<string, unknown>;
      try {
        parsed = JSON.parse(text);
      } catch {
        toast(t("import_failed"), "er");
        return;
      }
      importPayload.value = { kind: "json", data: parsed };
      importSections.value = sectionsOfPayload(parsed);
      importFiles.value = [];
    }
    for (const key of Object.keys(importStrategies)) delete importStrategies[key];
    for (const section of importSections.value) importStrategies[section] = "overwrite";
    importOpen.value = true;
  };
  input.click();
}

function toggleImportSection(id: string): void {
  importSections.value = importSections.value.includes(id)
    ? importSections.value.filter((item) => item !== id)
    : [...importSections.value, id];
}

async function runImport(): Promise<void> {
  const payload = importPayload.value;
  if (!payload || !importSections.value.length) {
    toast(t("import_nothing"), "er");
    return;
  }
  const options = {
    sections: [...importSections.value],
    strategies: Object.fromEntries(importSections.value.map((id) => [id, importStrategies[id] || "overwrite"])),
  };
  const result = payload.kind === "zip"
    ? await write(() => importZip(payload.b64, options))
    : await write(() => importData(payload.data, options));
  if (!isOk(result)) {
    toast(String(result?.error ?? `HTTP ${result?.__http}`), "er");
    return;
  }
  toast(t("import_done").replace("{n}", String(result.applied?.length ?? 0)), "ok");
  importOpen.value = false;
  importPayload.value = null;
  await load();
}

async function load(): Promise<void> {
  const [storageData, trashData, migrationData] = await Promise.all([
    read(() => getStorage()),
    read(() => getTrash()),
    read(() => getMigrations()),
  ]);
  if (!isOk(storageData)) {
    toast(String(storageData?.error ?? `HTTP ${storageData?.__http}`), "er");
    return;
  }
  overview.value = storageData;
  if (isOk(trashData)) {
    trash.value = trashData.items ?? [];
    retentionDays.value = trashData.retention_days ?? 0;
  }
  if (isOk(migrationData)) {
    migrationReport.value = migrationData.report ?? null;
  }
}

onMounted(() => {
  void load();
  void refreshExportJobs();
});
</script>

<template>
  <div class="page-body">
    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("storage_overview") }}</span>
        <span class="spacer" />
        <span class="muted num storage-total">{{ $t("storage_total") }} {{ fmtSize(overview.total_bytes) }}</span>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button type="button" class="menu-item" :disabled="busy" @click="slim">{{ $t("storage_slim") }}</button>
          <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
          <div class="menu-sep" />
          <button type="button" class="menu-item is-danger" @click="openReset">{{ $t("reset_btn") }}</button>
        </EpMenu>
      </div>
      <div v-if="domains.length" class="p-rows">
        <div v-for="domain in domains" :key="domain.id" class="p-row">
          <div class="p-row-main">
            <span class="truncate">{{ domainLabel(domain.id) }}</span>
            <span class="mono muted domain-id truncate">{{ domain.id }}</span>
          </div>
          <span class="muted num">{{ fmtNum(domain.keys) }}</span>
          <span class="muted num">{{ fmtSize(domain.bytes) }}</span>
          <button type="button" class="btn btn-xs btn-secondary" @click="openDomain(domain.id)">
            {{ $t("storage_browse") }}
          </button>
          <button type="button" class="btn btn-xs btn-ghost" :disabled="busy" @click="clearDomain(domain.id)">
            {{ $t("storage_clear") }}
          </button>
        </div>
      </div>
      <div v-else-if="!loading" class="muted empty-hint">{{ $t("storage_empty") }}</div>
      <div v-if="files.length" class="files-grid">
        <div v-for="dir in files" :key="dir.id" class="file-item">
          <span class="file-label">{{ domainLabel(dir.id) }}</span>
          <span class="muted num">{{ fmtNum(dir.files) }} · {{ fmtSize(dir.bytes) }}</span>
        </div>
      </div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("migration_title") }}</span>
        <span v-if="migrationReport" class="muted num migration-meta">
          {{ triggerLabel(migrationReport.trigger) }} · {{ fmtTs(migrationReport.at) }}
        </span>
        <span class="spacer" />
        <button type="button" class="btn btn-sm btn-secondary" :disabled="busy" @click="migrate">
          {{ $t("migration_run") }}
        </button>
      </div>
      <div v-if="migrationReport" class="p-rows">
        <div v-for="step in migrationReport.steps" :key="step.id" class="p-row">
          <div class="p-row-main">
            <span>{{ stepLabel(step.id) }}</span>
            <span class="mono muted domain-id truncate">{{ step.id }}</span>
          </div>
          <span :class="step.status === 'error' ? 'text-er' : 'muted'">
            {{ $t(step.status === "error" ? "migration_status_error" : "migration_status_ok") }}
          </span>
          <span class="num" :class="step.changed ? 'text-ok' : 'muted'">{{ step.changed }}</span>
          <span class="muted num">{{ fmtTs(step.at) }}</span>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("migration_empty") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("trash_title") }}</span>
        <span v-if="retentionDays" class="muted num trash-hint">
          {{ $t("trash_hint") }} · {{ retentionDays }} {{ $t("trash_days") }}
        </span>
      </div>
      <div v-if="trash.length" class="p-rows">
        <div v-for="item in trash" :key="item.token" class="p-row">
          <span class="mono trash-kind">{{ item.kind }}</span>
          <div class="p-row-main">
            <span class="truncate">{{ item.summary }}</span>
            <span class="muted num trash-sub">{{ fmtTs(item.ts) }} · {{ expiresText(item) }}</span>
          </div>
          <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="restore(item)">
            {{ $t("trash_restore") }}
          </button>
          <button type="button" class="btn btn-xs btn-ghost" :disabled="busy" @click="removeTrashItem(item)">
            {{ $t("del") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("trash_empty") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("backup_title") }}</span>
      </div>
      <div class="row backup-actions">
        <button type="button" class="btn btn-sm btn-secondary" @click="openExport">
          {{ $t("storage_export_scope") }}
        </button>
        <button type="button" class="btn btn-sm btn-secondary" @click="exportFile('json', false)">
          {{ $t("backup_export_data") }}
        </button>
        <button type="button" class="btn btn-sm btn-secondary" @click="exportFile('zip', false)">
          {{ $t("storage_export_full") }}
        </button>
        <button type="button" class="btn btn-sm btn-secondary" @click="exportFile('zip', true)">
          {{ $t("storage_export_san") }}
        </button>
        <button type="button" class="btn btn-sm btn-primary" :disabled="busy" @click="importFile">
          {{ $t("storage_import") }}
        </button>
      </div>
    </section>

    <section v-if="exportJobs.jobs.length" class="list-panel" data-testid="export-jobs">
      <div class="panel-head">
        <span class="panel-title">{{ $t("export_jobs_title") }}</span>
      </div>
      <div class="export-jobs">
        <div v-for="job in exportJobs.jobs" :key="job.id" class="export-job">
          <span class="export-job-icon" :class="`is-${job.status}`">
            <Icon :name="job.status === 'done' ? 'download' : job.status === 'failed' ? 'alert' : 'archive'" :size="15" />
          </span>
          <div class="export-job-main">
            <span class="export-job-name truncate">{{ job.name }}</span>
            <span class="muted num export-job-state truncate">{{ jobState(job) }}</span>
            <div v-if="isActiveExport(job)" class="export-bar">
              <span class="export-bar-fill" :style="{ width: `${Math.round(job.progress * 100)}%` }" />
            </div>
          </div>
          <span class="muted num export-job-meta">{{ jobMeta(job) }}</span>
          <button
            v-if="job.status === 'done'"
            type="button"
            class="btn btn-sm btn-primary"
            :disabled="exportJobs.downloading === job.id"
            @click="exportAction(job, true)"
          >
            {{ exportJobs.downloading === job.id ? $t("export_job_downloading") : $t("export_job_download") }}
          </button>
          <button
            v-else-if="isActiveExport(job)"
            type="button"
            class="btn btn-sm btn-secondary"
            @click="exportAction(job)"
          >
            {{ $t("export_job_cancel") }}
          </button>
          <button v-else type="button" class="btn btn-sm btn-ghost" @click="exportAction(job)">
            {{ $t("export_job_dismiss") }}
          </button>
        </div>
      </div>
    </section>

    <EpModal :open="exportOpen" :title="$t('storage_export_scope')" @close="exportOpen = false">
      <p class="muted reset-hint">{{ $t("storage_export_scope_hint") }}</p>
      <div class="form-grid cols-2">
        <div class="field">
          <label class="field-label">{{ $t("storage_export_format") }}</label>
          <EpSelect
            v-model="exportFormat"
            :options="[{ value: 'json', label: 'JSON' }, { value: 'zip', label: 'ZIP' }]"
          />
        </div>
        <div class="switch-row reset-config">
          <div class="switch-row-text">
            <span class="switch-row-title">{{ $t("storage_export_sanitize") }}</span>
            <span class="switch-row-desc">{{ $t("storage_export_sanitize_hint") }}</span>
          </div>
          <EpSwitch v-model="exportSanitize" :label="$t('storage_export_sanitize')" />
        </div>
      </div>
      <div class="reset-grid export-grid">
        <label v-for="item in exportOptions" :key="item.id" class="ep-check">
          <input
            type="checkbox"
            :checked="exportSelected.includes(item.id)"
            @change="toggleExport(item.id)"
          />
          <span class="truncate">{{ item.label }}</span>
        </label>
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="exportOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="runExport">
          <span v-if="busy" class="spinner" />
          {{ $t("backup_export_data") }}
        </button>
      </template>
    </EpModal>

    <EpModal :open="importOpen" :title="$t('storage_import_preview')" @close="importOpen = false">
      <p class="muted reset-hint">{{ $t("storage_import_preview_hint") }}</p>
      <div v-if="importFiles.length" class="muted import-files">
        {{ $t("storage_import_files") }}: {{ importFiles.join(", ") }}
      </div>
      <div class="import-sections">
        <div v-for="item in importSectionOptions" :key="item.id" class="import-row">
          <label class="ep-check">
            <input
              type="checkbox"
              :checked="importSections.includes(item.id)"
              @change="toggleImportSection(item.id)"
            />
            <span class="truncate">{{ item.label }}</span>
          </label>
          <EpSelect
            :model-value="importStrategies[item.id] || 'overwrite'"
            :options="strategyOptions"
            class="import-strategy"
            @update:model-value="(value: string) => (importStrategies[item.id] = value)"
          />
        </div>
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="importOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy || !importSections.length" @click="runImport">
          <span v-if="busy" class="spinner" />
          {{ $t("storage_import") }}
        </button>
      </template>
    </EpModal>

    <EpModal :open="resetOpen" :title="$t('reset_btn')" @close="resetOpen = false">
      <p class="muted reset-hint">{{ $t("reset_hint") }}</p>
      <div class="field">
        <label class="field-label">{{ $t("reset_mode") }}</label>
        <EpSelect v-model="resetMode" :options="resetModes" />
      </div>
      <div class="reset-grid">
        <label v-for="domain in resetDomains" :key="domain.id" class="ep-check">
          <input
            type="checkbox"
            :checked="resetSelected.includes(domain.id)"
            @change="toggleDomain(domain.id)"
          />
          <span class="truncate">{{ resetDomainLabel(domain.id) }}</span>
        </label>
      </div>
      <div class="switch-row reset-config">
        <div class="switch-row-text">
          <span class="switch-row-title">{{ $t("reset_o_config") }}</span>
          <span class="switch-row-desc">{{ $t("storage_reset_warn") }}</span>
        </div>
        <EpSwitch :model-value="resetConfig" @update:model-value="(value: boolean) => (resetConfig = value)" />
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="resetOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-danger" :disabled="busy" @click="runReset">
          <span v-if="busy" class="spinner" />
          {{ $t("reset_btn") }}
        </button>
      </template>
    </EpModal>

    <EpDrawer
      :open="domainOpen"
      :title="entry ? entry.key : `${$t('storage_keys_title')} · ${domainLabel(domainId)}`"
      width="560px"
      @close="domainOpen = false"
    >
      <div v-if="entry">
        <div class="entry-meta muted num">
          {{ fmtSize(entry.bytes) }}
          <span v-if="entry.truncated">· {{ $t("storage_truncated") }}</span>
        </div>
        <pre class="entry-json mono">{{ entry.value }}</pre>
      </div>
      <div v-else-if="keys.length" class="key-list">
        <button v-for="item in keys" :key="item.key" type="button" class="key-row" @click="openEntry(item.key)">
          <span class="mono truncate">{{ item.key }}</span>
          <span class="muted num">{{ fmtSize(item.bytes) }}</span>
        </button>
      </div>
      <EpEmpty v-else :desc="$t('storage_no_keys')" />
      <template v-if="entry" #footer>
        <button type="button" class="btn btn-secondary" @click="entry = null">{{ $t("back") }}</button>
        <button type="button" class="btn btn-danger" :disabled="busy" @click="removeKey(entry.key)">
          {{ $t("del") }}
        </button>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
.storage-total {
  font-size: 12px;
}

.domain-id {
  font-size: 11px;
}

.trash-kind {
  flex-shrink: 0;
  min-width: 56px;
  font-size: 12px;
}

.trash-sub {
  font-size: 12px;
}

.trash-hint {
  font-size: 11px;
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

.files-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 0 18px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--bd);
}

.file-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
  padding: 8px 2px;
  font-size: 13px;
}

.file-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 500;
}

.backup-actions {
  flex-wrap: wrap;
  margin-top: 10px;
}

.export-grid {
  margin-top: 12px;
}

.import-files {
  margin-bottom: 8px;
  font-size: 12px;
}

.import-sections {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 46vh;
  overflow-y: auto;
}

.import-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.import-row .ep-check {
  flex: 1;
  min-width: 0;
}

.import-strategy {
  width: 150px;
  flex-shrink: 0;
}

.reset-hint {
  margin-bottom: 12px;
  font-size: 12px;
  line-height: 1.7;
}

.reset-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 12px;
  max-height: min(46vh, 360px);
  margin-top: 12px;
  overflow-y: auto;
}

.reset-config {
  margin-top: 8px;
}

.entry-meta {
  margin-bottom: 10px;
  font-size: 12px;
}

.entry-json {
  max-height: 480px;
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

.key-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.key-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border: none;
  border-radius: var(--radius-md);
  background: transparent;
  cursor: pointer;
  text-align: left;
  transition: background-color var(--dur-hover) var(--ease-smooth);
}

.key-row:hover {
  background: var(--accent-soft);
}

.key-row > span:first-child {
  font-size: 12px;
}

@media (max-width: 640px) {
  .reset-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
.export-job {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 2px;
  border-bottom: 1px solid var(--bd);
}

.export-job:last-child {
  border-bottom: 0;
}

.export-job-icon {
  display: inline-grid;
  flex: 0 0 auto;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--accent-soft);
  color: var(--accent);
}

.export-job-icon.is-done {
  background: var(--ok-bg);
  color: var(--ok-c);
}

.export-job-icon.is-failed,
.export-job-icon.is-cancelled {
  background: var(--er-bg);
  color: var(--er-c);
}

.export-job-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 5px;
  min-width: 0;
}

.export-job-name {
  font-size: 13px;
  font-weight: 600;
}

.export-job-state {
  font-size: 12px;
}

.export-bar {
  height: 4px;
  border-radius: var(--radius-pill);
  background: var(--bg-t);
  overflow: hidden;
}

.export-bar-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--accent);
  transition: width 0.4s ease;
}

.export-job-meta {
  flex: 0 0 auto;
  font-size: 12px;
  white-space: nowrap;
}
</style>
