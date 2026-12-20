<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { api } from "@/api/client";
import { t } from "@/i18n";
import EpSelect from "@/ui/EpSelect.vue";

export interface BudgetForm {
  budget_override: string;
  budget_profile: string;
  budget_behaviors: string[] | null;
  budget_history_turns: number | "";
  budget_history_tokens: number | "";
  budget_output_tokens: number | "";
}
const props = defineProps<{ model: BudgetForm; chatKey: string }>();
const effective = ref<{ enabled: boolean; source: string; preset: string; behaviors: string[]; history_turns: number; history_tokens: number; output_tokens: number }>();
const presets = ref<Record<string, string[]>>({});
const behaviors = ref<string[]>([]);
const error = ref("");
const modes = computed(() => [{ value: "", label: t("budget_follow") }, { value: "on", label: t("budget_on") }, { value: "off", label: t("budget_off") }]);
const profiles = computed(() => [{ value: "", label: t("budget_follow") }, ...["balanced", "economy", "continuous", "custom"].map((value) => ({ value, label: t(`budget_preset_${value}`) }))]);
const selectedBehaviors = computed(() => {
  const profile = props.model.budget_profile || effective.value?.preset || "economy";
  return profile === "custom" ? props.model.budget_behaviors ?? effective.value?.behaviors ?? presets.value.custom ?? [] : presets.value[profile] ?? [];
});
function toggle(name: string): void {
  const next = new Set(selectedBehaviors.value);
  if (next.has(name)) next.delete(name); else next.add(name);
  props.model.budget_profile = "custom";
  props.model.budget_behaviors = [...next];
}
watch(() => props.chatKey, async (key) => {
  if (!key) return;
  try {
    const data = await api<{ budget: NonNullable<typeof effective.value>; presets: Record<string, string[]>; behaviors: string[] }>(`/api/qvq/session/budget?chat_key=${encodeURIComponent(key)}`);
    if (key !== props.chatKey) return;
    if (data.__http !== 200) throw new Error(String(data.error || `HTTP ${data.__http}`));
    effective.value = data.budget;
    presets.value = data.presets;
    behaviors.value = data.behaviors;
    error.value = "";
  } catch (err) { error.value = String(err); }
}, { immediate: true });
</script>

<template>
  <section class="budget-settings">
    <div class="cfg-title">{{ $t("budget_settings") }}</div>
    <p v-if="effective" class="muted">{{ $t("budget_current") }} · {{ $t(effective.enabled ? `budget_source_${effective.source}` : 'budget_off') }} · {{ $t(`budget_preset_${effective.preset}`) }}</p>
    <p v-if="error" class="text-er" role="status">{{ error }}</p>
    <div class="budget-fields"><label class="field"><span class="field-label">{{ $t("budget_mode") }}</span><EpSelect v-model="model.budget_override" :options="modes" /></label><label class="field"><span class="field-label">{{ $t("budget_preset") }}</span><EpSelect v-model="model.budget_profile" :options="profiles" /></label></div>
    <p class="muted">{{ $t("budget_behavior_hint") }}</p>
    <label v-for="behavior in behaviors" :key="behavior" class="behavior-row"><input type="checkbox" :checked="selectedBehaviors.includes(behavior)" @change="toggle(behavior)" /><span>{{ $t(`budget_behavior_${behavior}`) }}</span></label>
    <div class="budget-fields"><label class="field"><span class="field-label">{{ $t("budget_turns") }}</span><input v-model.number="model.budget_history_turns" class="ep-input" type="number" min="0" :placeholder="String(effective?.history_turns ?? '')" /></label><label class="field"><span class="field-label">{{ $t("budget_history") }}</span><input v-model.number="model.budget_history_tokens" class="ep-input" type="number" min="0" :placeholder="String(effective?.history_tokens ?? '')" /></label><label class="field"><span class="field-label">{{ $t("budget_output") }}</span><input v-model.number="model.budget_output_tokens" class="ep-input" type="number" min="0" :placeholder="String(effective?.output_tokens ?? '')" /></label></div>
    <p class="muted">{{ $t("budget_limit_hint") }}</p>
  </section>
</template>

<style scoped>
.budget-settings { padding: 16px 0; }
.budget-settings p { font-size: 12px; line-height: 1.6; }
.budget-fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.behavior-row { display: flex; align-items: center; gap: 10px; padding: 7px 0; font-size: 12px; }
@media (max-width: 600px) { .budget-fields { grid-template-columns: minmax(0, 1fr); } }
</style>
