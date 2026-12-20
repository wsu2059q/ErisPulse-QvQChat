<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";

import { ATTACHMENT_MAX_BYTES, COMPOSER_MAX_HEIGHT_PX, DRAFT_DEBOUNCE_MS, QUOTE_PREVIEW_CHARS } from "@/app/constants";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import EpModal from "@/ui/EpModal.vue";
import {
  activeSession,
  cancelRun,
  clearDraft,
  saveDraft,
  send,
  state,
  type SendPayload,
} from "./store";

const emit = defineEmits<{ sent: [] }>();

const area = ref<HTMLTextAreaElement | null>(null);
const fileInput = ref<HTMLInputElement | null>(null);
const mentionOpen = ref(false);
const mentionQuery = ref("");
const pickedSkills = ref<string[]>([]);
const pickedTools = ref<string[]>([]);
const busy = ref(false);

let draftTimer: number | undefined;

const session = computed(() => activeSession());
const manual = computed(() => Boolean(session.value?.manual));
const queueCount = computed(() => state.queue.filter((item) => item.key === state.activeKey).length);
const visibleQueue = computed(() => state.queue.filter((item) => item.key === state.activeKey));
const canSubmit = computed(() => Boolean(state.draft.trim() || state.attachments.length) && !busy.value);

const mentionSkills = computed(() => {
  const needle = mentionQuery.value.trim().toLowerCase();
  return state.skills.filter(
    (skill) =>
      !needle ||
      skill.name.toLowerCase().includes(needle) ||
      (skill.description ?? "").toLowerCase().includes(needle),
  );
});

const mentionTools = computed(() => {
  const needle = mentionQuery.value.trim().toLowerCase();
  return state.tools.filter(
    (tool) =>
      !needle ||
      tool.name.toLowerCase().includes(needle) ||
      (tool.description ?? "").toLowerCase().includes(needle),
  );
});

function autoGrow(): void {
  const el = area.value;
  if (!el) return;
  el.style.height = "auto";
  el.style.height = `${Math.min(el.scrollHeight, COMPOSER_MAX_HEIGHT_PX)}px`;
}

function onInput(): void {
  autoGrow();
  if (draftTimer) window.clearTimeout(draftTimer);
  const key = state.activeKey;
  draftTimer = window.setTimeout(() => saveDraft(key, state.draft), DRAFT_DEBOUNCE_MS);
}

async function onKey(event: KeyboardEvent): Promise<void> {
  if (event.key === "Escape" && state.editing) {
    cancelEdit();
    return;
  }
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  await submit();
}

async function submit(): Promise<void> {
  if (!canSubmit.value) return;
  const key = state.activeKey;
  const editing = state.editing;
  const text = state.draft.trim();
  const attachments = [...state.attachments];
  if (!text && !attachments.length) return;
  const quote = state.quote;
  if (editing && state.sending) {
    toast(t("chat_busy"), "wr");
    return;
  }
  const payload: SendPayload = {
    text: quote ? `${quoteHead(quote)} ${text}` : text,
    attachments,
    model: state.model,
    persona: state.persona,
    skills: pickedSkills.value,
    mcpTools: pickedTools.value,
    ...(editing && !quote ? { editIndex: editing.index } : {}),
  };
  state.draft = "";
  state.attachments = [];
  state.quote = null;
  state.editing = null;
  clearDraft(state.activeKey);
  await nextTick();
  autoGrow();
  let ok = false;
  if (state.sending) {
    ok = await send(payload);
  } else {
    busy.value = true;
    try {
      ok = await send(payload);
    } finally {
      busy.value = false;
    }
  }
  if (!ok) {
    if (state.activeKey === key) {
      if (!state.draft.trim()) state.draft = text;
      state.attachments = attachments;
      state.quote = quote;
      state.editing = editing;
      await nextTick();
      autoGrow();
    }
    return;
  }
  emit("sent");
}

function quoteHead(quote: { role: "user" | "assistant"; text: string }): string {
  const who = quote.role === "assistant" ? t("quote_who_ai") : t("quote_who_user");
  return `[${t("quote_head", { who })}] ${quote.text.slice(0, QUOTE_PREVIEW_CHARS)}`;
}

function cancelEdit(): void {
  state.editing = null;
  state.draft = "";
  void nextTick(() => {
    autoGrow();
    area.value?.focus();
  });
}

function cancelQuote(): void {
  state.quote = null;
}

function removeAttachment(index: number): void {
  state.attachments.splice(index, 1);
}

function removeQueued(key: string, text: string): void {
  const index = state.queue.findIndex((item) => item.key === key && item.text === text);
  if (index >= 0) state.queue.splice(index, 1);
}

