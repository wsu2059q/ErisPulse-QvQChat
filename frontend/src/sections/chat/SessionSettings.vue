<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, reactive, ref, watch } from "vue";

import { api } from "@/api/client";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpModal from "@/ui/EpModal.vue";
import EpSelect, { type SelectOption } from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import TagInput from "@/ui/TagInput.vue";
import { fmtNum } from "@/utils/format";
import { baseChatKey } from "@/utils/chatKey";
import BudgetSettings, { type BudgetForm } from "./BudgetSettings.vue";
import ContextSettings, { type ContextForm } from "./ContextSettings.vue";
import { loadSessions, state } from "./store";

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

interface PolicyForm extends BudgetForm, ContextForm {
  muted: boolean;
  low_token: boolean;
  full_access: boolean;
  priority: string;
  session_budget: number;
  prompt_parts: string[];
}

interface SettingsForm {
  density: string;
  model: string;
  effort: string;
  trigger_mode: string;
  listen_off: boolean;
  manual: boolean;
  persona: string;
}

const policy = reactive<PolicyForm>({
  muted: false,
  low_token: false,
  full_access: false,
  priority: "normal",
  session_budget: 0,
  prompt_parts: [],
  budget_override: "",
  budget_profile: "",
  budget_behaviors: null,
  budget_history_turns: "",
  budget_history_tokens: "",
  budget_output_tokens: "",
  context_mode: "",
  context_sources: [],
  context_share_accounts: "",
  context_share_private_in_groups: "",
  context_memory_write: "",
  context_history_tokens: "",
  group_greeting_mode: "",
  group_greeting_prompt: "",
  welcome_members: "",
});
const settings = reactive<SettingsForm>({
  density: "",
  model: "",
  effort: "",
  trigger_mode: "",
  listen_off: false,
  manual: false,
  persona: "",
});
const membersList = ref<string[]>([]);
const sourcesList = ref<string[]>([]);
const busy = ref(false);

const PROMPT_PART_OPTIONS = [
  "persona", "persona_extra", "capability", "scene", "chat_rules", "identity_note",
  "permission", "summary", "facts", "todo", "profile", "memory", "recall_hint",
  "kb", "skill_full", "skill_list", "inbox_note", "eco_hint", "eco_prompt",
  "media_markers", "roster", "skill_offer", "linked_context", "user_memory", "extra",
];
const usageToday = ref(0);

const previewOpen = ref(false);
const previewBusy = ref(false);
const preview = ref<Record<string, any>>({});

const session = computed(() => state.sessions.find((item) => item.chat_key === state.activeKey));

const priorityOptions: SelectOption[] = [
  { value: "high", label: t("sess_policy_high") },
  { value: "normal", label: t("sess_policy_normal") },
  { value: "low", label: t("sess_policy_low") },
];

const followOption = { value: "", label: t("trigger_follow") };

const densityOptions: SelectOption[] = [
  followOption,
  { value: "detail", label: t("density_detail") },
  { value: "brief", label: t("density_brief") },
];

const triggerOptions: SelectOption[] = [
  followOption,
  { value: "all", label: t("trigger_all") },
  { value: "at_only", label: t("trigger_at") },
  { value: "lurk", label: t("trigger_lurk") },
  { value: "off", label: t("trigger_off") },
];

const modelOptions = computed<SelectOption[]>(() => [
  { value: "", label: t("model_auto") },
  ...state.models.map((item) => ({ value: item.id, label: item.label || item.id })),
]);

const effortOptions: SelectOption[] = [
  { value: "", label: t("effort_auto") },
  { value: "0.3", label: t("effort_s_low") },
  { value: "0.7", label: t("effort_s_mid") },
  { value: "1.0", label: t("effort_s_high") },
];

const personaOptions = computed<SelectOption[]>(() => [
  { value: "", label: t("model_s_auto") },
  ...state.personas.map((item) => ({ value: item.id, label: item.name })),
]);

const budgetLine = computed(() => {
  if (!(usageToday.value > 0)) return t("sess_budget_none");
  const budget = policy.session_budget;
  if (!budget) return t("sess_budget_used_today").replace("{used}", fmtNum(usageToday.value));
  const pct = `${Math.floor((usageToday.value / budget) * 100)}%`;
  return `${t("sess_budget_line")
    .replace("{used}", fmtNum(usageToday.value))
    .replace("{budget}", fmtNum(budget))
    .replace("{pct}", pct)} · ${t("sess_budget_used_today").replace("{used}", fmtNum(usageToday.value))}`;
});

