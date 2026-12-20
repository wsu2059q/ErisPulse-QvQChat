<script setup lang="ts">
import { isOk } from "@/api/client";
import { reactive, ref, watch } from "vue";

import { api } from "@/api/client";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { copyText } from "@/utils/copy";
import EpModal from "@/ui/EpModal.vue";
import { state } from "./store";

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

const HOURS_MIN = 1;
const HOURS_MAX = 720;
const HOURS_DEFAULT = 24;
const TOKENS_MIN = 200;
const TOKENS_MAX = 200000;
const TOKENS_STEP = 500;
const TOKENS_DEFAULT = 4000;
const ROUNDS_MIN = 0;
const ROUNDS_MAX = 200;
const CHAT_TOKENS_MIN = 500;
const CHAT_TOKENS_MAX = 500000;
const CHAT_TOKENS_STEP = 1000;
const CHAT_TOKENS_DEFAULT = 20000;

const form = reactive({
  hours: HOURS_DEFAULT,
  tokens: TOKENS_DEFAULT,
  rounds: ROUNDS_MIN,
  chat_tokens: CHAT_TOKENS_DEFAULT,
});
const busy = ref(false);
const shareUrl = ref("");
const shareToken = ref("");

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    shareUrl.value = "";
    shareToken.value = "";
  },
);

async function create(): Promise<void> {
  const key = state.activeKey;
  busy.value = true;
  try {
    const data = await api("/api/qvq/session/share", "POST", {
      chat_key: key,
      expires_hours: Number(form.hours),
      max_tokens: Number(form.tokens),
      rounds: Number(form.rounds),
      chat_tokens: Number(form.chat_tokens),
    });
    if (!isOk(data)) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return;
    }
    shareToken.value = String(data.token ?? "");
    shareUrl.value = location.origin + String(data.url ?? "");
  } finally {
    busy.value = false;
  }
}

async function revoke(): Promise<void> {
  if (!shareToken.value) return;
  const data = await api("/api/qvq/session/share/revoke", "POST", { token: shareToken.value });
  toast(isOk(data) ? t("share_revoked") : String(data.error ?? `HTTP ${data.__http}`), isOk(data) ? "ok" : "er");
  if (isOk(data)) {
    shareToken.value = "";
    shareUrl.value = "";
  }
}

function copy(): void {
  copyText(shareUrl.value, (ok) => toast(ok ? t("copied") : t("copy_fail"), ok ? "ok" : "er"));
}
</script>

<template>
  <EpModal :open="open" :title="$t('chat_share')" @close="emit('close')">
    <form class="share" @submit.prevent="create">
      <label class="field">
        <span class="field-label">{{ $t("share_expires") }}</span>
        <input v-model.number="form.hours" class="ep-input" type="number" :min="HOURS_MIN" :max="HOURS_MAX" required />
      </label>
      <label class="field">
        <span class="field-label">{{ $t("share_max_tokens") }}</span>
        <input v-model.number="form.tokens" class="ep-input" type="number" :min="TOKENS_MIN" :max="TOKENS_MAX" :step="TOKENS_STEP" required />
      </label>
      <label class="field">
        <span class="field-label">{{ $t("share_rounds") }}</span>
        <input v-model.number="form.rounds" class="ep-input" type="number" :min="ROUNDS_MIN" :max="ROUNDS_MAX" required />
      </label>
      <label v-if="form.rounds > 0" class="field">
        <span class="field-label">{{ $t("share_chat_tokens") }}</span>
        <input
          v-model.number="form.chat_tokens"
          class="ep-input"
          type="number"
          :min="CHAT_TOKENS_MIN"
          :max="CHAT_TOKENS_MAX"
          :step="CHAT_TOKENS_STEP"
          required
        />
      </label>
      <p class="field-desc">{{ $t("share_hint") }}</p>

      <div v-if="shareUrl" class="share-result">
        <label class="field">
          <span class="field-label">{{ $t("share_url") }}</span>
          <input class="ep-input mono" :value="shareUrl" readonly />
        </label>
        <div class="row">
          <button type="button" class="btn btn-secondary" @click="copy">
            {{ $t("chat_copy") }}
          </button>
          <button type="button" class="btn btn-danger" @click="revoke">{{ $t("share_revoke") }}</button>
        </div>
      </div>
    </form>
    <template #footer>
      <button type="button" class="btn btn-secondary" @click="emit('close')">{{ $t("cancel") }}</button>
      <button v-if="!shareUrl" type="button" class="btn btn-primary" :disabled="busy" @click="create">
        <span v-if="busy" class="spinner" />
        {{ $t("share_create") }}
      </button>
    </template>
  </EpModal>
</template>

<style scoped>
.share {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.share-result {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 14px;
  border-top: 1px solid var(--bd);
}
</style>
