<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

import { t } from "@/i18n";
import { fmtTs } from "@/utils/format";
import Icon from "@/ui/Icon.vue";
import { searchMessageHits } from "./store";
import type { MessageHit } from "./types";

const props = defineProps<{ chatKey: string }>();
const emit = defineEmits<{ jump: [index: number] }>();

const query = ref("");
const hits = ref<MessageHit[]>([]);
const total = ref(0);
const loading = ref(false);
const failed = ref(false);
const input = ref<HTMLInputElement | null>(null);

let timer: number | undefined;
let seq = 0;

const trimmed = computed(() => query.value.trim());

function roleLabel(hit: MessageHit): string {
  return hit.role === "assistant" ? "AI" : t("chat_user");
}

function snippetParts(hit: MessageHit): [string, string, string] {
  const index = hit.snippet.toLowerCase().indexOf(hit.match.toLowerCase());
  if (index < 0 || !hit.match) return [hit.snippet, "", ""];
  return [
    hit.snippet.slice(0, index),
    hit.snippet.slice(index, index + hit.match.length),
    hit.snippet.slice(index + hit.match.length),
  ];
}

async function run(): Promise<void> {
  const text = trimmed.value;
  const current = ++seq;
  if (!text) {
    hits.value = [];
    total.value = 0;
    loading.value = false;
    failed.value = false;
    return;
  }
  loading.value = true;
  failed.value = false;
  const result = await searchMessageHits(text);
  if (current !== seq) return;
  hits.value = result.hits;
  total.value = result.total;
  failed.value = result.failed;
  loading.value = false;
}

function schedule(): void {
  window.clearTimeout(timer);
  timer = window.setTimeout(() => void run(), 220);
}

function jumpFirst(): void {
  const first = hits.value[0];
  if (first) emit("jump", first.index);
}

watch(query, schedule);
watch(
  () => props.chatKey,
  () => {
    window.clearTimeout(timer);
    seq += 1;
    query.value = "";
    hits.value = [];
    total.value = 0;
    loading.value = false;
    failed.value = false;
  },
);

onMounted(() => void input.value?.focus());
onBeforeUnmount(() => window.clearTimeout(timer));
</script>

<template>
  <div class="msearch">
    <div class="ep-search">
      <Icon name="search" :size="15" class="muted" />
      <input
        ref="input"
        v-model="query"
        class="ep-input"
        :placeholder="$t('chat_message_search_ph')"
        @keydown.enter="jumpFirst"
      />
    </div>

    <div v-if="loading" class="msearch-state">
      <span class="spinner" />
    </div>
    <div v-else-if="failed" class="msearch-state muted">
      <span>{{ $t("chat_message_search_failed") }}</span>
      <button type="button" class="btn btn-xs btn-secondary" @click="run">{{ $t("refresh") }}</button>
    </div>
    <div v-else-if="trimmed && !hits.length" class="msearch-state muted">
      {{ $t("chat_message_search_none") }}
    </div>
    <div v-else-if="!trimmed" class="msearch-state muted">
      {{ $t("chat_message_search_hint") }}
    </div>
    <template v-else>
      <div class="msearch-total muted num">
        {{ $t("chat_message_search_total").replace("{n}", String(total)) }}
      </div>
      <div class="msearch-list">
        <button
          v-for="hit in hits"
          :key="hit.index"
          type="button"
          class="msearch-hit"
          @click="emit('jump', hit.index)"
        >
          <span class="msearch-meta">
            <span class="msearch-role">{{ roleLabel(hit) }}</span>
            <span v-if="hit.ts" class="muted num">{{ fmtTs(hit.ts) }}</span>
          </span>
          <span class="msearch-snippet">
            {{ snippetParts(hit)[0] }}<mark>{{ snippetParts(hit)[1] }}</mark>{{ snippetParts(hit)[2] }}
          </span>
        </button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.msearch {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.msearch .ep-search {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  border-radius: var(--radius-sm);
  background: var(--bg-s);
}

.msearch .ep-search .ep-input {
  flex: 1;
  min-width: 0;
  padding: 10px 0;
  background: transparent;
  border: 0;
  outline: 0;
}

.msearch-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 36px 12px;
  font-size: 13px;
}

.msearch-total {
  padding: 0 2px;
  font-size: 12px;
}

.msearch-list {
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow-y: auto;
}

.msearch-hit {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  padding: 10px 8px;
  text-align: left;
  cursor: pointer;
  border-bottom: 1px solid var(--bd);
  transition: background-color var(--dur-hover) var(--ease-smooth);
}

.msearch-hit:last-child {
  border-bottom: 0;
}

.msearch-hit:hover {
  background: var(--bg-s);
}

.msearch-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 11px;
}

.msearch-role {
  color: var(--tx-s);
  font-weight: 600;
}

.msearch-snippet {
  color: var(--tx-p);
  font-size: 13px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.msearch-snippet mark {
  padding: 0 1px;
  background: var(--accent-soft);
  color: var(--accent);
  border-radius: 3px;
}
</style>
