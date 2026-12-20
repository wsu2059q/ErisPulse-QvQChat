<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, nextTick, onMounted, ref, watch } from "vue";

import { api } from "@/api/client";
import { confirm } from "@/app/confirm";
import { chatPath, navigate, useRoute } from "@/app/router";
import { shellState } from "@/app/shell";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import ChatHeader from "./ChatHeader.vue";
import SessionList from "./SessionList.vue";
import CompactDialog from "./CompactDialog.vue";
import Composer from "./Composer.vue";
import ContextPanel from "./ContextPanel.vue";
import MessageList from "./MessageList.vue";
import MessageSearch from "./MessageSearch.vue";
import SessionSettings from "./SessionSettings.vue";
import ShareDialog from "./ShareDialog.vue";
import {
  jumpToContext,
  lastChatKey,
  loadHandover,
  loadMeta,
  loadRuntime,
  loadSessions,
  openSession,
  send,
  state,
} from "./store";

const route = useRoute();

const ctxOpen = ref(false);
const settingsOpen = ref(false);
const shareOpen = ref(false);
const compactOpen = ref(false);
const sessionsOpen = ref(false);
const searchOpen = ref(false);
const composer = ref<InstanceType<typeof Composer> | null>(null);
const messageList = ref<InstanceType<typeof MessageList> | null>(null);

const session = computed(() => state.sessions.find((item) => item.chat_key === state.activeKey));

/** 子智能体会话键 sub[:handover]:<父会话键>:<id> 对应的父会话键 */
const parentKey = computed(() => {
  const key = state.activeKey;
  if (!key.startsWith("sub:")) return "";
  if (session.value?.sub_of) return session.value.sub_of;
  const parts = key.split(":");
  return parts.slice(2, -1).join(":");
});

function onEdit(index: number, text: string): void {
  if (index < 0) {
    state.draft = text;
    composer.value?.focus();
    return;
  }
  state.editing = { index, text };
}

async function onUiAction(text: string): Promise<void> {
  const prompt = String(text ?? "").trim();
  if (!prompt) return;
  await send({ text: prompt, attachments: [] });
}

async function onSearchJump(index: number): Promise<void> {
  searchOpen.value = false;
  if (!(await jumpToContext(index))) return;
  await nextTick();
  messageList.value?.scrollToContext(index);
}

function appendGuidePrompt(key: string): void {
  const prompt = t(key);
  state.draft = state.draft.trim() ? `${state.draft}\n${prompt}` : prompt;
  void nextTick(() => composer.value?.focus());
}

function openRunChain(): void {
  if (!state.activeKey) return;
  navigate(`/observe/runs/session/${encodeURIComponent(state.activeKey)}`);
}

function openSetupGuide(): void {
  appendGuidePrompt("chat_setup_guide_prompt");
}

function openTuneGuide(): void {
  appendGuidePrompt("chat_tune_guide_prompt");
}

async function onMenu(key: string): Promise<void> {
  const chatKey = state.activeKey;
  const item = session.value;
  const ok = (data: Record<string, any>) => isOk(data);
  if (key === "cfg") {
    ctxOpen.value = false;
    settingsOpen.value = true;
  } else if (key === "share") {
    shareOpen.value = true;
  } else if (key === "compact") {
    compactOpen.value = true;
  } else if (key === "reset") {
    if (!(await confirm(t("chat_clear")))) return;
    const data = await api("/api/qvq/sessions/reset", "POST", { chat_key: chatKey });
    if (!ok(data)) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return;
    }
    await Promise.all([openSession(chatKey), loadSessions()]);
  } else if (key === "pin" || key === "archive") {
    const flag = key === "pin" ? "pinned" : "archived";
    await api("/api/qvq/session/flags", "POST", { chat_key: chatKey, [flag]: !item?.[flag] });
    await loadSessions();
  }
}

watch(
  () => route.param,
  (param) => {
    const key = param ? decodeURIComponent(param) : "";
    if (key && key !== state.activeKey) void openSession(key);
    shellState.navOpen = false;
  },
);