function reset(): void {
  const item = session.value;
  const p = item?.policy ?? {};
  const ui = item?.ui ?? {};
  policy.muted = Boolean(p.muted);
  policy.low_token = Boolean(p.low_token);
  policy.full_access = Boolean(p.full_access);
  policy.priority = String(p.priority ?? "normal");
  policy.session_budget = Number(p.session_budget ?? 0);
  policy.prompt_parts = Array.isArray((p as Record<string, unknown>).prompt_parts)
    ? [...((p as Record<string, unknown>).prompt_parts as string[])]
    : [];
  const budget = p as Record<string, unknown>;
  policy.budget_override = String(budget.budget_override || (p.low_token ? "on" : ""));
  policy.budget_profile = String(budget.budget_profile || "");
  policy.budget_behaviors = budget.budget_behaviors_set ? budget.budget_behaviors as string[] : null;
  policy.budget_history_turns = budget.budget_history_turns_set ? Number(budget.budget_history_turns) : "";
  policy.budget_history_tokens = budget.budget_history_tokens_set ? Number(budget.budget_history_tokens) : "";
  policy.budget_output_tokens = budget.budget_output_tokens_set ? Number(budget.budget_output_tokens) : "";
  policy.context_mode = String(budget.context_mode || "");
  policy.context_sources = Array.isArray(budget.context_sources) ? [...budget.context_sources] as string[] : [];
  const switchValue = (value: unknown): string => value == null ? "" : value ? "on" : "off";
  policy.context_share_accounts = switchValue(budget.context_share_accounts);
  policy.context_share_private_in_groups = switchValue(budget.context_share_private_in_groups);
  policy.context_memory_write = switchValue(budget.context_memory_write);
  policy.context_history_tokens = budget.context_history_tokens == null ? "" : Number(budget.context_history_tokens);
  policy.group_greeting_mode = String(budget.group_greeting_mode || "");
  policy.group_greeting_prompt = String(budget.group_greeting_prompt || "");
  policy.welcome_members = switchValue(budget.welcome_members);
  settings.density = String(ui.density ?? "");
  settings.model = String(ui.model ?? "");
  settings.effort = String(ui.effort ?? "");
  settings.trigger_mode = String(ui.trigger_mode ?? "");
  settings.listen_off = Boolean(item?.listen_off);
  settings.manual = Boolean(item?.manual);
  settings.persona = state.bindings[state.activeKey] ?? "";
  membersList.value = [...(item?.members ?? [])];
  sourcesList.value = [...(item?.sources ?? [])];
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    reset();
    void loadUsage();
  },
  { immediate: true },
);

async function loadUsage(): Promise<void> {
  const key = state.activeKey;
  const data = await api("/api/qvq/usage?days=1&flow=0");
  const day = Array.isArray(data.days) ? data.days[0] : null;
  const byChat = (day?.by_chat ?? {}) as Record<string, number>;
  usageToday.value = Number(byChat[key] ?? 0);
}

