<script setup lang="ts">
import { isOk } from "@/api/client";
import { reactive, ref, watch } from "vue";

import { api } from "@/api/client";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpModal from "@/ui/EpModal.vue";
import EpSelect from "@/ui/EpSelect.vue";
import { state } from "./store";

const props = defineProps<{ open: boolean }>();

const emit = defineEmits<{ close: []; done: [] }>();

const form = reactive({ strategy: "auto", keep: "" });
const busy = ref(false);

const strategyOptions = [
  { value: "auto", label: t("storage_compact_opt_auto") },
  { value: "summarize", label: t("storage_compact_opt_summarize") },
  { value: "truncate", label: t("storage_compact_opt_truncate") },
  { value: "off", label: t("storage_compact_opt_off") },
];

watch(
  () => props.open,
  (open) => {
    if (open) {
      form.strategy = "auto";
      form.keep = "";
    }
  },
);

async function run(): Promise<void> {
  if (!state.activeKey || busy.value) return;
  const keep = Number.parseInt(form.keep, 10);
  busy.value = true;
  const data = await api("/api/qvq/session/compact", "POST", {
    chat_key: state.activeKey,
    strategy: form.strategy === "auto" ? "" : form.strategy,
    keep_recent: Number.isFinite(keep) && keep > 0 ? keep : null,
  });
  busy.value = false;
  const ok = isOk(data);
  toast(
    ok ? t("storage_compact_done").replace("{n}", "1") : String(data.error ?? `HTTP ${data.__http}`),
    ok ? "ok" : "er",
  );
  if (ok) emit("done");
  emit("close");
}
</script>

<template>
  <EpModal :open="open" :title="$t('storage_compact_title')" @close="emit('close')">
    <p class="compact-desc">{{ $t("storage_compact_confirm") }}</p>
    <div class="compact-field">
      <label class="field-label">{{ $t("storage_compact_strategy") }}</label>
      <EpSelect v-model="form.strategy" :options="strategyOptions" />
    </div>
    <div class="compact-field">
      <label class="field-label">{{ $t("storage_compact_keep") }}</label>
      <input
        v-model="form.keep"
        type="number"
        min="1"
        class="ep-input"
        :placeholder="$t('storage_compact_keep_hint')"
      />
    </div>
    <template #footer>
      <button type="button" class="btn btn-secondary" @click="emit('close')">{{ $t("cancel") }}</button>
      <button type="button" class="btn btn-primary" :disabled="busy" @click="run">
        <span v-if="busy" class="spinner" />
        {{ $t("storage_compact_run") }}
      </button>
    </template>
  </EpModal>
</template>

<style scoped>
.compact-desc {
  margin: 0;
  font-size: 13px;
  color: var(--tx-s);
}

.compact-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 12px;
}
</style>
