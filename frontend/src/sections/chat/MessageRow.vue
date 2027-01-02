<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from "vue";

import { api } from "@/api/client";
import { LONG_PRESS_MS, LONG_PRESS_SLOP_PX } from "@/app/constants";
import { navigate } from "@/app/router";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { copyText } from "@/utils/copy";
import { fmtNum, fmtTs } from "@/utils/format";
import { toolOriginLabel } from "@/utils/tools";
import { mdRender } from "@/utils/md";
import EpMenu from "@/ui/EpMenu.vue";
import Icon from "@/ui/Icon.vue";
import { loadMessages, state } from "./store";
import { hasMessageContext, messageContextText } from "./contextCopy";
import A2uiSurface from "./A2uiSurface.vue";
import ThinkFold from "./ThinkFold.vue";
import ToolFold from "./ToolFold.vue";
import type { A2uiSurface as A2uiSurfaceData, Attachment, Message } from "./types";

const props = defineProps<{
  message: Message;
  index: number;
  contextIndex?: number;
  regenerable?: boolean;
}>();

/** 会话上下文中的绝对下标（加载窗口前的消息也按绝对位置编辑/删除） */
const contextIndex = computed(() => props.contextIndex ?? props.index);

const emit = defineEmits<{
  quote: [message: { role: "user" | "assistant"; text: string }];
  edit: [index: number, text: string];
  "ui-action": [text: string];
}>();

const actions = ref<InstanceType<typeof EpMenu> | null>(null);
const menuOpen = ref(false);

const role = computed(() => props.message.role);
const isBotMessage = computed(() => role.value === "user" && Boolean(props.message.sender_is_bot));
const atts = computed<Attachment[]>(() => props.message.atts ?? []);
function stripSenderLabel(content: string, senderName = "", senderId = ""): { name: string; text: string } | null {
  const value = String(content ?? "");
  const name = senderName.trim();
  const id = senderId.trim();
  const botMarks = ["[bot]", "（bot）", "(bot)", "〔bot〕"];
  if (name) {
    const labels = id
      ? [`${name}(${id})`, `${name}（${id}）`, `${name} (${id})`, `${name} （${id}）`, name]
      : [name];
    for (const label of labels) {
      for (const candidate of [label, ...botMarks.map((mark) => `${label}${mark}`)]) {
        if (!value.startsWith(candidate)) continue;
        const rest = value.slice(candidate.length);
        const colon = /^\s*[:：]\s*/.exec(rest);
        if (colon) return { name, text: rest.slice(colon[0].length) };
      }
    }
  }
  if (id) {
    const escaped = id.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const tagged = new RegExp(`^(.{1,80}?)[(（]${escaped}[)）](?:\\[bot\\]|（bot）|\\(bot\\))?\\s*[:：]\\s*`).exec(value);
    if (tagged) return { name: String(tagged[1] ?? "").trim(), text: value.slice(tagged[0].length) };
  }
  const legacy = /^(.{1,80}?)(?:\s*[（(][^（）()]{1,60}[）)]){1,3}\s*(?:\[bot\])?\s*[:：]\s*/.exec(value);
  return legacy ? { name: String(legacy[1] ?? "").trim(), text: value.slice(legacy[0].length) } : null;
}
const legacySender = computed(() => {
  if (role.value !== "user") return null;
  return stripSenderLabel(String(props.message.content ?? ""), props.message.sender_name, props.message.sender);
});
const displayContent = computed(() => legacySender.value?.text ?? props.message.content);
const body = computed(() => mdRender(displayContent.value));
const speakerName = computed(() => {
  if (role.value === "assistant") return "AI";
  return (
    props.message.sender_name ||
    legacySender.value?.name ||
    (props.message.sender && !/^\d+$/.test(props.message.sender) ? props.message.sender : t("chat_user"))
  );
});
const fromWeb = computed(
  () =>
    role.value === "user"
    && !isBotMessage.value
    && (state.activeKey.startsWith("dashboard:") || props.message.sender === "dashboard"),
);
interface InjectPart {
  kind: string;
  chars: number;
  preview: string;
}

