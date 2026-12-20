<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, reactive, ref, watch } from "vue";

import {
  CAPABILITIES,
  EFFORTS,
  detectModel,
  probeModel,
  type Capability,
  type PoolModel,
  type Provider,
  type TriState,
} from "@/api/models";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpSelect from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";

const props = defineProps<{ open: boolean; provider: Provider | null; model: PoolModel | null }>();

const emit = defineEmits<{
  close: [];
  save: [model: PoolModel];
}>();

const { busy, read } = useLoader();
const probing = ref(false);

const CAP_LABELS: Record<string, string> = {
  tool_call: "model_tool_call",
  reasoning: "model_cap_reason",
  vision: "model_cap_vision",
  files: "model_input_pdf",
  video: "model_input_video",
};

/** 全部能力位都取「自动」 */
function autoCaps(): Record<Capability, TriState> {
  return { tool_call: "auto", reasoning: "auto", vision: "auto", files: "auto", video: "auto" };
}

const form = reactive({
  id: "",
  enabled: true,
  context_length: null as number | null,
  max_output_tokens: null as number | null,
  temperature: null as number | null,
  priceIn: null as number | null,
  priceOut: null as number | null,
  reasoning_effort: "",
  prefill: "auto" as TriState,
  notes: "",
  caps: autoCaps(),
});

const effortOptions = computed(() =>
  EFFORTS.map((value) => ({ value, label: value ? t(`qvq.effort.${value}`) : t("model_effort_follow") })),
);

const triOptions = computed(() => [
  { value: "auto", label: t("model_s_auto") },
  { value: "yes", label: t("model_prefill_yes") },
  { value: "no", label: t("model_prefill_no") },
]);

const capRows = computed(() =>
  CAPABILITIES.map((key) => ({ key, label: t(CAP_LABELS[key] ?? key) })),
);

function toNumber(value: unknown): number | null {
  return value === null || value === undefined || value === "" ? null : Number(value);
}

/** 能力位的三态：顶层取值优先，其次 capabilities 里的同名键，都没有为「自动」 */
function triOf(model: PoolModel | null, key: string): TriState {
  const value = model?.[key] ?? model?.capabilities?.[key];
  if (value === undefined || value === null) return "auto";
  return value ? "yes" : "no";
}

function reset(): void {
  const model = props.model;
  form.id = String(model?.id ?? "");
  form.enabled = model ? model.enabled !== false : true;
  form.context_length = toNumber(model?.context_length);
  form.max_output_tokens = toNumber(model?.max_output_tokens);
  form.temperature = toNumber(model?.temperature);
  form.priceIn = toNumber(model?.cost?.input);
  form.priceOut = toNumber(model?.cost?.output);
  form.reasoning_effort = String(model?.reasoning_effort ?? "");
  form.prefill = triOf(model, "prefill_ok");
  form.notes = String(model?.notes ?? "");
  form.caps = Object.fromEntries(CAPABILITIES.map((key) => [key, triOf(model, key)])) as Record<Capability, TriState>;
}

watch(
  () => props.open,
  (open) => {
    if (open) reset();
  },
  { immediate: true },
);

function onNumber(event: Event): number | null {
  return toNumber((event.target as HTMLInputElement).value);
}

async function detect(): Promise<void> {
  const provider = props.provider;
  const modelId = form.id.trim();
  if (!modelId || !provider) return;
  const data = await read(() =>
    detectModel(modelId, { id: provider.id, name: provider.name, base_url: provider.base_url }),
  );
  const meta = data?.meta;
  if (!isOk(data)) {
    toast(String(data?.error ?? ""), "er");
    return;
  }
  if (!meta || !Object.keys(meta).length) {
    toast(t("model_detect_empty"), "wr");
    return;
  }
  if (typeof meta.context_length === "number") form.context_length = meta.context_length;
  if (typeof meta.max_output_tokens === "number") form.max_output_tokens = meta.max_output_tokens;
  for (const key of CAPABILITIES) {
    if (typeof meta[key] === "boolean") form.caps[key] = meta[key] ? "yes" : "no";
  }
  const cost = meta.cost;
  if (cost && typeof cost === "object") {
    const price = cost as Record<string, unknown>;
    if (typeof price.input === "number") form.priceIn = price.input;
    if (typeof price.output === "number") form.priceOut = price.output;
  }
  toast(t("models_detect_done"), "ok");
}

async function save(): Promise<void> {
  const id = form.id.trim();
  if (!id || probing.value) return;
  const next: PoolModel = { ...(props.model ?? {}), id, enabled: form.enabled };
  // 留空的字段不下发，交给保存时的目录补全
  const put = (key: string, value: unknown) => {
    if (value === null || value === "") delete next[key];
    else next[key] = value;
  };
  put("context_length", form.context_length);
  put("max_output_tokens", form.max_output_tokens);
  put("temperature", form.temperature);
  if (form.priceIn === null && form.priceOut === null) delete next.cost;
  else next.cost = { input: form.priceIn ?? 0, output: form.priceOut ?? 0 };
  put("reasoning_effort", form.reasoning_effort);
  put("prefill_ok", form.prefill === "auto" ? null : form.prefill === "yes");
  const legacy = { ...(next.capabilities ?? {}) };
  for (const key of CAPABILITIES) {
    const state = form.caps[key] ?? "auto";
    delete legacy[key];
    if (state !== "auto") next[key] = state === "yes";
    else delete next[key];
  }
  if (Object.keys(legacy).length) next.capabilities = legacy;
  else delete next.capabilities;
  put("notes", form.notes.trim());
  if (!props.model && props.provider?.id) {
    probing.value = true;
    try {
      const data = await probeModel(id, props.provider.id);
      if (isOk(data) && data.ok && Number(data.max_concurrency) > 0) {
        next.max_concurrency = Number(data.max_concurrency);
        toast(t("model_probe_done").replace("{n}", String(next.max_concurrency)), "ok");
      } else {
        toast(String(data?.error ?? t("model_probe_fail")), "wr");
      }
    } catch (e) {
      toast(String(e), "wr");
    } finally {
      probing.value = false;
    }
  }
  emit("save", next);
}
</script>

