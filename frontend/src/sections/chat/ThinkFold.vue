<script setup lang="ts">
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";

defineProps<{ text: string }>();
</script>

<template>
  <details class="msg-fold msg-think">
    <summary>
      <Icon name="chevron-right" :size="12" class="msg-fold-caret" />
      <Icon name="zap" :size="12" />
      <span>{{ t("chat_think") }}</span>
    </summary>
    <pre>{{ text }}</pre>
  </details>
</template>
