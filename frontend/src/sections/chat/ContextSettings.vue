<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { api } from "@/api/client";
import { confirm } from "@/app/confirm";
import { t } from "@/i18n";
import EpSelect from "@/ui/EpSelect.vue";
import TagInput from "@/ui/TagInput.vue";
import { state } from "./store";

export interface ContextForm {
  context_mode: string;
  context_sources: string[];
  context_share_accounts: string;
  context_share_private_in_groups: string;
  context_memory_write: string;
  context_history_tokens: number | "";
  group_greeting_mode: string;
  group_greeting_prompt: string;
  welcome_members: string;
}
const props = defineProps<{ model: ContextForm; chatKey: string; group: boolean }>();
const effective = ref<{ mode: string; share_private_in_groups: boolean; history_tokens: number }>();
const modes = computed(() => [{ value: "", label: t("budget_follow") }, ...["independent", "personal", "linked"].map(value => ({ value, label: t(`context_mode_${value}`) }))]);
const switches = computed(() => [{ value: "", label: t("budget_follow") }, { value: "on", label: t("context_allow") }, { value: "off", label: t("context_block") }]);
const greetings = computed(() => [{ value: "", label: t("budget_follow") }, ...["ai", "plain", "off"].map(value => ({ value, label: t(`greeting_mode_${value}`) }))]);
const sourceOptions = computed(() =>
  state.sessions.map((item) => item.chat_key).filter((key) => key && key !== props.chatKey),
);
async function choosePrivate(value: string): Promise<void> {
  if (value === "on" && props.model.context_share_private_in_groups !== "on" && !(await confirm(t("context_private_confirm")))) return;
  props.model.context_share_private_in_groups = value;
}
watch(() => props.chatKey, async key => {
  if (!key) return;
  const result = await api<{ context: NonNullable<typeof effective.value>; greeting_stored?: { group_greeting_mode?: string; group_greeting_prompt?: string; welcome_members?: boolean | null } }>(`/api/qvq/session/context?chat_key=${encodeURIComponent(key)}`);
  if (key === props.chatKey && result.__http === 200) {
    effective.value = result.context;
    if (props.group && result.greeting_stored) {
      props.model.group_greeting_mode = result.greeting_stored.group_greeting_mode || "";
      props.model.group_greeting_prompt = result.greeting_stored.group_greeting_prompt || "";
      props.model.welcome_members = result.greeting_stored.welcome_members == null ? "" : result.greeting_stored.welcome_members ? "on" : "off";
    }
  }
}, { immediate: true });
</script>

<template>
  <section class="context-settings">
    <div class="cfg-title">{{ $t('context_settings') }}</div>
    <p class="muted">{{ $t('context_privacy_hint') }}</p>
    <p v-if="effective" class="muted">{{ $t('context_current') }} · {{ $t(`context_mode_${effective.mode}`) }}</p>
    <label class="field"><span class="field-label">{{ $t('context_mode') }}</span><EpSelect v-model="model.context_mode" :options="modes" /></label>
    <div class="field"><span class="field-label">{{ $t('context_sources') }}</span><TagInput v-model="model.context_sources" :options="sourceOptions" :placeholder="$t('context_sources')" :aria-label="$t('context_sources')" /><span class="field-desc">{{ $t('context_sources_hint') }}</span></div>
    <div class="context-grid">
      <label class="field"><span class="field-label">{{ $t('context_accounts') }}</span><EpSelect v-model="model.context_share_accounts" :options="switches" /></label>
      <label class="field"><span class="field-label">{{ $t('context_private_group') }}</span><EpSelect :model-value="model.context_share_private_in_groups" :options="switches" @update:model-value="choosePrivate" /></label>
      <label class="field"><span class="field-label">{{ $t('context_memory_write') }}</span><EpSelect v-model="model.context_memory_write" :options="switches" /></label>
      <label class="field"><span class="field-label">{{ $t('context_history') }}</span><input v-model.number="model.context_history_tokens" class="ep-input" type="number" min="0" :placeholder="String(effective?.history_tokens ?? '')" /><span class="field-desc">{{ $t('context_history_hint') }}</span></label>
    </div>
    <template v-if="group">
      <div class="cfg-title">{{ $t('greeting_settings') }}</div>
      <div class="context-grid"><label class="field"><span class="field-label">{{ $t('greeting_mode') }}</span><EpSelect v-model="model.group_greeting_mode" :options="greetings" /></label><label class="field"><span class="field-label">{{ $t('greeting_members') }}</span><EpSelect v-model="model.welcome_members" :options="switches" /></label></div>
      <label class="field"><span class="field-label">{{ $t('greeting_guidance') }}</span><textarea v-model="model.group_greeting_prompt" class="ep-input" rows="3" /></label>
    </template>
  </section>
</template>

<style scoped>
.context-settings { padding: 16px 0; display: grid; gap: 12px; }
.context-settings p { font-size: 12px; line-height: 1.6; margin: 0; }
.context-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
@media (max-width: 600px) { .context-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