async function save(): Promise<void> {
  const key = state.activeKey;
  if (!key || busy.value) return;
  busy.value = true;
  try {
    const results = await Promise.all([
      api("/api/qvq/session/policy", "POST", {
        chat_key: key,
        ...policy,
        low_token: policy.budget_override === "on",
        budget_history_turns: policy.budget_history_turns === "" ? null : policy.budget_history_turns,
        budget_history_tokens: policy.budget_history_tokens === "" ? null : policy.budget_history_tokens,
        budget_output_tokens: policy.budget_output_tokens === "" ? null : policy.budget_output_tokens,
        context_sources: policy.context_sources,
        context_share_accounts: policy.context_share_accounts === "" ? null : policy.context_share_accounts === "on",
        context_share_private_in_groups: policy.context_share_private_in_groups === "" ? null : policy.context_share_private_in_groups === "on",
        context_memory_write: policy.context_memory_write === "" ? null : policy.context_memory_write === "on",
        context_history_tokens: policy.context_history_tokens === "" ? null : policy.context_history_tokens,
        group_greeting_mode: undefined,
        group_greeting_prompt: undefined,
        welcome_members: undefined,
        prompt_parts: policy.prompt_parts.length ? policy.prompt_parts : null,
      }),
      api("/api/qvq/session/settings", "POST", {
        chat_key: key,
        settings: {
          density: settings.density,
          model: settings.model,
          effort: settings.effort,
          trigger_mode: settings.trigger_mode,
          listen_off: settings.listen_off,
          manual: settings.manual,
          members: membersList.value,
        },
      }),
      api("/api/qvq/session/routes", "POST", {
        target: key,
        sources: sourcesList.value,
      }),
    ]);
    if (session.value?.detail_type === "group" && !key.startsWith("sub:")) {
      results.push(await api("/api/qvq/session/policy", "POST", {
        chat_key: baseChatKey(key), group_greeting_mode: policy.group_greeting_mode,
        group_greeting_prompt: policy.group_greeting_prompt,
        welcome_members: policy.welcome_members === "" ? null : policy.welcome_members === "on",
      }));
    }
    const failed = results.find((item) => !isOk(item));
    if (failed) {
      toast(String(failed.error ?? `HTTP ${failed.__http}`), "er");
      return;
    }
    if (settings.persona !== (state.bindings[key] ?? "")) {
      const bound = await api("/api/qvq/personas/bind", "POST", { chat_key: key, persona: settings.persona });
      if (!isOk(bound)) {
        toast(String(bound.error ?? `HTTP ${bound.__http}`), "er");
        return;
      }
    }
    toast(t("settings_saved"), "ok");
    await loadSessions();
    emit("close");
  } finally {
    busy.value = false;
  }
}

async function saveAsDefault(): Promise<void> {
  const data = await api("/api/qvq/settings/defaults", "POST", {
    settings: { density: settings.density, model: settings.model, effort: settings.effort },
  });
  toast(isOk(data) ? t("defaults_saved") : String(data.error ?? `HTTP ${data.__http}`), isOk(data) ? "ok" : "er");
}

async function openPreview(): Promise<void> {
  previewBusy.value = true;
  previewOpen.value = true;
  preview.value = {};
  const data = await api(`/api/qvq/prompt/preview?chat_key=${encodeURIComponent(state.activeKey)}`);
  previewBusy.value = false;
  preview.value = data;
}

const previewParts = computed(() => (Array.isArray(preview.value.debug?.parts) ? preview.value.debug.parts : []) as Array<Record<string, any>>);
const previewChips = computed(() => [
  String(preview.value.persona ?? ""),
  String(preview.value.model ?? ""),
  t("prompt_chars").replace("{n}", String(preview.value.system_chars ?? 0)),
  t("prompt_turns").replace("{n}", String(preview.value.history_turns ?? 0)),
].filter(Boolean));
</script>