async function readFiles(files: FileList | File[]): Promise<void> {
  for (const file of Array.from(files)) {
    if (file.size > ATTACHMENT_MAX_BYTES) {
      toast(t("chat_file_too_big"), "wr");
      continue;
    }
    const data = await new Promise<string>((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result ?? ""));
      reader.onerror = () => resolve("");
      reader.readAsDataURL(file);
    });
    if (!data) {
      toast(t("chat_attach_failed"), "er");
      continue;
    }
    state.attachments.push({
      name: file.name || "file",
      mime: file.type,
      data,
      image: file.type.startsWith("image/"),
    });
  }
}

function onPickFiles(event: Event): void {
  const input = event.target as HTMLInputElement;
  if (input.files?.length) void readFiles(input.files);
  input.value = "";
}

function onPaste(event: ClipboardEvent): void {
  const items = event.clipboardData?.items;
  if (!items) return;
  const files = Array.from(items)
    .filter((item) => item.kind === "file")
    .map((item) => item.getAsFile())
    .filter((file): file is File => Boolean(file));
  if (files.length) {
    event.preventDefault();
    void readFiles(files);
  }
}

function toggleSkill(name: string): void {
  const index = pickedSkills.value.indexOf(name);
  if (index >= 0) pickedSkills.value.splice(index, 1);
  else pickedSkills.value.push(name);
}

function toggleTool(name: string): void {
  const index = pickedTools.value.indexOf(name);
  if (index >= 0) pickedTools.value.splice(index, 1);
  else pickedTools.value.push(name);
}

function confirmMention(): void {
  mentionOpen.value = false;
  mentionQuery.value = "";
}

watch(
  () => state.editing,
  (editing) => {
    if (editing) {
      state.draft = editing.text;
      void nextTick(() => {
        autoGrow();
        area.value?.focus();
      });
    }
  },
);

watch(
  () => state.activeKey,
  () => {
    void nextTick(() => {
      autoGrow();
      area.value?.focus();
    });
  },
);

function focus(): void {
  area.value?.focus();
}

defineExpose({ focus, submit });
</script>

<template>
  <footer class="composer">
    <div v-if="visibleQueue.length" class="composer-strip">
      <span class="muted">{{ $t("chat_queue") }}</span>
      <span v-for="(item, index) in visibleQueue" :key="index" class="chip">
        <span class="truncate">{{ item.text || $t("chat_pasted") }}</span>
        <button type="button" class="chip-x" @click="removeQueued(item.key, item.text)">
          <Icon name="x" :size="11" />
        </button>
      </span>
    </div>

    <div v-if="state.attachments.length" class="composer-atts">
      <div v-for="(att, index) in state.attachments" :key="index" class="composer-att">
        <img v-if="att.image" :src="att.data" :alt="att.name" />
        <span v-else class="chip">{{ att.name }}</span>
        <button type="button" class="att-x" @click="removeAttachment(index)">
          <Icon name="x" :size="11" />
        </button>
      </div>
    </div>

    <div v-if="pickedSkills.length || pickedTools.length" class="composer-picks">
      <span v-for="name in pickedSkills" :key="`s-${name}`" class="chip chip-accent">
        {{ name }}
        <button type="button" class="chip-x" @click="toggleSkill(name)">
          <Icon name="x" :size="11" />
        </button>
      </span>
      <span v-for="name in pickedTools" :key="`t-${name}`" class="chip chip-sc">
        {{ name }}
        <button type="button" class="chip-x" @click="toggleTool(name)">
          <Icon name="x" :size="11" />
        </button>
      </span>
    </div>

    <div class="composer-box">
      <div v-if="state.quote" class="composer-hint">
        <span class="truncate">{{ state.quote.text.slice(0, QUOTE_PREVIEW_CHARS) }}</span>
        <button type="button" class="composer-hint-x" :aria-label="$t('cancel')" @click="cancelQuote">
          <Icon name="x" :size="12" />
        </button>
      </div>
      <div v-else-if="state.editing" class="composer-hint">
        <span class="truncate">{{ $t("chat_edit_on") }}</span>
        <button type="button" class="composer-hint-x" :aria-label="$t('cancel')" @click="cancelEdit">
          <Icon name="x" :size="12" />
        </button>
      </div>
      <textarea
        ref="area"
        v-model="state.draft"
        class="composer-input"
        rows="1"
        :placeholder="manual ? $t('manual_ph') : $t('chat_input_ph')"
        :disabled="!state.activeKey"
        @input="onInput"
        @keydown="onKey"
        @paste="onPaste"
      />
      <div class="composer-tools">
        <button
          type="button"
          class="btn btn-icon btn-ghost btn-sm"
          :title="$t('chat_mention')"
          @click="mentionOpen = true"
        >
          <Icon name="list" :size="15" />
        </button>
        <button
          type="button"
          class="btn btn-icon btn-ghost btn-sm"
          :title="$t('paperclip')"
          @click="fileInput?.click()"
        >
          <Icon name="paperclip" :size="15" />
        </button>
        <span v-if="queueCount" class="chip">{{ queueCount }}</span>
        <input
          ref="fileInput"
          type="file"
          multiple
          hidden
          @change="onPickFiles"
        />
        <div class="spacer" />
        <span class="composer-key muted">Enter</span>
        <button v-if="state.sending" type="button" class="btn btn-danger btn-sm" @click="cancelRun">
          {{ $t("chat_stop") }}
        </button>
        <button v-else type="button" class="btn btn-primary btn-sm" :disabled="!canSubmit" @click="submit">
          {{ $t("chat_send") }}
        </button>
      </div>
    </div>

    <EpModal :open="mentionOpen" :title="$t('chat_pick_tools')" @close="mentionOpen = false">
      <input v-model="mentionQuery" class="ep-input" :placeholder="$t('search_ph')" />
      <div class="mention-section">
        <div class="menu-label">{{ $t("chat_skills") }}</div>
        <label v-for="skill in mentionSkills" :key="skill.name" class="mention-row">
          <input
            type="checkbox"
            :checked="pickedSkills.includes(skill.name)"
            @change="toggleSkill(skill.name)"
          />
          <span class="mention-name">{{ skill.name }}</span>
          <span class="muted truncate">{{ skill.description }}</span>
        </label>
        <div v-if="!mentionSkills.length" class="muted mention-empty">{{ $t("mention_none") }}</div>
      </div>
      <div class="mention-section">
        <div class="menu-label">{{ $t("chat_mcp_tools") }}</div>
        <label v-for="tool in mentionTools" :key="tool.name" class="mention-row">
          <input
            type="checkbox"
            :checked="pickedTools.includes(tool.name)"
            @change="toggleTool(tool.name)"
          />
          <span class="mention-name">{{ tool.name }}</span>
          <span class="muted truncate">{{ tool.description }}</span>
        </label>
        <div v-if="!mentionTools.length" class="muted mention-empty">{{ $t("mention_none") }}</div>
      </div>
      <template #footer>
        <button type="button" class="btn btn-primary" @click="confirmMention">{{ $t("mention_ok") }}</button>
      </template>
    </EpModal>
  </footer>
