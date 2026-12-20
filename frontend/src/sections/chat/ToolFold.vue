<script setup lang="ts">
import { computed } from "vue";

import { t } from "@/i18n";
import { fmtMs } from "@/utils/format";
import { toolOriginLabel } from "@/utils/tools";
import Icon from "@/ui/Icon.vue";
import type { ToolStep } from "./types";

const props = defineProps<{
  step: ToolStep | undefined;
  ms?: number;
  output?: string;
}>();

const label = computed(() => props.step?.tool || props.step?.name || "");
const result = computed(() => props.output ?? props.step?.output ?? "");
const originText = computed(() =>
  [toolOriginLabel(props.step?.origin), props.step?.owner].filter(Boolean).join(" · "),
);
</script>

<template>
  <details class="msg-fold msg-tool">
    <summary>
      <Icon name="chevron-right" :size="12" class="msg-fold-caret" />
      <Icon v-if="step?.error" name="alert" :size="12" class="text-er" />
      <span class="truncate">{{ label }}</span>
      <span v-if="originText" class="muted truncate">{{ originText }}</span>
      <span v-if="step?.duplicate" class="muted">{{ t("tool_duplicate") }}</span>
      <span v-if="ms" class="muted num">{{ fmtMs(ms) }}</span>
    </summary>
    <pre v-if="step?.arguments">→ {{ step.arguments }}</pre>
    <pre v-if="result">← {{ result }}</pre>
  </details>
</template>
