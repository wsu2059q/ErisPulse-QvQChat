<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, reactive, ref } from "vue";

import {
  bindPersona,
  deletePersona,
  getPersonas,
  getTools,
  savePersona,
  tryPersona,
  type Persona,
  type PersonaExample,
  type ToolInfo,
} from "@/api/agent";
import { api } from "@/api/client";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { startAssistantChat } from "@/app/newChat";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpModal from "@/ui/EpModal.vue";
import EpSelect from "@/ui/EpSelect.vue";
import Icon from "@/ui/Icon.vue";
import TagInput from "@/ui/TagInput.vue";

interface SessionRow {
  chat_key: string;
  name?: string;
  preview?: string;
}

interface AccountRow {
  account: string;
  platforms?: string[];
}

interface SessionsPayload {
  sessions?: SessionRow[];
  accounts?: {
    adapters?: { platform?: string }[];
    accounts?: AccountRow[];
  };
}

const EMPTY_FORM = {
  id: "",
  name: "",
  nickname: "",
  owner_title: "",
  avatar: "",
  system: "",
  prefill: "",
  tools: [] as string[],
  opening: "",
  catchphrases: "",
  banned: "",
  examples: "",
  emoji_density: "",
  verbosity: "",
  formality: "",
  temperature: "",
  max_tokens: "",
};

const STYLE_LEVELS: Record<"emoji_density" | "verbosity" | "formality", { value: string; label: string }[]> = {
  emoji_density: [
    { value: "low", label: "low" },
    { value: "medium", label: "medium" },
    { value: "high", label: "high" },
  ],
  verbosity: [
    { value: "concise", label: "concise" },
    { value: "balanced", label: "balanced" },
    { value: "detailed", label: "detailed" },
  ],
  formality: [
    { value: "casual", label: "casual" },
    { value: "neutral", label: "neutral" },
    { value: "formal", label: "formal" },
  ],
};

const { loading, busy, read, write } = useLoader();

const personas = ref<Persona[]>([]);
const bindings = ref<Record<string, string>>({});
const sessions = ref<SessionRow[]>([]);
const accounts = ref<AccountRow[]>([]);
const platforms = ref<string[]>([]);
const tools = ref<ToolInfo[]>([]);
const query = ref("");
const starting = ref(false);

const editorOpen = ref(false);
const bindOpen = ref(false);
const editingId = ref("");
const form = reactive({ ...EMPTY_FORM });
const bindKey = ref("");
const bindTarget = ref("");
const tryOpen = ref(false);
const tryId = ref("");
const tryText = ref("");
const tryReply = ref("");
const tryBusy = ref(false);

const keyword = computed(() => query.value.trim().toLowerCase());

const shown = computed(() =>
  personas.value.filter((item) =>
    keyword.value
      ? [item.id, item.name, item.system].some((text) => (text ?? "").toLowerCase().includes(keyword.value))
      : true,
  ),
);

const bindRows = computed(() =>
  Object.entries(bindings.value).map(([key, persona]) => ({
    key,
    persona,
    name: personas.value.find((item) => item.id === persona)?.name ?? persona,
  })),
);

const personaOptions = computed(() =>
  personas.value.map((item) => ({ value: item.id, label: `${item.name} (${item.id})` })),
);

const toolOptions = computed(() => tools.value.map((item) => item.name));

const sessionOptions = computed(() => {
  const options = new Map<string, string>();
  for (const item of sessions.value) {
    if (!item.chat_key) continue;
    const name = item.name ? `${item.name} · ` : "";
    options.set(item.chat_key, `${t("bind_level_session")} · ${name}${item.chat_key}`);
  }
  for (const account of accounts.value) {
    if (!account.account) continue;
    const key = `@${account.account}`;
    if (options.has(key)) continue;
    const suffix = account.platforms?.length ? ` · ${account.platforms.join(", ")}` : "";
    options.set(key, `${t("bind_level_account")} · ${key}${suffix}`);
  }
  for (const platform of platforms.value) {
    if (!platform) continue;
    const key = `${platform}:*`;
    if (options.has(key)) continue;
    options.set(key, `${t("bind_level_platform")} · ${key}`);
  }
  for (const [key, personaId] of Object.entries(bindings.value)) {
    if (!key || options.has(key)) continue;
    const name = personas.value.find((item) => item.id === personaId)?.name ?? personaId;
    options.set(key, `${key} · ${name}`);
  }
  return [...options].map(([value, label]) => ({ value, label }));
});

function bindCount(id: string): number {
  return Object.values(bindings.value).filter((value) => value === id).length;
}

function stateKey(item: Persona): string {
  if (item.builtin && item.modified) return "personas_modified";
  if (item.builtin) return "personas_builtin";
  return "";
}

