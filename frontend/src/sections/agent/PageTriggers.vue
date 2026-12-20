<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import { getPersonas, type Persona } from "@/api/agent";
import {
  deleteTrigger,
  getTriggers,
  previewTrigger,
  saveTrigger,
  toggleTrigger,
  type Trigger,
  type TriggerRun,
} from "@/api/triggers";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpSelect from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import Icon from "@/ui/Icon.vue";
import TagInput from "@/ui/TagInput.vue";
import { fmtTs } from "@/utils/format";

const { loading, busy, read, write } = useLoader();

const triggers = ref<Trigger[]>([]);
const runs = ref<TriggerRun[]>([]);
const personas = ref<Persona[]>([]);
const editorOpen = ref(false);
const preview = ref<{ prompt: string; context: string } | null>(null);
const previewText = ref("");
const form = reactive({
  id: "",
  name: "",
  kind: "message" as "command" | "message",
  enabled: true,
  command: "",
  aliases: [] as string[],
  keywords: [] as string[],
  regex: "",
  chatKeys: [] as string[],
  prompt: "",
  context: "",
  persona: "",
  model: "",
  persist: false,
  cooldown: 0,
  permission: "all" as "all" | "admin",
});

const kindOptions = computed(() => [
  { value: "message", label: t("triggers_kind_message") },
  { value: "command", label: t("triggers_kind_command") },
]);
const permissionOptions = computed(() => [
  { value: "all", label: t("triggers_permission_all") },
  { value: "admin", label: t("triggers_permission_admin") },
]);
const personaOptions = computed(() => [
  { value: "", label: t("model_s_auto") },
  ...personas.value.map((item) => ({ value: item.id, label: item.name })),
]);

function matchText(item: Trigger): string {
  if (item.kind === "command") return `/${item.command || ""}`;
  const match = item.match ?? {};
  const parts = [];
  if (match.keywords?.length) parts.push(match.keywords.join(" / "));
  if (match.regex) parts.push(`/${match.regex}/`);
  if (match.chat_keys?.length) parts.push(`@ ${match.chat_keys.join(", ")}`);
  return parts.join(" · ") || "—";
}

function runOf(id: string): TriggerRun | undefined {
  return runs.value.find((run) => run.trigger_id === id);
}

function openEditor(item?: Trigger): void {
  preview.value = null;
  form.id = item?.id ?? "";
  form.name = item?.name ?? "";
  form.kind = item?.kind ?? "message";
  previewText.value = form.kind === "message" ? t("triggers_preview_sample") : "hello";
  form.enabled = item?.enabled ?? true;
  form.command = item?.command ?? "";
  form.aliases = [...(item?.aliases ?? [])];
  form.keywords = [...(item?.match?.keywords ?? [])];
  form.regex = item?.match?.regex ?? "";
  form.chatKeys = [...(item?.match?.chat_keys ?? [])];
  form.prompt = item?.prompt ?? "";
  form.context = item?.context ?? "";
  form.persona = item?.persona ?? "";
  form.model = item?.model ?? "";
  form.persist = item?.persist ?? false;
  form.cooldown = item?.cooldown ?? 0;
  form.permission = item?.permission ?? "all";
  editorOpen.value = true;
}

function payload(): Record<string, unknown> {
  return {
    id: form.id || undefined,
    name: form.name.trim(),
    kind: form.kind,
    enabled: form.enabled,
    command: form.kind === "command" ? form.command.trim() : "",
    aliases: form.kind === "command" ? form.aliases : [],
    match: form.kind === "message"
      ? { keywords: form.keywords, regex: form.regex.trim(), chat_keys: form.chatKeys }
      : { keywords: [], regex: "", chat_keys: [] },
    prompt: form.prompt,
    context: form.context,
    persona: form.persona,
    model: form.model.trim(),
    persist: form.persist,
    cooldown: Number(form.cooldown) || 0,
    permission: form.permission,
  };
}

async function load(): Promise<void> {
  const data = await read(() => getTriggers());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  triggers.value = data.triggers ?? [];
  runs.value = data.runs ?? [];
}

async function loadPersonas(): Promise<void> {
  const data = await getPersonas();
  if (isOk(data)) personas.value = data.personas ?? [];
}

async function save(): Promise<void> {
  if (!form.name.trim()) {
    toast(t("skills_name"), "er");
    return;
  }
  const data = await write(() => saveTrigger(payload()));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  editorOpen.value = false;
  await load();
}

