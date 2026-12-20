<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import {
  deleteSkill,
  exportSkills,
  getSkills,
  organizeSkills,
  saveSkill,
  setSkillEnabled,
  type Skill,
  type SkillDraft,
} from "@/api/agent";
import { batchDeleteSkills } from "@/api/ops";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { startAssistantChat } from "@/app/newChat";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import Icon from "@/ui/Icon.vue";
import { downloadJson, pickTextFile } from "@/utils/download";

const { loading, busy, read, write } = useLoader();

const skills = ref<Skill[]>([]);
const query = ref("");
const editorOpen = ref(false);
const previewOpen = ref(false);
const previewSkill = ref<Skill | null>(null);
const editingName = ref("");
const organizing = ref(false);
const starting = ref(false);
const checked = ref<string[]>([]);
const selectMode = ref(false);
const form = reactive({ name: "", description: "", body: "" });

const keyword = computed(() => query.value.trim().toLowerCase());

const shown = computed(() =>
  skills.value.filter((item) =>
    keyword.value
      ? [item.name, item.description, item.body].some((text) => (text ?? "").toLowerCase().includes(keyword.value))
      : true,
  ),
);
const allChecked = computed(() =>
  shown.value.length > 0 && checked.value.length === shown.value.length,
);

function isChecked(name: string): boolean {
  return checked.value.includes(name);
}

function toggleCheck(name: string): void {
  checked.value = checked.value.includes(name)
    ? checked.value.filter((item) => item !== name)
    : [...checked.value, name];
}

function exitSelect(): void {
  selectMode.value = false;
  checked.value = [];
}

function toggleAll(): void {
  checked.value = allChecked.value ? [] : shown.value.map((item) => item.name);
}

async function deleteSelected(): Promise<void> {
  if (!checked.value.length) return;
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => batchDeleteSkills(checked.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  checked.value = [];
  selectMode.value = false;
  await load();
}

function sourceLabel(source: string): string {
  const known = ["builtin", "module", "file", "dashboard"];
  return t(known.includes(source) ? `skills_src_${source}` : "skills_src_module");
}

function openEditor(item?: Skill): void {
  editingName.value = item?.name ?? "";
  form.name = item?.name ?? "";
  form.description = item?.description ?? "";
  form.body = item?.body ?? "";
  editorOpen.value = true;
}

function openPreview(item: Skill): void {
  previewSkill.value = item;
  previewOpen.value = true;
}

async function save(): Promise<void> {
  if (!form.name.trim()) {
    toast(t("skills_name"), "er");
    return;
  }
  const data = await write(() =>
    saveSkill({ name: form.name.trim(), description: form.description.trim(), body: form.body }),
  );
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  editorOpen.value = false;
  await load();
}

async function remove(item: Skill): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteSkill(item.name));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await load();
}