function modelParams(item: Persona): string {
  const bits: string[] = [];
  if (item.temperature != null) bits.push(`T ${item.temperature}`);
  if (item.max_tokens != null) bits.push(`max ${item.max_tokens}`);
  return bits.join(" · ");
}

function lines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function examplesToText(list: PersonaExample[]): string {
  return list.map((item) => `用户: ${item.user}\n助手: ${item.assistant}`).join("\n\n");
}

function textToExamples(text: string): PersonaExample[] {
  const out: PersonaExample[] = [];
  for (const block of text.split(/\n\s*\n/)) {
    const match = /用户[:：]\s*([\s\S]*?)\n\s*助[手理][:：]\s*([\s\S]*)/.exec(block.trim());
    if (match) out.push({ user: (match[1] ?? "").trim(), assistant: (match[2] ?? "").trim() });
  }
  return out;
}

function openEditor(item?: Persona): void {
  editingId.value = item?.id ?? "";
  Object.assign(form, { ...EMPTY_FORM, tools: [] });
  if (item) {
    form.id = item.id;
    form.name = item.name;
    form.nickname = item.nickname;
    form.owner_title = item.owner_title;
    form.avatar = item.avatar;
    form.system = item.system;
    form.prefill = item.prefill;
    form.tools = [...(item.tools ?? [])];
    form.opening = item.opening.join("\n");
    form.catchphrases = item.catchphrases.join("\n");
    form.banned = item.banned_words.join("\n");
    form.examples = examplesToText(item.examples);
    form.emoji_density = item.style.emoji_density ?? "";
    form.verbosity = item.style.verbosity ?? "";
    form.formality = item.style.formality ?? "";
    form.temperature = item.temperature != null ? String(item.temperature) : "";
    form.max_tokens = item.max_tokens != null ? String(item.max_tokens) : "";
  }
  editorOpen.value = true;
}

async function save(): Promise<void> {
  const payload: Record<string, unknown> = {
    id: editingId.value || form.id || "",
    name: form.name.trim(),
    nickname: form.nickname.trim(),
    owner_title: form.owner_title.trim(),
    avatar: form.avatar.trim(),
    system: form.system,
    prefill: form.prefill.trim(),
    tools: form.tools.length ? form.tools : null,
    opening: lines(form.opening),
    catchphrases: lines(form.catchphrases),
    banned_words: lines(form.banned),
    examples: textToExamples(form.examples),
    style: {
      emoji_density: form.emoji_density,
      verbosity: form.verbosity,
      formality: form.formality,
    },
    temperature: form.temperature === "" ? null : Number(form.temperature),
    max_tokens: form.max_tokens === "" ? null : Number(form.max_tokens),
  };
  const data = await write(() => savePersona(payload));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  editorOpen.value = false;
  await load();
}

async function remove(item: Persona): Promise<void> {
  const reset = Boolean(item.builtin);
  if (!(await confirm(t(reset ? "personas_reset" : "confirm_del")))) return;
  const data = await write(() => deletePersona(item.id));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t(reset ? "personas_reset" : "deleted"), "ok");
  await load();
}

function openBind(persona = ""): void {
  bindKey.value = "";
  bindTarget.value = persona;
  bindOpen.value = true;
}

function openTry(item: Persona): void {
  tryId.value = item.id;
  tryText.value = "";
  tryReply.value = "";
  tryOpen.value = true;
}

async function runTry(): Promise<void> {
  if (!tryText.value.trim() || tryBusy.value) return;
  tryBusy.value = true;
  tryReply.value = "";
  try {
    const data = await tryPersona(tryId.value, tryText.value.trim());
    if (!isOk(data)) {
      toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
      return;
    }
    tryReply.value = String(data.reply ?? "");
  } finally {
    tryBusy.value = false;
  }
}

async function submitBind(): Promise<void> {
  if (!bindKey.value.trim()) {
    toast(t("bind_need_target"), "er");
    return;
  }
  const data = await write(() => bindPersona(bindKey.value.trim(), bindTarget.value));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  bindOpen.value = false;
  await load();
}

async function unbind(key: string): Promise<void> {
  await write(() => bindPersona(key, ""));
  toast(t("bind_removed"), "ok");
  await load();
}

async function load(): Promise<void> {
  const data = await read(() => getPersonas());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  personas.value = data.personas ?? [];
  bindings.value = data.bindings ?? {};
}

async function loadSessions(): Promise<void> {
  const data = await api<SessionsPayload>("/api/qvq/sessions");
  if (!isOk(data)) return;
  sessions.value = data.sessions ?? [];
  accounts.value = data.accounts?.accounts ?? [];
  platforms.value = (data.accounts?.adapters ?? [])
    .map((item) => item.platform ?? "")
    .filter(Boolean);
}

