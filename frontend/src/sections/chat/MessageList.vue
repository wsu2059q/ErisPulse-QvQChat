<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useVirtualizer } from "@tanstack/vue-virtual";

import { BOTTOM_THRESHOLD_PX, LOAD_MORE_MIN_OVERFLOW_PX, LOAD_MORE_TOP_PX, MESSAGE_ESTIMATE_HEIGHT_PX, MESSAGE_HIGHLIGHT_MS, MESSAGE_VIRTUAL_OVERSCAN } from "@/app/constants";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { copyText } from "@/utils/copy";
import { mdRender } from "@/utils/md";
import Icon from "@/ui/Icon.vue";
import A2uiSurface from "./A2uiSurface.vue";
import MessageRow from "./MessageRow.vue";
import ThinkFold from "./ThinkFold.vue";
import ToolFold from "./ToolFold.vue";
import { groupedMessages, loadMessages, loadOlder, state } from "./store";
import type { LiveSegment } from "./types";

const emit = defineEmits<{
  quote: [message: { role: "user" | "assistant"; text: string }];
  edit: [index: number, text: string];
  "ui-action": [text: string];
}>();

const thread = ref<HTMLElement | null>(null);
const atBottom = ref(true);
const loadingMore = ref(false);

const rows = computed(() => groupedMessages());
const virtualizer = useVirtualizer<HTMLElement, HTMLElement>(computed(() => ({
  count: rows.value.length, getScrollElement: () => thread.value,
  estimateSize: () => MESSAGE_ESTIMATE_HEIGHT_PX, overscan: MESSAGE_VIRTUAL_OVERSCAN,
  getItemKey: (index: number) => state.msgStart + index,
})));
const visibleRows = computed(() => virtualizer.value.getVirtualItems().map(item => ({ ...item, row: rows.value[item.index] })));
const totalSize = computed(() => virtualizer.value.getTotalSize());
function measureRow(element: unknown): void {
  if (element instanceof HTMLElement) virtualizer.value.measureElement(element);
}
watch(totalSize, () => { if (atBottom.value) void nextTick(scrollBottom); });
onMounted(() => { void nextTick(scrollBottom); });
const liveSegments = computed<LiveSegment[]>(() => (state.live?.segments ?? []).filter(Boolean));
const showLoading = computed(
  () =>
    !state.sending
    && !state.live
    && !state.messages.length
    && (state.loadingMessages || (!state.activeKey && state.loadingSessions)),
);

function lastAssistantIndex(): number {
  for (let i = state.messages.length - 1; i >= 0; i--) {
    if (state.messages[i]?.role === "assistant") return i;
  }
  return -1;
}
const regenIndex = computed(() => (state.sending ? -1 : lastAssistantIndex()));

function onScroll(): void {
  const el = thread.value;
  if (!el) return;
  atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < BOTTOM_THRESHOLD_PX;
  if (
    el.scrollTop < LOAD_MORE_TOP_PX &&
    !loadingMore.value &&
    state.messages.length < state.total &&
    el.scrollHeight > el.clientHeight + LOAD_MORE_MIN_OVERFLOW_PX
  ) {
    void more();
  }
}

async function more(): Promise<void> {
  if (loadingMore.value) return;
  loadingMore.value = true;
  const el = thread.value;
  const anchor = virtualizer.value.getVirtualItems().find(item => item.end >= (el?.scrollTop ?? 0));
  const anchorKey = anchor ? state.msgStart + anchor.index : null;
  const offset = anchor ? (el?.scrollTop ?? 0) - anchor.start : 0;
  const grew = await loadOlder();
  loadingMore.value = false;
  await nextTick();
  if (!el || !grew) return;
  if (atBottom.value) el.scrollTop = el.scrollHeight;
  else if (anchorKey !== null) {
    virtualizer.value.scrollToIndex(anchorKey - state.msgStart, { align: "start" });
    await nextTick();
    el.scrollTop += offset;
  }
}

function scrollBottom(): void {
  const el = thread.value;
  if (!el) return;
  el.scrollTop = el.scrollHeight;
  atBottom.value = true;
}

async function latest(): Promise<void> {
  await loadMessages(state.activeKey);
  await nextTick();
  scrollBottom();
}