async function toggle(item: Skill, enabled: boolean): Promise<void> {
  const data = await write(() => setSkillEnabled(item.name, enabled));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

async function organize(): Promise<void> {
  if (!(await confirm(t("organize_confirm")))) return;
  organizing.value = true;
  const data = await write(() => organizeSkills());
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
  await load();
}

async function exportAll(): Promise<void> {
  const data = await read(() => exportSkills());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  downloadJson("qvqchat-skills.json", { skills: data.skills ?? [] });
}

async function importFile(): Promise<void> {
  const text = await pickTextFile("application/json,.json");
  if (!text) return;
  let parsed: { skills?: SkillDraft[] };
  try {
    parsed = JSON.parse(text);
  } catch {
    toast(t("skills_import"), "er");
    return;
  }
  const items = Array.isArray(parsed.skills) ? parsed.skills : [];
  let saved = 0;
  for (const item of items) {
    if (!item || !String(item.name ?? "").trim()) continue;
    const data = await write(() =>
      saveSkill({
        name: String(item.name).trim(),
        description: String(item.description ?? ""),
        body: String(item.body ?? ""),
      }),
    );
    if (isOk(data)) saved += 1;
  }
  toast(t("import_done").replace("{n}", String(saved)), "ok");
  await load();
}

async function startAi(): Promise<void> {
  if (starting.value) return;
  starting.value = true;
  try {
    await startAssistantChat(t("skills_ai_prompt"));
  } finally {
    starting.value = false;
  }
}

async function load(): Promise<void> {
  const data = await read(() => getSkills());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  skills.value = data.skills ?? [];
  checked.value = [];
}

onMounted(load);
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(skills.length)) }}</span>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('search_ph')" />
      </div>
      
      <div class="toolbar-end">
      <button type="button" class="btn btn-sm btn-secondary" :disabled="starting" @click="startAi">
        <Icon name="zap" :size="14" />
        {{ $t("skills_ai_create") }}
      </button>
      <button type="button" class="btn btn-sm btn-primary" @click="openEditor()">
        <Icon name="plus" :size="14" />
        {{ $t("skills_add") }}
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
        <button type="button" class="menu-item" @click="importFile">{{ $t("skills_import") }}</button>
        <button type="button" class="menu-item" :disabled="loading" @click="exportAll">
          {{ $t("skills_export") }}
        </button>
        <button v-if="!selectMode" type="button" class="menu-item" @click="selectMode = true">{{ $t("select_mode") }}</button>
        <template v-else>
          <button type="button" class="menu-item" @click="toggleAll">{{ $t(allChecked ? "audit_clear_selection" : "audit_select_page") }}</button>
          <button type="button" class="menu-item is-danger" :disabled="busy || !checked.length" @click="deleteSelected">
            {{ $t("audit_delete_selected") }}{{ checked.length ? ` · ${checked.length}` : "" }}
          </button>
          <button type="button" class="menu-item" @click="exitSelect">{{ $t("select_exit") }}</button>
        </template>
        <div class="menu-sep" />
        <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
      </EpMenu>
      </div>
    </div>

    <div v-if="loading && !skills.length" class="row-list">
      <div v-for="n in 4" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="shown.length" class="row-list">
      <div v-for="item in shown" :key="item.name" class="row-card is-clickable" role="button" tabindex="0" @click="selectMode ? toggleCheck(item.name) : openEditor(item)" @keydown.enter="selectMode ? toggleCheck(item.name) : openEditor(item)">
        <label v-if="selectMode" class="row-check" @click.stop>
          <input type="checkbox" :checked="isChecked(item.name)" @change="toggleCheck(item.name)" />
        </label>
        <div class="row-main">
          <div class="row-title mono truncate" :title="item.name">{{ item.name }}</div>
          <div class="row-sub truncate">{{ item.description }}</div>
        </div>
        <span class="row-meta">{{ sourceLabel(item.source) }}</span>
        <div class="row-actions" @click.stop>
          <EpSwitch
            :model-value="item.enabled"
            :disabled="busy"
            :label="item.name"
            @update:model-value="(value: boolean) => toggle(item, value)"
          />
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button type="button" class="menu-item" @click="openPreview(item)">{{ $t("skills_preview") }}</button>
            <button type="button" class="menu-item" @click="openEditor(item)">{{ $t("edit") }}</button>
            <button type="button" class="menu-item is-danger" :disabled="busy" @click="remove(item)">
              {{ $t("del") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t(keyword ? 'no_matches' : 'skills_empty')" /></div>

    <EpDrawer
      :open="editorOpen"
      :title="editingName ? $t('skills_edit') : $t('skills_add')"
      width="560px"
      @close="editorOpen = false"
    >
      <div class="field">
        <label class="field-label">{{ $t("skills_name") }}</label>
        <input v-model="form.name" class="ep-input mono" :disabled="Boolean(editingName)" />
      </div>
      <div class="field">
        <label class="field-label">{{ $t("skills_description") }}</label>
        <input v-model="form.description" class="ep-input" />
      </div>
      <div class="field">
        <label class="field-label">{{ $t("skills_body") }}</label>
        <textarea v-model="form.body" class="ep-input skill-body mono" />
      </div>

      <template #footer>
        <button type="button" class="btn btn-secondary" @click="editorOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="save">
          <span v-if="busy" class="spinner" />
          {{ $t("save") }}
        </button>
      </template>
    </EpDrawer>

    <EpDrawer
      :open="previewOpen"
      :title="previewSkill?.name || $t('skills_preview')"
      width="640px"
      @close="previewOpen = false"
    >
      <p class="muted skill-preview-desc">{{ previewSkill?.description }}</p>
      <pre class="skill-preview mono">{{ previewSkill?.body }}</pre>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="previewOpen = false">{{ $t("qvq.action.close") }}</button>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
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

.skill-body {
  min-height: 320px;
  font-size: 13px;
  line-height: 1.7;
}

.skill-preview-desc {
  margin-bottom: 10px;
  font-size: 13px;
}

.skill-preview {
  max-height: 60vh;
  margin: 0;
  padding: 14px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
  overflow: auto;
}
</style>