async function loadTools(): Promise<void> {
  const data = await getTools();
  if (isOk(data)) tools.value = data.tools ?? [];
}

async function startAi(): Promise<void> {
  if (starting.value) return;
  starting.value = true;
  try {
    await startAssistantChat(t("personas_ai_prompt"));
  } finally {
    starting.value = false;
  }
}

onMounted(() => {
  void load();
  void loadSessions();
  void loadTools();
});
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ $t("items_count").replace("{n}", String(personas.length)) }}</span>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('search_ph')" />
      </div>
      
      <div class="toolbar-end">
      <button type="button" class="btn btn-sm btn-secondary" :disabled="starting" @click="startAi">
        <Icon name="zap" :size="14" />
        {{ $t("personas_ai_create") }}
      </button>
      <button type="button" class="btn btn-sm btn-primary" @click="openEditor()">
        <Icon name="plus" :size="14" />
        {{ $t("personas_new") }}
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

    <div v-if="loading && !personas.length" class="row-list">
      <div v-for="n in 4" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <div v-else-if="shown.length" class="row-list">
      <div v-for="item in shown" :key="item.id" class="row-card is-clickable" role="button" tabindex="0" @click="openEditor(item)" @keydown.enter="openEditor(item)">
        <div class="row-main">
          <div class="row-title truncate" :title="item.name">{{ item.name }}</div>
          <div class="row-sub mono truncate">{{ item.id }}</div>
          <div v-if="modelParams(item)" class="row-sub num">{{ modelParams(item) }}</div>
        </div>
        <span v-if="bindCount(item.id)" class="chip">
          {{ $t("bind_count") }} {{ bindCount(item.id) }}
        </span>
        <span class="row-meta">{{ stateKey(item) ? $t(stateKey(item)) : "—" }}</span>
        <div class="row-actions" @click.stop>
          <EpMenu>
            <template #trigger="{ toggle }">
              <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                <Icon name="more" :size="16" />
              </button>
            </template>
            <button type="button" class="menu-item" @click="openTry(item)">{{ $t("persona_try") }}</button>
            <button type="button" class="menu-item" @click="openEditor(item)">{{ $t("edit") }}</button>
            <button type="button" class="menu-item" @click="openBind(item.id)">{{ $t("persona_add_bind") }}</button>
            <div class="menu-sep" />
            <button
              type="button"
              class="menu-item"
              :class="{ 'is-danger': !item.builtin }"
              :disabled="busy"
              @click="remove(item)"
            >
              {{ item.builtin ? $t("personas_reset") : $t("del") }}
            </button>
          </EpMenu>
        </div>
      </div>
    </div>
    <div v-else class="row-empty"><EpEmpty :desc="$t(keyword ? 'no_matches' : 'personas_empty')" /></div>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("bind_mgmt") }}</span>
        <span class="spacer" />
        <button type="button" class="btn btn-sm btn-secondary" @click="openBind()">
          <Icon name="plus" :size="14" />
          {{ $t("persona_add_bind") }}
        </button>
      </div>
      <p class="panel-hint muted">{{ $t("bind_tiers_hint") }}</p>
      <div v-if="bindRows.length" class="bind-rows">
        <div v-for="row in bindRows" :key="row.key" class="bind-row">
          <code class="mono truncate bind-key">{{ row.key }}</code>
          <span class="bind-persona truncate">{{ row.name }}</span>
          <button type="button" class="btn btn-xs btn-ghost" :disabled="busy" @click="unbind(row.key)">
            {{ $t("unbind") }}
          </button>
        </div>
      </div>
      <EpEmpty v-else :desc="$t('bind_none')" />
    </section>

    <EpDrawer :open="editorOpen" :title="editingId ? $t('personas_edit') : $t('personas_new')" width="560px" @close="editorOpen = false">
      <div class="persona-form">
      <div class="form-grid cols-2">
        <div class="field" v-if="!editingId">
          <label class="field-label">{{ $t("personas_pid") }}</label>
          <input v-model="form.id" class="ep-input mono" :placeholder="$t('personas_pid')" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("personas_pname") }}</label>
          <input v-model="form.name" class="ep-input" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("personas_nickname") }}</label>
          <input v-model="form.nickname" class="ep-input" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("personas_owner_title") }}</label>
          <input v-model="form.owner_title" class="ep-input" :placeholder="$t('personas_owner_ph')" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("personas_avatar") }}</label>
          <input v-model="form.avatar" class="ep-input mono" />
        </div>
      </div>

      <div class="field">
        <label class="field-label">{{ $t("personas_system") }}</label>
        <textarea v-model="form.system" class="ep-input persona-system" />
      </div>

      <div class="field">
        <label class="field-label">{{ $t("personas_prefill") }}</label>
        <input v-model="form.prefill" class="ep-input" :placeholder="$t('personas_prefill_hint')" />
      </div>

      <div class="field">
        <label class="field-label">{{ $t("personas_tools") }}</label>
        <TagInput
          v-model="form.tools"
          :options="toolOptions"
          :aria-label="$t('personas_tools')"
          :placeholder="$t('personas_tools_add')"
        />
        <span class="field-desc">{{ $t("personas_tools_hint") }}</span>
      </div>

      <div class="form-grid cols-2">
        <div class="field">
          <label class="field-label">{{ $t("personas_catchphrases") }}</label>
          <textarea v-model="form.catchphrases" class="ep-input" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("personas_banned") }}</label>
          <textarea v-model="form.banned" class="ep-input" />
        </div>
      </div>

      <div class="field">
        <label class="field-label">{{ $t("personas_examples") }}</label>
        <textarea v-model="form.examples" class="ep-input mono" :placeholder="$t('personas_examples_hint')" />
      </div>

      <div class="field">
        <label class="field-label">{{ $t("personas_behavior") }}</label>
        <div class="style-row">
          <div class="field">
            <span class="field-desc">emoji_density</span>
            <EpSelect v-model="form.emoji_density" :options="STYLE_LEVELS.emoji_density" placeholder="—" clearable />
          </div>
          <div class="field">
            <span class="field-desc">verbosity</span>
            <EpSelect v-model="form.verbosity" :options="STYLE_LEVELS.verbosity" placeholder="—" clearable />
          </div>
          <div class="field">
            <span class="field-desc">formality</span>
            <EpSelect v-model="form.formality" :options="STYLE_LEVELS.formality" placeholder="—" clearable />
          </div>
        </div>
      </div>

      <div class="field">
        <label class="field-label">{{ $t("personas_model_params") }}</label>
        <div class="row">
          <input v-model="form.temperature" type="number" step="0.1" min="0" class="ep-input" :placeholder="$t('models_temp')" />
          <input v-model="form.max_tokens" type="number" min="0" class="ep-input" :placeholder="$t('personas_follow_model')" />
        </div>
        <div class="field-desc">{{ $t("personas_model_hint") }}</div>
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

    <EpModal :open="tryOpen" :title="$t('persona_try')" @close="tryOpen = false">
      <p class="muted reset-hint">{{ $t("persona_try_hint") }}</p>
      <div class="field">
        <label class="field-label">{{ $t("persona_try") }}</label>
        <textarea v-model="tryText" class="ep-input persona-try-input" :placeholder="$t('persona_try_ph')" />
      </div>
      <div v-if="tryReply" class="persona-try-reply">{{ tryReply }}</div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="tryOpen = false">{{ $t("qvq.action.close") }}</button>
        <button type="button" class="btn btn-primary" :disabled="tryBusy || !tryText.trim()" @click="runTry">
          <span v-if="tryBusy" class="spinner" />
          {{ $t("persona_try_send") }}
        </button>
      </template>
    </EpModal>

    <EpModal :open="bindOpen" :title="$t('persona_add_bind')" @close="bindOpen = false">
      <div class="field">
        <label class="field-label">{{ $t("bind_key_col") }}</label>
        <EpSelect
          :model-value="sessions.some((item) => item.chat_key === bindKey) ? bindKey : ''"
          :options="sessionOptions"
          :placeholder="$t('bind_key_col')"
          searchable
          @update:model-value="(value: string) => (bindKey = value)"
        />
        <input v-model="bindKey" class="ep-input mono" :placeholder="$t('bind_hint')" />
        <div class="field-desc">{{ $t("bind_inherit_hint") }}</div>
      </div>
      <div class="field">
        <label class="field-label">{{ $t("plat_persona") }}</label>
        <EpSelect v-model="bindTarget" :options="personaOptions" clearable />
      </div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="bindOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="submitBind">
          <span v-if="busy" class="spinner" />
          {{ $t("bind_btn") }}
        </button>
      </template>
    </EpModal>
  </div>
</template>

<style scoped>
.persona-try-input {
  min-height: 96px;
}

.persona-try-reply {
  margin-top: 12px;
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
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

.panel-hint {
  margin: 6px 0 12px;
  font-size: 12px;
  line-height: 1.7;
}

.bind-rows {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bind-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border-radius: var(--radius-md);
  background: var(--bg-t);
  box-shadow: inset 0 1px 0 var(--card-highlight);
}

.bind-key {
  flex: 1;
  min-width: 0;
  font-size: 12.5px;
}

.bind-persona {
  flex-shrink: 0;
  font-size: 13px;
}

.persona-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.style-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.persona-system {
  min-height: 140px;
}

@media (max-width: 640px) {
  .style-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