async function onThreadClick(event: MouseEvent): Promise<void> {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>(".md-copy");
  if (!button) return;
  const code = button.closest(".md-code")?.querySelector("code")?.textContent ?? "";
  copyText(code, (ok) => toast(ok ? t("copied") : t("copy_fail"), ok ? "ok" : "er"));
}

watch(
  () => [state.activeKey, state.messages.length, state.live?.segments.length, state.live?.text] as const,
  () => {
    if (atBottom.value) void nextTick(scrollBottom);
  },
);

watch(
  () => state.activeKey,
  () => {
    atBottom.value = true;
    void nextTick(scrollBottom);
  },
);

async function scrollToContext(index: number): Promise<void> {
  virtualizer.value.scrollToIndex(index - state.msgStart, { align: "center" });
  await nextTick();
  const el = thread.value?.querySelector<HTMLElement>(`[data-context-index="${index}"]`);
  if (!el) return;
  el.scrollIntoView({ block: "center", behavior: "smooth" });
  el.classList.add("is-hit");
  window.setTimeout(() => el.classList.remove("is-hit"), MESSAGE_HIGHLIGHT_MS);
}

defineExpose({ scrollBottom, scrollToContext });
</script>

<template>
  <div class="thread-wrap">
    <div ref="thread" class="thread" @scroll="onScroll" @click="onThreadClick">
      <div class="thread-inner">
        <div v-if="showLoading" class="thread-loading" role="status" aria-live="polite">
          <div class="thread-loading-label">
            <span class="spinner" />
            {{ $t("chat_loading_messages") }}
          </div>
          <div class="thread-loading-rows" aria-hidden="true">
            <div v-for="n in 5" :key="n" class="thread-loading-row" :class="{ 'is-right': n === 1 || n === 3 }">
              <span class="skeleton thread-loading-line" :style="{ width: `${n === 1 || n === 3 ? 34 : n === 5 ? 46 : 58 + n * 4}%` }" />
              <span v-if="n === 2 || n === 4" class="skeleton thread-loading-line is-short" />
            </div>
          </div>
        </div>
        <div v-else-if="!rows.length && !state.sending && !state.loadingMessages" class="thread-empty">
          <p class="empty-title">{{ $t("chat_hero_sub") }}</p>
          <div class="thread-chips">
            <button
              v-for="n in 6"
              :key="n"
              type="button"
              class="chip"
              @click="emit('edit', -1, t(`chat_chip_${n}`))"
            >
              {{ $t(`chat_chip_${n}`) }}
            </button>
          </div>
        </div>

        <div v-if="state.messages.length < state.total" class="thread-more">
          <button type="button" class="btn btn-secondary btn-sm" :disabled="loadingMore" @click="more">
            <span v-if="loadingMore" class="spinner" />
            {{ loadingMore ? "…" : $t("load_more") }}
          </button>
        </div>

        <div class="virtual-thread" :style="{ height: `${totalSize}px` }">
          <template v-for="item in visibleRows" :key="String(item.key)">
            <div v-if="item.row" :ref="measureRow" class="virtual-row" :data-index="item.index" :style="{ transform: `translateY(${item.start}px)` }" :data-context-index="state.msgStart + item.index">
              <div class="msg-group">
                <div v-if="item.row.newGroup && item.row.rel" class="msg-dayline num">{{ item.row.rel }}</div>
                <MessageRow :message="item.row" :index="item.index" :context-index="state.msgStart + item.index" :regenerable="item.index === regenIndex" @quote="message => emit('quote', message)" @edit="(i, text) => emit('edit', i, text)" @ui-action="(value) => emit('ui-action', value)" />
              </div>
            </div>
          </template>
        </div>

        <div v-if="state.msgStart + state.messages.length < state.total" class="thread-latest">
          <button type="button" class="btn btn-sm btn-secondary" @click="latest">
            {{ $t("chat_back_latest") }}
          </button>
        </div>

        <div v-if="state.live" class="live">
          <div class="live-body">
            <ThinkFold v-if="state.live.reasoning" :text="state.live.reasoning" />
            <template v-for="(segment, index) in liveSegments" :key="index">
              <ToolFold
                v-if="segment.type === 'tool'"
                :step="segment.start"
                :ms="segment.end?.ms"
                :output="segment.end?.output"
              />
              <div v-else-if="segment.type === 'think'" class="md-text muted">{{ segment.text }}</div>
              <A2uiSurface
                v-else-if="segment.type === 'ui'"
                :surface="segment.surface"
                @action="(value) => emit('ui-action', value)"
              />
              <div v-else class="md-text" v-html="mdRender(segment.text, true)" />
            </template>
            <div v-if="state.sending && !liveSegments.length && !state.live.text" class="typing">
              <span /><span /><span />
            </div>
            <div v-else-if="state.sending" class="live-caret" />
          </div>
        </div>
      </div>
    </div>

    <button v-if="!atBottom" type="button" class="thread-down btn btn-icon btn-secondary" @click="scrollBottom">
      <Icon name="arrow-down" :size="16" />
    </button>
  </div>