const inject = computed<InjectPart[]>(() => {
  const meta = props.message.meta as Record<string, unknown> | undefined;
  const detailed = Array.isArray(meta?.inject_parts) ? (meta.inject_parts as Record<string, unknown>[]) : [];
  if (detailed.length) {
    return detailed.map((part) => ({
      kind: String(part.kind ?? ""),
      chars: Number(part.chars ?? 0) || 0,
      preview: String(part.preview ?? ""),
    }));
  }
  const kinds = Array.isArray(meta?.inject) ? (meta.inject as unknown[]) : [];
  return kinds.map((kind) => ({ kind: String(kind), chars: 0, preview: "" }));
});

/** 菜单首行：本条回复的 token 用量（模型与时间在气泡下方已显示） */
const metaFacts = computed(() => {
  const usage = props.message.meta?.usage;
  return [
    usage?.prompt_tokens ? { label: t("prompt_label"), value: usage.prompt_tokens } : null,
    usage?.completion_tokens ? { label: t("completion_label"), value: usage.completion_tokens } : null,
    usage?.total_tokens ? { label: t("total_label"), value: usage.total_tokens } : null,
  ].filter((item): item is { label: string; value: number } => Boolean(item));
});

const runId = computed(() => {
  const value = props.message.meta?.run_id;
  return typeof value === "string" ? value : "";
});

const hasContext = computed(() => hasMessageContext(props.message));

const uiSurfaces = computed<A2uiSurfaceData[]>(() => {
  const value = props.message.meta?.a2ui;
  return Array.isArray(value) ? value : [];
});

function onUiAction(text: string): void {
  const prompt = String(text ?? "").trim();
  if (prompt) emit("ui-action", prompt);
}

let pressTimer: number | undefined;
let pressOrigin = { x: 0, y: 0 };
let pressing = false;

function pressStart(event: PointerEvent): void {
  if (event.pointerType !== "touch") return;
  pressing = true;
  pressOrigin = { x: event.clientX, y: event.clientY };
  window.clearTimeout(pressTimer);
  pressTimer = window.setTimeout(() => actions.value?.toggle(), LONG_PRESS_MS);
}

function pressMove(event: PointerEvent): void {
  if (!pressing) return;
  if (Math.hypot(event.clientX - pressOrigin.x, event.clientY - pressOrigin.y) <= LONG_PRESS_SLOP_PX) return;
  pressEnd();
  actions.value?.close();
}

function pressEnd(): void {
  pressing = false;
  window.clearTimeout(pressTimer);
}

/** 桌面端右键与触屏长按呼出的是同一个菜单；菜单已开时只拦截浏览器默认菜单 */
function onContextMenu(event: MouseEvent): void {
  event.preventDefault();
  if (!menuOpen.value) actions.value?.toggle();
}

function quote(): void {
  emit("quote", { role: props.message.role, text: displayContent.value });
}

function copy(): void {
  copyText(displayContent.value, (ok) => toast(ok ? t("copied") : t("copy_fail"), ok ? "ok" : "er"));
}

function copyContext(): void {
  const text = messageContextText(props.message, {
    inject: t("chat_inject_fold"),
    think: t("chat_think"),
    tool: t("run_flow_tool"),
    reply: t("chat_copy_context_reply"),
    failed: t("run_state_failed"),
    duplicate: t("tool_duplicate"),
    chars: t("prompt_chars"),
    originLabel: toolOriginLabel,
  });
  copyText(text, (ok) => toast(ok ? t("copied") : t("copy_fail"), ok ? "ok" : "er"));
}