<template>
  <EpDrawer
    :open="open"
    :busy="probing"
    :title="$t(model ? 'model_edit_title' : 'model_add_title')"
    width="min(520px, 100vw)"
    @close="emit('close')"
  >
    <div class="model-form">
      <div class="field">
        <label class="field-label">{{ $t("prov_model_id") }}</label>
        <div class="model-id-row">
          <input v-model="form.id" class="ep-input" :disabled="Boolean(model)" :spellcheck="false" />
          <button
            v-if="provider"
            type="button"
            class="btn btn-secondary"
            :disabled="busy || !form.id.trim()"
            @click="detect"
          >
            {{ $t("models_detect") }}
          </button>
        </div>
      </div>

      <label class="switch-row">
        <span class="switch-row-text">
          <span class="switch-row-title">{{ $t("model_enabled") }}</span>
        </span>
        <EpSwitch v-model="form.enabled" :label="$t('model_enabled')" />
      </label>

      <div class="form-grid cols-2">
        <label class="field">
          <span class="field-label">{{ $t("model_context") }}</span>
          <input
            type="number"
            class="ep-input"
            min="0"
            :value="form.context_length ?? ''"
            @input="form.context_length = onNumber($event)"
          />
        </label>
        <label class="field">
          <span class="field-label">{{ $t("model_max_output") }}</span>
          <input
            type="number"
            class="ep-input"
            min="0"
            :value="form.max_output_tokens ?? ''"
            @input="form.max_output_tokens = onNumber($event)"
          />
        </label>
        <label class="field">
          <span class="field-label">{{ $t("models_temp") }}</span>
          <input
            type="number"
            class="ep-input"
            min="0"
            max="2"
            step="0.1"
            :value="form.temperature ?? ''"
            @input="form.temperature = onNumber($event)"
          />
        </label>
        <div class="field">
          <span class="field-label">{{ $t("model_effort") }}</span>
          <EpSelect v-model="form.reasoning_effort" :options="effortOptions" />
        </div>
      </div>
      <p class="field-desc">{{ $t("model_effort_hint") }}</p>

      <div class="field">
        <span class="field-label">{{ $t("model_price") }}</span>
        <div class="form-grid cols-2">
          <label class="field">
            <span class="field-desc">{{ $t("model_price_in") }}</span>
            <input
              type="number"
              class="ep-input"
              min="0"
              step="0.01"
              :value="form.priceIn ?? ''"
              @input="form.priceIn = onNumber($event)"
            />
          </label>
          <label class="field">
            <span class="field-desc">{{ $t("model_price_out") }}</span>
            <input
              type="number"
              class="ep-input"
              min="0"
              step="0.01"
              :value="form.priceOut ?? ''"
              @input="form.priceOut = onNumber($event)"
            />
          </label>
        </div>
      </div>

      <div class="field">
        <span class="field-label">{{ $t("model_prefill_ok") }}</span>
        <EpSelect v-model="form.prefill" :options="triOptions" />
        <p class="field-desc">{{ $t("model_prefill_hint") }}</p>
      </div>

      <div class="field">
        <span class="field-label">{{ $t("model_caps") }}</span>
        <div class="model-caps">
          <div v-for="row in capRows" :key="row.key" class="model-cap">
            <span>{{ row.label }}</span>
            <EpSelect v-model="form.caps[row.key]" :options="triOptions" />
          </div>
        </div>
      </div>

      <label class="field">
        <span class="field-label">{{ $t("model_notes") }}</span>
        <input v-model="form.notes" class="ep-input" :placeholder="$t('model_notes_ph')" />
      </label>
    </div>

    <template #footer>
      <div v-if="probing" class="probe-wait">
        <span class="spinner" />
        <span>{{ $t("model_probe_waiting") }}</span>
      </div>
      <button type="button" class="btn btn-secondary" :disabled="probing" @click="emit('close')">{{ $t("cancel") }}</button>
      <button type="button" class="btn btn-primary" :disabled="!form.id.trim() || probing" @click="save">
        {{ probing ? "…" : $t("save") }}
      </button>
    </template>
  </EpDrawer>
</template>

<style scoped>
.model-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.model-id-row {
  display: flex;
  gap: 8px;
}

.model-id-row .ep-input {
  flex: 1;
  min-width: 0;
}

.model-caps {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 14px;
}

.model-cap {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.probe-wait {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-basis: 100%;
  padding: 9px 11px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  color: var(--tx-s);
  font-size: 13px;
  line-height: 1.5;
}
</style>
