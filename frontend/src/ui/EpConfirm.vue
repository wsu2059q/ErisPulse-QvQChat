<script setup lang="ts">
import { confirmState, settleConfirm } from "@/app/confirm";

import EpModal from "./EpModal.vue";

function cancel(): void {
  settleConfirm(false);
}
</script>

<template>
  <EpModal :open="confirmState.open" :title="confirmState.title || $t('confirm_title')" @close="cancel">
    <p class="confirm-text">{{ confirmState.text }}</p>
    <template #footer>
      <button type="button" class="btn btn-secondary" @click="cancel">{{ $t("cancel") }}</button>
      <button
        type="button"
        class="btn"
        :class="confirmState.danger ? 'btn-danger' : 'btn-primary'"
        @click="settleConfirm(true)"
      >
        {{ confirmState.confirmText || $t("confirm_yes") }}
      </button>
    </template>
  </EpModal>
</template>

<style scoped>
.confirm-text {
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