async function remove(): Promise<void> {
  const data = await api("/api/qvq/session/messages/delete", "POST", {
    chat_key: state.activeKey,
    index: contextIndex.value,
  });
  if (data.__http !== 200) {
    toast(String(data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  await loadMessages(state.activeKey);
}

async function regenerate(): Promise<void> {
  const data = await api("/api/qvq/session/regenerate", "POST", { chat_key: state.activeKey });
  if (data.__http !== 200) {
    toast(String(data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  await loadMessages(state.activeKey);
  const text = String(data.text ?? "");
  if (text) emit("edit", contextIndex.value, text);
}

function openRun(): void {
  if (runId.value) {
    navigate(`/observe/runs/${encodeURIComponent(runId.value)}`);
    return;
  }
  const key = state.activeKey;
  if (!key) {
    navigate("/observe/runs");
    return;
  }
  const ts = Number(props.message.ts || 0);
  navigate(`/observe/runs/session/${encodeURIComponent(key)}${ts > 0 ? `/at/${ts}` : ""}`);
}

onBeforeUnmount(pressEnd);
</script>

<template>
  <div class="msg" :class="[role, { 'is-bot': isBotMessage }]">
    <div v-if="role !== 'assistant'" class="msg-head">
      <span class="msg-speaker">{{ speakerName }}</span>
      <span v-if="isBotMessage" class="msg-source">{{ $t("chat_bot_sender") }}</span>
      <span v-if="fromWeb" class="msg-source">{{ $t("chat_from_web") }}</span>
    </div>
    <div
      class="msg-bubble"
      @pointerdown="pressStart"
      @pointermove="pressMove"
      @pointerup="pressEnd"
      @pointercancel="pressEnd"
      @contextmenu="onContextMenu"
    >
      <div v-if="atts.length" class="msg-atts">
        <a
          v-for="(att, i) in atts"
          :key="i"
          :href="att.data"
          target="_blank"
          rel="noopener"
          class="msg-att"
        >
          <img v-if="att.image" :src="att.data" :alt="att.name" />
          <span v-else class="chip">{{ att.name }}</span>
        </a>
      </div>
      <details v-if="role === 'assistant' && inject.length" class="msg-fold msg-inject">
        <summary>
          <Icon name="chevron-right" :size="12" class="msg-fold-caret" />
          <Icon name="sliders" :size="12" />
          <span>{{ $t("chat_inject_fold") }}</span>
          <span class="muted num">{{ inject.length }}</span>
        </summary>
        <div class="inject-list">
          <div v-for="part in inject" :key="part.kind" class="inject-row">
            <div class="inject-row-head">
              <span class="mono">{{ part.kind }}</span>
              <span v-if="part.chars" class="muted num">{{ part.chars }} {{ $t("prompt_chars") }}</span>
            </div>
            <div v-if="part.preview" class="inject-preview">{{ part.preview }}</div>
          </div>
        </div>
      </details>
      <template v-if="role === 'assistant' && message.rounds?.length">
        <div v-for="(round, ri) in message.rounds" :key="ri" class="msg-round">
          <ThinkFold v-if="round.think" :text="round.think" />
          <ToolFold v-for="(step, si) in round.tools ?? []" :key="si" :step="step" :ms="step.ms" />
          <div v-if="round.text" class="md-text" v-html="mdRender(round.text)" />
        </div>
      </template>
      <div v-else-if="role === 'assistant'" class="md-text" v-html="body" />
      <div v-else class="md-text msg-plain">{{ displayContent }}</div>
      <A2uiSurface
        v-for="(surface, i) in uiSurfaces"
        :key="i"
        :surface="surface"
        @action="onUiAction"
      />
    </div>

    <div class="msg-meta" :class="{ 'is-open': menuOpen }">
      <span v-if="message.meta?.model" class="msg-model num">{{ message.meta.model }}</span>
      <span v-if="message.ts" class="num">{{ fmtTs(message.ts) }}</span>
      <EpMenu ref="actions" v-model:open="menuOpen">
        <template #trigger="{ toggle }">
          <button
            type="button"
            class="msg-more"
            :aria-label="$t('qvq.chat.more_actions')"
            aria-haspopup="menu"
            :aria-expanded="menuOpen"
            @click="toggle"
          >
            <Icon name="more" :size="14" />
          </button>
        </template>
        <div v-if="metaFacts.length" class="menu-meta">
          <span v-for="item in metaFacts" :key="item.label" class="menu-token">
            <span class="muted">{{ item.label }}</span>
            <span class="num">{{ fmtNum(item.value) }}</span>
          </span>
        </div>
        <div class="menu-sep" />
        <button v-if="role === 'user' && !isBotMessage" type="button" class="menu-item" @click="emit('edit', contextIndex, displayContent)">
          {{ $t("edit") }}
        </button>
        <button type="button" class="menu-item" @click="quote">
          {{ $t("quote_btn") }}
        </button>
        <button type="button" class="menu-item" @click="copy">
          {{ $t("chat_copy") }}
        </button>
        <button v-if="hasContext" type="button" class="menu-item" @click="copyContext">
          {{ $t("chat_copy_context") }}
        </button>
        <button v-if="role === 'assistant'" type="button" class="menu-item" @click="openRun">
          {{ $t("run_view_chain") }}
        </button>
        <button v-if="role === 'user' && !isBotMessage" type="button" class="menu-item is-danger" @click="remove">
          {{ $t("chat_delete") }}
        </button>
        <button v-if="regenerable" type="button" class="menu-item" @click="regenerate">
          {{ $t("regen") }}
        </button>
      </EpMenu>
    </div>
  </div>
</template>

<style scoped>
.msg {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: 100%;
}

.msg.user {
  align-items: flex-end;
  margin-left: auto;
  max-width: min(760px, 88%);
}

.msg-head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0 4px 6px;
  color: var(--tx-t);
  font-size: 12px;
}

.msg-speaker {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.msg-source {
  flex-shrink: 0;
  padding: 0 6px;
  border: 1px solid var(--bd);
  border-radius: var(--radius-pill);
  font-size: 10px;
  line-height: 16px;
}

.msg-bubble {
  min-width: 0;
  max-width: min(900px, 92%);
  padding: 10px 14px;
  border-radius: 18px;
  background: var(--bg-s);
  font-size: 15px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.msg.user .msg-bubble {
  background: var(--accent-fill);
  color: #ffffff;
}

.msg.is-bot {
  align-items: flex-start;
  margin-left: 0;
}

.msg.is-bot .msg-bubble {
  background: var(--bg-s);
  color: var(--tx-p);
}

/* 灰底气泡里的代码块、表格与折叠内容取白底 */
.msg.assistant :deep(.md-text code),
.msg.assistant :deep(.md-code),
.msg.assistant :deep(.md-table-wrap),
.msg.assistant :deep(.msg-fold pre) {
  background: var(--bg-t);
}

.msg-plain {
  white-space: pre-wrap;
}

.msg-atts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 6px;
}

.msg-att img {
  max-width: min(220px, 100%);
  max-height: 220px;
  border-radius: var(--radius-sm);
}

.msg-round + .msg-round {
  margin-top: 8px;
}

.msg-meta {
  position: absolute;
  top: 100%;
  left: 0;
  z-index: 5;
  display: flex;
  align-items: center;
  gap: 6px;
  height: 22px;
  padding: 0 8px;
  border-radius: var(--radius-pill);
  background: var(--glass-bg);
  backdrop-filter: var(--glass-blur);
  font-size: 11px;
  color: var(--tx-t);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.12s var(--ease-smooth);
}

.msg.user .msg-meta {
  right: 0;
  left: auto;
}

.msg.user.is-bot .msg-meta {
  right: auto;
  left: 0;
}

.msg-meta.is-open {
  opacity: 1;
  pointer-events: auto;
}

.msg-meta .chip {
  padding: 0 8px;
  font-size: 11px;
}

.msg-model {
  font-family: ui-monospace, SFMono-Regular, "Cascadia Mono", Consolas, "Microsoft YaHei", monospace;
}

.menu-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  padding: 4px 12px 8px;
  font-size: 11px;
}

.menu-token {
  display: flex;
  gap: 4px;
}

.inject-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 6px;
}

.inject-row {
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  background: var(--bg-t);
}

.inject-row-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

.inject-preview {
  margin-top: 3px;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--tx-t);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 96px;
  overflow: auto;
}

.msg-more {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border: none;
  border-radius: var(--radius-xs);
  background: transparent;
  color: var(--tx-t);
  cursor: pointer;
}

.msg-more:hover {
  background: var(--bg-s);
  color: var(--tx-p);
}

@media (hover: hover) {
  .msg:hover .msg-meta {
    opacity: 1;
    pointer-events: auto;
  }
}

@media (hover: none) {
  .msg-bubble {
    -webkit-touch-callout: none;
    user-select: none;
  }
}
</style>
