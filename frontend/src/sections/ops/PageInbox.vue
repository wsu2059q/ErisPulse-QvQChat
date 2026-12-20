<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, ref } from "vue";

import { api } from "@/api/client";
import { useInfiniteScroll } from "@/app/infinite";
import { ensurePageSize, uiPageSize } from "@/app/page-size";
import { confirm } from "@/app/confirm";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import Icon from "@/ui/Icon.vue";
import EpMenu from "@/ui/EpMenu.vue";
import { fmtTs } from "@/utils/format";

interface InboxEvent {
  id: string;
  kind?: string;
  summary?: string;
  detail_type?: string;
  sub_type?: string;
  account?: string;
  ts?: number;
  read?: boolean;
  request_id?: string;
}

const KINDS = [
  { value: "", label: "inbox_filter_all" },
  { value: "request", label: "inbox_kind_request" },
  { value: "notice", label: "inbox_kind_notice" },
];

const { loading, busy, read, write } = useLoader();

const events = ref<InboxEvent[]>([]);
const total = ref(0);
const unread = ref(0);
const offset = ref(0);
const kind = ref("");
const onlyUnread = ref(false);

const shown = computed(() =>
  onlyUnread.value ? events.value.filter((item) => !item.read) : events.value,
);
const hasNext = computed(() => events.value.length < total.value);
const summary = computed(() =>
  t("inbox_count").replace("{n}", String(total.value)).replace("{u}", String(unread.value)),
);

function kindLabel(item: InboxEvent): string {
  const label = t(item.kind === "request" ? "inbox_kind_request" : "inbox_kind_notice");
  const detail = [item.detail_type, item.sub_type].filter(Boolean).join(":");
  return detail ? `${label} · ${detail}` : label;
}

function pageUrl(): string {
  const params = new URLSearchParams({ limit: String(uiPageSize.value), offset: String(offset.value) });
  if (kind.value) params.set("kind", kind.value);
  return `/api/qvq/inbox?${params.toString()}`;
}

async function load(reset = true): Promise<void> {
  const start = reset ? 0 : offset.value;
  const data = await read(() => api(pageUrl()));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  const page = data?.events ?? [];
  events.value = reset ? page : [...events.value, ...page];
  total.value = data?.total ?? 0;
  unread.value = data?.unread ?? 0;
  offset.value = start + page.length;
}

function setKind(value: string): void {
  kind.value = value;
  offset.value = 0;
  void load(true);
}

function toggleUnread(): void {
  onlyUnread.value = !onlyUnread.value;
  offset.value = 0;
  void load(true);
}

const { sentinel } = useInfiniteScroll(
  () => hasNext.value && !loading.value,
  () => load(false),
);

async function handle(item: InboxEvent, action: "accept" | "reject"): Promise<void> {
  const data = await write(() => api("/api/qvq/inbox/handle", "POST", { id: item.id, action }));
  if (!isOk(data) || data.error || !data.ok) {
    toast(String(data?.error ?? t("operation_failed")), "er");
    return;
  }
  toast(t("inbox_handled"), "ok");
  await load(true);
}

async function remove(item: InboxEvent): Promise<void> {
  await write(() => api("/api/qvq/inbox/delete", "POST", { id: item.id, account: item.account ?? "" }));
  await load(true);
}

async function clearAll(): Promise<void> {
  if (!(await confirm(t("inbox_clear")))) return;
  await write(() => api("/api/qvq/inbox/clear", "POST", {}));
  offset.value = 0;
  await load(true);
}

void sentinel;

onMounted(async () => {
  await ensurePageSize();
  await load(true);
});
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <span class="toolbar-info num">{{ summary }}</span>
      <div class="view-toggle">
        <button
          v-for="item in KINDS"
          :key="item.value"
          type="button"
          class="view-btn"
          :class="{ active: kind === item.value }"
          @click="setKind(item.value)"
        >
          {{ $t(item.label) }}
        </button>
        <button
          type="button"
          class="view-btn"
          :class="{ active: onlyUnread }"
          @click="toggleUnread"
        >
          {{ $t("inbox_unread") }}
        </button>
      </div>
      
      <div class="toolbar-end">
      <EpMenu>
        <template #trigger="{ toggle }">
          <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
            <Icon name="more" :size="16" />
          </button>
        </template>
        <button type="button" class="menu-item" :disabled="busy" @click="load(true)">{{ $t("refresh") }}</button>
        <div class="menu-sep" />
        <button type="button" class="menu-item is-danger" :disabled="busy || !events.length" @click="clearAll">
          {{ $t("inbox_clear") }}
        </button>
      </EpMenu>
      </div>
    </div>

    <section class="list-panel">
      <div v-if="loading && !events.length" class="p-rows">
        <div v-for="n in 4" :key="n" class="skeleton skeleton-text" />
      </div>
      <div v-else-if="shown.length" class="p-rows">
        <div v-for="item in shown" :key="item.id" class="p-row inbox-row">
          <div class="p-row-main">
            <span class="inbox-summary">{{ item.summary || item.id }}</span>
            <span class="muted num inbox-meta">
              {{ kindLabel(item) }} · {{ item.account || "-" }} · {{ fmtTs(item.ts) }}
              <span v-if="!item.read" class="text-accent">· {{ $t("inbox_unread") }}</span>
            </span>
          </div>
          <template v-if="item.kind === 'request' && item.request_id">
            <button type="button" class="btn btn-xs btn-primary" :disabled="busy" @click="handle(item, 'accept')">
              {{ $t("inbox_accept") }}
            </button>
            <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="handle(item, 'reject')">
              {{ $t("inbox_reject") }}
            </button>
          </template>
          <button type="button" class="btn btn-xs btn-ghost" :disabled="busy" @click="remove(item)">
            {{ $t("del") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("inbox_empty") }}</div>
    </section>

    <div ref="sentinel" class="scroll-sentinel">
      <span v-if="loading && events.length" class="spinner" />
      <span v-else-if="!hasNext && events.length" class="muted">{{ $t("list_end") }}</span>
    </div>
  </div>
</template>

<style scoped>
.inbox-row {
  min-height: 52px;
}

.inbox-summary {
  font-size: 14px;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.inbox-meta {
  font-size: 12px;
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

.pager {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 2px;
}
</style>