function toggleCtx(): void {
  ctxOpen.value = !ctxOpen.value;
  if (ctxOpen.value) settingsOpen.value = false;
}

watch(
  () => state.activeKey,
  (key) => {
    sessionsOpen.value = false;
    settingsOpen.value = false;
    if (key && decodeURIComponent(route.param) !== key) navigate(chatPath(key), true);
  },
);

async function saveSettings(settings: Record<string, unknown>): Promise<boolean> {
  const data = await api("/api/qvq/session/settings", "POST", { chat_key: state.activeKey, settings });
  const ok = isOk(data);
  if (!ok) toast(String(data.error ?? `HTTP ${data.__http}`), "er");
  return ok;
}

async function onCompactDone(): Promise<void> {
  await Promise.all([openSession(state.activeKey), loadSessions()]);
}

async function stopHandover(): Promise<void> {
  const data = await api("/api/qvq/handover/stop", "POST", { chat_key: state.activeKey });
  if (!isOk(data)) {
    toast(String(data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  toast(t("hv_exit"), "ok");
  await Promise.all([loadHandover(), loadSessions()]);
}

async function exitManual(): Promise<void> {
  if (await saveSettings({ manual: false })) await loadSessions();
}

onMounted(() => {
  void loadMeta();
  void loadRuntime();
  const wanted = route.param ? decodeURIComponent(route.param) : "";
  const remembered = lastChatKey();
  const initial = wanted || remembered;
  if (initial) void openSession(initial);
  void loadSessions().then(() => {
    if (state.activeKey && state.sessions.some((item) => item.chat_key === state.activeKey)) return;
    const target =
      state.sessions.find((item) => item.chat_key === remembered)?.chat_key ??
      state.sessions[0]?.chat_key;
    if (target) void openSession(target);
  }).catch(() => undefined);
});
</script>

<template>
  <section class="chat-main">
    <ChatHeader
      :session="session"
      :parent-key="parentKey"
      :ctx-open="ctxOpen"
      @toggle-ctx="toggleCtx"
      @open-sessions="sessionsOpen = true"
      @open-search="searchOpen = true"
      @open-runs="openRunChain"
      @open-settings="settingsOpen = true"
      @open-setup-guide="openSetupGuide"
      @open-tune-guide="openTuneGuide"
      @open-share="shareOpen = true"
      @menu="onMenu"
      @stop-handover="stopHandover"
      @exit-manual="exitManual"
      @back-parent="(key) => openSession(key)"
    />
    <div class="chat-body">
      <MessageList
        ref="messageList"
        @quote="(quote) => (state.quote = quote)"
        @edit="onEdit"
        @ui-action="onUiAction"
      />
      <ContextPanel :open="ctxOpen" @close="ctxOpen = false" />
    </div>
    <Composer ref="composer" />

    <EpDrawer :open="sessionsOpen" :title="$t('sess_toggle')" width="380px" @close="sessionsOpen = false">
      <SessionList />
    </EpDrawer>
    <EpDrawer
      :open="searchOpen"
      :title="$t('chat_message_search')"
      width="420px"
      @close="searchOpen = false"
    >
      <MessageSearch
        v-if="searchOpen"
        :key="state.activeKey"
        :chat-key="state.activeKey"
        @jump="onSearchJump"
      />
    </EpDrawer>
    <SessionSettings :open="settingsOpen" @close="settingsOpen = false" />
    <ShareDialog :open="shareOpen" @close="shareOpen = false" />
    <CompactDialog :open="compactOpen" @close="compactOpen = false" @done="onCompactDone" />
  </section>
</template>

<style scoped>
.chat-main {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
  min-height: 0;
  border-radius: var(--radius-lg);
  background: var(--bg-t);
  box-shadow: var(--shadow-card);
}

.chat-body {
  display: flex;
  flex: 1;
  min-width: 0;
  min-height: 0;
}
</style>
