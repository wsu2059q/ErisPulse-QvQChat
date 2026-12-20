<script setup lang="ts">
import { computed } from "vue";

import { sessionName } from "@/app/sessionNames";
import { t } from "@/i18n";
import { parseChatKey } from "@/utils/chatKey";

const props = withDefaults(defineProps<{ chatKey: string; name?: string; detail?: boolean }>(), {
  name: "",
  detail: false,
});

const parts = computed(() => parseChatKey(props.chatKey));

function typeLabel(type: string): string {
  if (type === "group") return t("chat_label_group");
  if (type === "private") return t("chat_label_private");
  return type;
}

const label = computed(() => {
  const parsed = parts.value;
  const named = props.name || sessionName(props.chatKey);
  const head = named || (parsed ? `${typeLabel(parsed.detailType)} ${parsed.targetId}` : props.chatKey);
  return parsed?.subId ? `${head} · #${parsed.subId.slice(0, 6)}` : head;
});

const subLine = computed(() => {
  const parsed = parts.value;
  if (!parsed) return props.chatKey;
  const target = `${parsed.targetId}${parsed.account ? `@${parsed.account}` : ""}`;
  const tail = [parsed.member ? `u${parsed.member}` : "", parsed.subId ? `#${parsed.subId}` : ""].filter(Boolean);
  return `${parsed.platform} · ${target}${tail.length ? ` · ${tail.join(" · ")}` : ""}`;
});
</script>

<template>
  <span class="chat-label" :title="chatKey">
    <span class="chat-text">
      <span class="chat-name truncate">{{ label }}</span>
      <span v-if="detail" class="chat-sub truncate">{{ subLine }}</span>
    </span>
  </span>
</template>

<style scoped>
.chat-label {
  display: inline-flex;
  align-items: center;
  min-width: 0;
  max-width: 100%;
  vertical-align: middle;
}

.chat-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.chat-name {
  font-size: 13px;
  line-height: 1.35;
}

.chat-sub {
  color: var(--tx-t);
  font-size: 11px;
  line-height: 1.35;
}
</style>