</template>

<style scoped>
.composer {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px clamp(12px, 3vw, 28px) 12px;
}

.composer-strip,
.composer-picks {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
  color: var(--tx-t);
}

.composer-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 16px 0;
  padding: 0 0 8px;
  border-bottom: 1px solid var(--bd);
  color: var(--tx-t);
  font-size: 13px;
}

.composer-hint-x {
  display: inline-flex;
  flex-shrink: 0;
  padding: 4px;
  border: none;
  border-radius: var(--radius-pill);
  background: transparent;
  color: var(--tx-t);
  cursor: pointer;
}

.composer-hint-x:hover {
  background: var(--accent-soft);
  color: var(--tx-p);
}

.composer-atts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.composer-att {
  position: relative;
}

.composer-att img {
  width: 56px;
  height: 56px;
  object-fit: cover;
  border-radius: var(--radius-sm);
}

.att-x,
.chip-x {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--tx-t);
  cursor: pointer;
}

.att-x {
  position: absolute;
  top: -6px;
  right: -6px;
  background: var(--bg-t);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.12);
}

.chip-x:hover,
.att-x:hover {
  color: var(--er-c);
}

.composer-box {
  display: flex;
  flex-direction: column;
  border-radius: var(--radius-lg);
  background: var(--bg-t);
  box-shadow: 0 0 0 1px var(--bd);
  transition: box-shadow var(--dur-hover) var(--ease-smooth);
}

.composer-box:focus-within {
  box-shadow: 0 0 0 1px var(--bd-h);
}

.composer-input {
  max-height: 200px;
  padding: 10px 14px 2px;
  border: none;
  background: transparent;
  font-size: 14px;
  line-height: 1.6;
  resize: none;
  outline: none;
}

.composer-tools {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 4px 8px 8px;
}

.composer-key {
  margin-right: 6px;
  font-size: 11px;
}

.mention-section {
  margin-top: 10px;
}

.mention-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 6px;
  border-radius: var(--radius-xs);
  font-size: 13px;
  cursor: pointer;
}

.mention-row:hover {
  background: var(--bg-s);
}

.mention-name {
  flex-shrink: 0;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
  font-size: 12px;
}

.mention-empty {
  padding: 8px;
  font-size: 12px;
}
</style>
@media (max-width: 520px) {
  .composer {
    padding: 6px 10px 10px;
  }

  .composer-strip,
  .composer-picks {
    gap: 4px;
  }

  .composer-key {
    display: none;
  }
}