</template>

<style scoped>
.virtual-thread { position: relative; width: 100%; }
.virtual-row { position: absolute; top: 0; left: 0; width: 100%; padding-bottom: 20px; }
.thread-wrap {
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
  min-height: 0;
}

.thread {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overflow-anchor: none;
  padding: 16px clamp(12px, 3vw, 28px) 28px;
}

.thread-inner {
  width: 100%;
  max-width: 1200px;
  margin: 0 auto;
}

.thread-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 12vh 16px 0;
  text-align: center;
}

.thread-loading {
  display: flex;
  flex-direction: column;
  gap: 22px;
  padding: 12vh 16px 0;
}

.thread-loading-label {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: var(--tx-t);
  font-size: 12px;
}

.thread-loading-rows {
  display: flex;
  flex-direction: column;
  gap: 18px;
  width: 100%;
  max-width: 760px;
  margin: 0 auto;
}

.thread-loading-row {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-start;
}

.thread-loading-row.is-right {
  align-items: flex-end;
}

.thread-loading-line {
  display: block;
  width: 58%;
  height: 16px;
  border-radius: 8px;
}

.thread-loading-line.is-short {
  width: 32%;
  height: 12px;
}

.thread-empty .empty-title {
  color: var(--tx-p);
  font-size: 17px;
  font-weight: 600;
}

.thread-chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}

.thread-chips .chip {
  padding: 9px 18px;
  background: var(--bg-s);
  color: var(--tx-p);
  font-size: 14px;
  font-weight: 400;
  cursor: pointer;
  transition:
    background-color var(--dur-hover) var(--ease-smooth),
    transform var(--dur-hover) var(--ease-smooth);
}

.thread-chips .chip:hover {
  background: var(--accent-soft);
  transform: translateY(-2px);
}

.thread-chips .chip:active {
  transform: scale(0.97);
}

.thread-more,
.thread-latest {
  display: flex;
  justify-content: center;
  padding: 6px 0 10px;
}

.msg-group + .msg-group,
.live {
  margin-top: 20px;
}

.msg-dayline {
  margin: 4px 0 14px;
  font-size: 12px;
  color: var(--tx-t);
  text-align: center;
}

.msg-group.is-hit :deep(.msg-bubble) {
  animation: msg-hit 1.8s var(--ease-smooth);
}

@keyframes msg-hit {
  0%,
  100% {
    box-shadow: 0 0 0 0 transparent;
  }
  20%,
  60% {
    box-shadow: 0 0 0 3px var(--accent-soft);
  }
}

.live {
  display: flex;
  justify-content: flex-start;
}

.live-body {
  width: fit-content;
  min-width: 0;
  max-width: min(900px, 92%);
  padding: 10px 14px;
  border-radius: 18px;
  background: var(--bg-s);
  font-size: 15px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.live-body :deep(.md-text code),
.live-body :deep(.md-code),
.live-body :deep(.md-table-wrap),
.live-body :deep(.msg-fold pre) {
  background: var(--bg-t);
}

.typing {
  display: inline-flex;
  gap: 4px;
  padding: 4px 2px;
}

.typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--tx-t);
  animation: typing 1.2s ease-in-out infinite;
}

.typing span:nth-child(2) {
  animation-delay: 0.15s;
}

.typing span:nth-child(3) {
  animation-delay: 0.3s;
}

.live-caret {
  display: inline-block;
  width: 7px;
  height: 15px;
  background: var(--accent);
  animation: caret 1s steps(2) infinite;
}

.thread-down {
  position: absolute;
  right: 18px;
  bottom: 12px;
  box-shadow: var(--shadow-hover);
}

@keyframes typing {
  0%,
  60%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  30% {
    opacity: 1;
    transform: translateY(-3px);
  }
}

@keyframes caret {
  50% {
    opacity: 0;
  }
}
</style>