<template>
  <EpDrawer :open="open" :title="$t('chat_settings')" top="8vh" bottom="8vh" @close="emit('close')">
    <div class="cfg">
      <section class="cfg-section">
        <div class="cfg-title">{{ $t("sess_policy_priority") }}</div>
        <div class="switch-row">
          <div class="switch-row-text">
            <span class="switch-row-title">{{ $t("sess_policy_muted") }}</span>
          </div>
          <EpSwitch v-model="policy.muted" :label="$t('sess_policy_muted')" />
        </div>
        <BudgetSettings v-if="open" :model="policy" :chat-key="state.activeKey" />
        <ContextSettings v-if="open" :model="policy" :chat-key="state.activeKey" :group="Boolean(session?.detail_type === 'group' && !state.activeKey.startsWith('sub:'))" />
        <div class="switch-row">
          <div class="switch-row-text">
            <span class="switch-row-title">{{ $t("sess_policy_full") }}</span>
          </div>
          <EpSwitch v-model="policy.full_access" :label="$t('sess_policy_full')" />
        </div>
        <div class="cfg-grid">
          <label class="field">
            <span class="field-label">{{ $t("sess_policy_priority") }}</span>
            <EpSelect v-model="policy.priority" :options="priorityOptions" />
          </label>
          <label class="field">
            <span class="field-label">{{ $t("sess_policy_budget") }}</span>
            <input v-model.number="policy.session_budget" class="ep-input" type="number" min="0" />
            <span class="field-desc num">{{ budgetLine }}</span>
          </label>
        </div>
        <div class="field">
          <span class="field-label">{{ $t("sess_inject_order") }}</span>
          <TagInput
            v-model="policy.prompt_parts"
            :options="PROMPT_PART_OPTIONS"
            :placeholder="$t('sess_inject_order_hint')"
            :aria-label="$t('sess_inject_order')"
          />
        </div>
      </section>

      <section class="cfg-section">
        <div class="cfg-title">{{ $t("chat_density") }}</div>
        <div class="cfg-grid">
          <label class="field">
            <span class="field-label">{{ $t("chat_density") }}</span>
            <EpSelect v-model="settings.density" :options="densityOptions" />
          </label>
          <label class="field">
            <span class="field-label">{{ $t("chat_trigger") }}</span>
            <EpSelect v-model="settings.trigger_mode" :options="triggerOptions" />
          </label>
          <label class="field">
            <span class="field-label">{{ $t("chat_model") }}</span>
            <EpSelect v-model="settings.model" :options="modelOptions" searchable />
          </label>
          <label class="field">
            <span class="field-label">{{ $t("chat_effort") }}</span>
            <EpSelect v-model="settings.effort" :options="effortOptions" />
          </label>
        </div>
        <label class="field">
          <span class="field-label">{{ $t("chat_persona_binding") }}</span>
          <EpSelect v-model="settings.persona" :options="personaOptions" searchable clearable />
        </label>
        <div class="switch-row">
          <div class="switch-row-text">
            <span class="switch-row-title">{{ $t("listen_off_toggle") }}</span>
          </div>
          <EpSwitch v-model="settings.listen_off" :label="$t('listen_off_toggle')" />
        </div>
        <div class="switch-row">
          <div class="switch-row-text">
            <span class="switch-row-title">{{ $t("manual_flag") }}</span>
            <span class="switch-row-desc">{{ $t("manual_flag_hint") }}</span>
          </div>
          <EpSwitch v-model="settings.manual" :label="$t('manual_flag')" />
        </div>
        <div class="field">
          <span class="field-label">{{ $t("sess_members") }}</span>
          <TagInput
            v-model="membersList"
            :placeholder="$t('sess_members')"
            :aria-label="$t('sess_members')"
          />
          <span class="field-desc">{{ $t("sess_members_hint") }}</span>
        </div>
        <div class="field">
          <span class="field-label">{{ $t("sess_sources") }}</span>
          <TagInput
            v-model="sourcesList"
            :options="state.sessions.map((item) => item.chat_key).filter((key) => key !== state.activeKey)"
            :placeholder="$t('sess_sources')"
            :aria-label="$t('sess_sources')"
          />
          <span class="field-desc">{{ $t("sess_sources_hint") }}</span>
        </div>
      </section>
    </div>

    <template #footer>
      <button type="button" class="btn btn-ghost" @click="openPreview">{{ $t("prompt_preview") }}</button>
      <button type="button" class="btn btn-ghost" @click="saveAsDefault">{{ $t("save_as_default") }}</button>
      <span class="spacer" />
      <button type="button" class="btn btn-secondary" @click="emit('close')">{{ $t("cancel") }}</button>
      <button type="button" class="btn btn-primary" :disabled="busy" @click="save">
        <span v-if="busy" class="spinner" />
        {{ $t("save") }}
      </button>
    </template>
  </EpDrawer>

  <EpModal :open="previewOpen" :title="$t('prompt_preview')" wide @close="previewOpen = false">
    <div v-if="previewBusy" class="skeleton skeleton-block" />
    <template v-else>
      <div class="row preview-chips">
        <span v-for="(chip, index) in previewChips" :key="index" class="chip">{{ chip }}</span>
      </div>
      <div class="p-rows">
        <div v-for="(part, index) in previewParts" :key="index" class="p-row">
          <span class="mono">{{ part.kind }}</span>
          <span class="spacer" />
          <span class="num muted">{{ part.chars }}</span>
          <span class="muted">{{ part.required ? $t("confirm_yes") : "" }}</span>
        </div>
      </div>
      <textarea class="ep-input mono preview-system" :value="String(preview.system ?? '')" readonly rows="14" />
    </template>
  </EpModal>
</template>

<style scoped>
.cfg {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.cfg-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.cfg-title {
  font-size: 13px;
  font-weight: 600;
}

.cfg-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 640px) {
  .cfg-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.preview-chips {
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.preview-system {
  margin-top: 12px;
}
</style>
