<script setup lang="ts">
import { computed } from "vue";

import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import ChatLabel from "@/ui/ChatLabel.vue";
import EpMenu from "@/ui/EpMenu.vue";
import { fmtTokens } from "@/utils/format";
import { state } from "./store";
import type { Session } from "./types";

const props = defineProps<{ session?: Session; parentKey: string; ctxOpen: boolean }>();

defineEmits<{
  "toggle-ctx": [];
  "open-sessions": [];
  "open-search": [];
  "open-runs": [];
  "open-settings": [];
  "open-setup-guide": [];
  "open-tune-guide": [];
  "open-share": [];
  menu: [key: string];
  "stop-handover": [];
  "exit-manual": [];
  "back-parent": [key: string];
}>();

const boundPersona = computed(() => {
  const persona = state.personas.find((item) => item.id === state.bindings[state.activeKey]);
  return persona?.name ?? "";
});

/** 最近一条助手消息占用的上下文比例 */
const ctxUsage = computed(() => {
  for (let i = state.messages.length - 1; i >= 0; i--) {
    const message = state.messages[i];
    const used = message?.meta?.usage?.prompt_tokens;
    if (message?.role !== "assistant" || !used) continue;
    const modelId = props.session?.ui?.model || message.meta?.model || "";
    const model = state.models.find((item) => item.id === modelId);
    const context = Number(model?.context_length ?? 0);
    if (!context) return null;
    return { used, context, pct: Math.floor((used / context) * 100) };
  }
  return null;
});

const ctxLine = computed(() =>
  t("ctx_usage_line")
    .replace("{pct}", String(ctxUsage.value?.pct ?? 0))
    .replace("{used}", fmtTokens(ctxUsage.value?.used ?? 0))
    .replace("{ctx}", fmtTokens(ctxUsage.value?.context ?? 0)),
);

const manual = computed(() => Boolean(props.session?.manual));
const handover = computed(() => (state.handover?.active ? state.handover : null));
</script>

<template>
  <header class="chead">
    <div class="chead-row">
      <div class="chead-titles">
        <div class="chead-title truncate">
          <ChatLabel v-if="session" :chat-key="session.chat_key" :name="session.name" />
          <span v-else>{{ $t("nav_chat") }}</span>
        </div>
        <div class="chead-sub">
          <span v-if="boundPersona" class="chip">{{ boundPersona }}</span>
          <span v-if="session?.ui?.model" class="chead-model truncate">{{ session.ui.model }}</span>
          <span v-if="ctxUsage" :title="$t('ctx_usage_tip')" class="chead-ctx num" :class="{ 'is-warn': (ctxUsage.pct ?? 0) >= 80 }">
            {{ ctxLine }}
          </span>
        </div>
      </div>
      <div class="chead-actions">
        <button
          type="button"
          class="btn btn-icon"
          :title="$t('sess_toggle')"
          :aria-label="$t('sess_toggle')"
          @click="$emit('open-sessions')"
        >
          <Icon name="users" :size="16" />
        </button>
        <button
          type="button"
          class="btn btn-icon"
          :title="$t('chat_message_search')"
          :aria-label="$t('chat_message_search')"
          @click="$emit('open-search')"
        >
          <Icon name="search" :size="16" />
        </button>
        <button
          type="button"
          class="btn btn-icon"
          :class="{ 'is-active': ctxOpen }"
          :title="$t('todo_title')"
          :aria-label="$t('todo_title')"
          @click="$emit('toggle-ctx')"
        >
          <Icon name="list" :size="16" />
        </button>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon" :title="$t('chat_more')" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button type="button" class="menu-item" @click="$emit('open-settings')">
            {{ $t("chat_settings") }}
          </button>
          <button type="button" class="menu-item" @click="$emit('open-setup-guide')">
            {{ $t("chat_setup_guide") }}
          </button>
          <button type="button" class="menu-item" @click="$emit('open-tune-guide')">
            {{ $t("chat_tune_guide") }}
          </button>
          <button type="button" class="menu-item" @click="$emit('open-share')">
            {{ $t("chat_share") }}
          </button>
          <button type="button" class="menu-item" @click="$emit('open-runs')">
            {{ $t("run_view_session") }}
          </button>
          <div class="menu-sep" />
          <button type="button" class="menu-item" @click="$emit('menu', 'pin')">
            {{ session?.pinned ? $t("chat_unpin") : $t("chat_pin") }}
          </button>
          <button type="button" class="menu-item" @click="$emit('menu', 'archive')">
            {{ session?.archived ? $t("chat_unarchive") : $t("chat_archive") }}
          </button>
          <button type="button" class="menu-item" @click="$emit('menu', 'compact')">
            {{ $t("storage_compact_btn") }}
          </button>
          <div class="menu-sep" />
          <button type="button" class="menu-item is-danger" @click="$emit('menu', 'reset')">
            {{ $t("chat_clear") }}
          </button>
        </EpMenu>
      </div>
    </div>

    <div v-if="parentKey" class="chead-banner">
      <Icon name="bot" :size="14" />
      <span class="truncate">{{ $t("viewing_sub") }}</span>
      <button type="button" class="btn btn-xs btn-secondary" @click="$emit('back-parent', parentKey)">
        {{ $t("back_parent") }}
      </button>
    </div>
    <div v-else-if="handover" class="chead-banner">
      <Icon name="bot" :size="14" />
      <span class="truncate">
        {{ $t("hv_active") }} · {{ handover.setup || handover.model }}
      </span>
      <span class="muted num">{{ handover.turns ?? 0 }} / {{ handover.max_turns ?? 0 }}</span>
      <button type="button" class="btn btn-xs btn-danger" @click="$emit('stop-handover')">
        {{ $t("hv_exit") }}
      </button>
    </div>
    <div v-if="manual" class="chead-banner">
      <Icon name="key" :size="14" />
      <span class="truncate">{{ $t("manual_on") }}</span>
      <button type="button" class="btn btn-xs btn-secondary" @click="$emit('exit-manual')">
        {{ $t("manual_exit") }}
      </button>
    </div>
  </header>
</template>

<style scoped>
.chead {
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  gap: 8px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--bd);
}

.chead-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.chead-titles {
  flex: 1;
  min-width: 0;
}

.chead-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
}

.chead-sub {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 6px;
  margin-top: 2px;
  font-size: 12px;
  color: var(--tx-t);
}

.chead-model {
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
}

.chead-ctx.is-warn {
  color: var(--wr-c);
}

.chead-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.chead-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border-radius: var(--radius-sm);
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
}
</style>
@media (max-width: 520px) {
  .chead {
    padding: 8px 10px;
  }

  .chead-actions {
    gap: 2px;
  }
}