async function remove(item: Trigger): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteTrigger(item.id));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await load();
}

async function toggle(item: Trigger, enabled: boolean): Promise<void> {
  const data = await write(() => toggleTrigger(item.id, enabled));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

async function runPreview(): Promise<void> {
  const data = await read(() => previewTrigger({ trigger: payload(), text: previewText.value }));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  preview.value = { prompt: String(data.prompt ?? ""), context: String(data.context ?? "") };
}

onMounted(() => {
  void load();
  void loadPersonas();
});
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(triggers.length)) }}</span>
      <div class="toolbar-end">
        <button type="button" class="btn btn-sm btn-primary" @click="openEditor()">
          <Icon name="plus" :size="14" />
          {{ $t("triggers_add") }}
        </button>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
        </EpMenu>
      </div>
    </div>

    <div v-if="loading && !triggers.length" class="row-list">
      <div v-for="n in 3" :key="n" class="row-card"><div class="row-main"><div class="skeleton skeleton-text" /></div></div>
    </div>
    <div v-else-if="triggers.length" class="row-list">
      <div v-for="item in triggers" :key="item.id" class="row-card">
        <div class="row-main">
          <div class="row-title truncate">
            {{ item.name }}
            <span class="chip trigger-chip">{{ $t(`triggers_kind_${item.kind}`) }}</span>
            <span v-if="item.source?.startsWith('eco:')" class="chip">{{ $t("triggers_eco") }}</span>
          </div>
          <div class="row-sub truncate mono">{{ matchText(item) }}</div>
          <div class="row-sub num">
            {{ $t(`triggers_permission_${item.permission || "all"}`) }}
            <template v-if="item.cooldown"> · {{ $t("triggers_cooldown_short").replace("{n}", String(item.cooldown)) }}</template>
            <template v-if="item.runs_count"> · {{ $t("triggers_runs_short").replace("{n}", String(item.runs_count)) }}</template>
            <template v-if="item.last_formatted"> · {{ item.last_formatted }}</template>
            <span v-if="runOf(item.id)?.status === 'error'" class="text-er"> · {{ $t("task_status_error") }}</span>
          </div>
        </div>
        <div class="row-actions">
          <EpSwitch
            :model-value="item.enabled"
            :label="item.name"
            :disabled="busy"
            @update:model-value="(value) => toggle(item, value)"
          />
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button
              type="button"
              class="menu-item"
              :disabled="item.source?.startsWith('eco:')"
              @click="openEditor(item)"
            >
              {{ $t("edit") }}
            </button>
            <button
              type="button"
              class="menu-item is-danger"
              :disabled="busy || item.source?.startsWith('eco:')"
              @click="remove(item)"
            >
              {{ $t("del") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t('triggers_empty')" /></div>

    <section class="list-panel">
      <div class="panel-head"><span class="panel-title">{{ $t("triggers_runs") }}</span></div>
      <div v-if="runs.length" class="run-rows">
        <div v-for="(run, index) in runs.slice(0, 20)" :key="`${run.trigger_id}-${run.at}-${index}`" class="run-row">
          <span class="run-name truncate">{{ run.name }}</span>
          <span class="run-status" :class="run.status === 'error' ? 'text-er' : 'muted'">
            {{ run.status === "error" ? $t("task_status_error") : $t("task_status_ok") }}
          </span>
          <span class="muted num run-time">{{ run.at_formatted || fmtTs(run.at) }}</span>
          <span class="muted truncate run-error">{{ run.error || run.text }}</span>
        </div>
      </div>
      <div v-else class="muted run-empty">{{ $t("triggers_no_runs") }}</div>
    </section>

    <EpDrawer
      :open="editorOpen"
      :title="form.id ? $t('edit') : $t('triggers_add')"
      width="min(580px, 100vw)"
      @close="editorOpen = false"
    >
      <div class="trigger-form">
        <div class="form-grid cols-2">
          <div class="field">
            <label class="field-label">{{ $t("skills_name") }}</label>
            <input v-model="form.name" class="ep-input" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("triggers_kind") }}</label>
            <EpSelect v-model="form.kind" :options="kindOptions" />
          </div>
        </div>
        <div class="switch-row">
          <span class="switch-row-title">{{ $t("enabled") }}</span>
          <EpSwitch v-model="form.enabled" :label="$t('enabled')" />
        </div>

        <template v-if="form.kind === 'command'">
          <div class="form-grid cols-2">
            <div class="field">
              <label class="field-label">{{ $t("triggers_command") }}</label>
              <input v-model="form.command" class="ep-input mono" placeholder="daily" />
            </div>
            <div class="field">
              <span class="field-label">{{ $t("triggers_aliases") }}</span>
              <TagInput v-model="form.aliases" :placeholder="$t('triggers_aliases_ph')" :aria-label="$t('triggers_aliases')" />
            </div>
          </div>
        </template>
        <template v-else>
          <div class="form-grid cols-2">
            <div class="field">
              <span class="field-label">{{ $t("triggers_keywords") }}</span>
              <TagInput v-model="form.keywords" :placeholder="$t('triggers_keywords_ph')" :aria-label="$t('triggers_keywords')" />
            </div>
            <div class="field">
              <label class="field-label">{{ $t("triggers_regex") }}</label>
              <input v-model="form.regex" class="ep-input mono" placeholder="^日报" />
            </div>
          </div>
          <div class="field">
            <span class="field-label">{{ $t("triggers_chat_keys") }}</span>
            <TagInput v-model="form.chatKeys" :placeholder="$t('triggers_chat_keys_ph')" :aria-label="$t('triggers_chat_keys')" />
          </div>
        </template>

        <div class="field">
          <label class="field-label">{{ $t("triggers_prompt") }}</label>
          <textarea v-model="form.prompt" class="ep-input trigger-area" :placeholder="$t('triggers_prompt_ph')" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("triggers_context") }}</label>
          <textarea v-model="form.context" class="ep-input trigger-area" :placeholder="$t('triggers_context_ph')" />
          <span class="field-desc mono">{{ $t("triggers_vars") }}</span>
        </div>

        <div class="form-grid cols-2">
          <div class="field">
            <label class="field-label">{{ $t("col_persona") }}</label>
            <EpSelect v-model="form.persona" :options="personaOptions" clearable />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("task_model") }}</label>
            <input v-model="form.model" class="ep-input mono" placeholder="provider:model" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("triggers_permission") }}</label>
            <EpSelect v-model="form.permission" :options="permissionOptions" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("triggers_cooldown") }}</label>
            <input v-model.number="form.cooldown" class="ep-input" type="number" min="0" />
          </div>
        </div>
        <div class="switch-row">
          <span class="switch-row-title">{{ $t("triggers_persist") }}</span>
          <EpSwitch v-model="form.persist" :label="$t('triggers_persist')" />
        </div>

        <div class="preview-box">
          <div class="preview-head">
            <span class="field-label">{{ $t("triggers_preview") }}</span>
            <input v-model="previewText" class="ep-input preview-input" :placeholder="$t('triggers_preview_text')" />
            <button type="button" class="btn btn-sm btn-secondary" :disabled="busy" @click="runPreview">
              {{ $t("triggers_preview_run") }}
            </button>
          </div>
          <template v-if="preview">
            <div class="preview-label">{{ $t("triggers_prompt") }}</div>
            <pre class="preview-out">{{ preview.prompt || "—" }}</pre>
            <div class="preview-label">{{ $t("triggers_context") }}</div>
            <pre class="preview-out">{{ preview.context || "—" }}</pre>
          </template>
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
.trigger-chip {
  margin-left: 6px;
}

.trigger-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.trigger-area {
  min-height: 96px;
}

.switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.switch-row-title {
  font-size: 13px;
  font-weight: 500;
}

.preview-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 4px;
  border-top: 1px solid var(--bd);
}

.preview-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.preview-input {
  flex: 1;
  min-width: 160px;
}

.preview-label {
  font-size: 12px;
  color: var(--tx-t);
}

.preview-out {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  font-size: 12px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 160px;
  overflow: auto;
}

.run-rows {
  display: flex;
  flex-direction: column;
  margin-top: 8px;
}

.run-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 2px;
  border-bottom: 1px solid var(--bd);
  font-size: 13px;
}

.run-row:last-child {
  border-bottom: none;
}

.run-name {
  min-width: 120px;
}

.run-time {
  flex-shrink: 0;
  font-size: 12px;
}

.run-error {
  flex: 1;
  min-width: 0;
  font-size: 12px;
}
</style>
