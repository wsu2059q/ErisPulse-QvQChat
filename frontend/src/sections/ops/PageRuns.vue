<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

import {
  cancelChat,
  cancelSubjob,
  getRunning,
  getSubjobs,
  getUsageRecords,
  type RunningItem,
  type Subjob,
  type UsageRecord,
} from "@/api/ops";
import { getBreakers, resetBreaker, type Breaker } from "@/api/models";
import { subscribeEvents } from "@/app/events";
import { chatPath, navigate } from "@/app/router";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { ensureSessionNames } from "@/app/sessionNames";
import ChatLabel from "@/ui/ChatLabel.vue";
import RunCenter from "./RunCenter.vue";
import Icon from "@/ui/Icon.vue";
import { fmtMs, fmtRel, fmtTokens } from "@/utils/format";

const { loading, busy, read, write } = useLoader();

const running = ref<RunningItem[]>([]);
const jobs = ref<Subjob[]>([]);
const jobView = ref<"active" | "archive">("active");
const records = ref<UsageRecord[]>([]);
const breakers = ref<Breaker[]>([]);
const activeJobs = computed(() => jobs.value.filter((job) => ["queued", "running", "waiting"].includes(job.status)));
const archivedJobs = computed(() => jobs.value.filter((job) => !["queued", "running", "waiting"].includes(job.status)));
const shownJobs = computed(() => (jobView.value === "active" ? activeJobs.value : archivedJobs.value));
let stopEvents: (() => void) | undefined;

function statusText(status: string): string {
  if (status === "running") return t("plat_running");
  if (status === "error" || status === "failed") return t("task_status_error");
  return status;
}

function statusClass(status: string): string {
  if (status === "running") return "text-ok";
  if (status === "error" || status === "failed") return "text-er";
  return "muted";
}

async function cancelRun(item: RunningItem): Promise<void> {
  const data = await write(() => cancelChat(item.session));
  if (!data || data.__http !== 200 || !data.ok) {
    toast(String(data?.error ?? t("operation_failed")), "er");
    return;
  }
  await loadRunning();
}

async function cancelJob(job: Subjob): Promise<void> {
  const data = await write(() => cancelSubjob(job.sub_key));
  if (!data || data.__http !== 200 || !data.ok) {
    toast(String(data?.error ?? t("operation_failed")), "er");
    return;
  }
  toast(t("subjob_cancelled"), "ok");
  await loadJobs();
}

async function loadRunning(silent = false): Promise<void> {
  if (silent) {
    try {
      const data = await getRunning();
      if (isOk(data)) running.value = data.running ?? [];
    } catch {
      return;
    }
    return;
  }
  const data = await read(() => getRunning());
  if (isOk(data)) running.value = data.running ?? [];
}

async function loadJobs(silent = false): Promise<void> {
  if (silent) {
    try {
      const data = await getSubjobs();
      if (isOk(data)) jobs.value = data.jobs ?? [];
    } catch {
      return;
    }
    return;
  }
  const data = await read(() => getSubjobs());
  if (isOk(data)) jobs.value = data.jobs ?? [];
}

async function loadBreakers(): Promise<void> {
  try {
    const data = await getBreakers();
    if (isOk(data)) breakers.value = data.breakers ?? [];
  } catch {
    return;
  }
}

async function resetOne(model: string): Promise<void> {
  const data = await write(() => resetBreaker(model));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("breakers_reset_done"), "ok");
  await loadBreakers();
}

async function loadRecords(): Promise<void> {
  const data = await read(() => getUsageRecords(60));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  records.value = data.items ?? [];
}

onMounted(() => {
  void ensureSessionNames().catch(() => undefined);
  void loadRunning();
  void loadJobs();
  void loadRecords();
  void loadBreakers();
  stopEvents = subscribeEvents((event) => {
    if (event.type === "snapshot" || event.type === "run.created" || event.type === "run.finished") {
      void loadRunning(true);
      void loadJobs(true);
    }
    if (event.type === "snapshot" || event.type === "model.call") void loadBreakers();
    if (event.type === "usage.changed") void loadRecords();
  });
});

onBeforeUnmount(() => {
  stopEvents?.();
});
</script>

<template>
  <div class="page-body">
    <RunCenter />
    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("plat_running") }}</span>
        <span class="spacer" />
        <button type="button" class="btn btn-icon btn-ghost" :disabled="loading" :title="$t('refresh')" @click="loadRunning()">
          <Icon name="refresh" :size="15" />
        </button>
      </div>
      <div v-if="running.length" class="run-rows">
        <div v-for="item in running" :key="item.session" class="run-row">
          <button type="button" class="link-key mono truncate" @click="navigate(chatPath(item.session))">
            <ChatLabel :chat-key="item.session" />
          </button>
          <span class="muted truncate run-head">{{ item.text_head || item.error || "—" }}</span>
          <span class="muted num run-meta">{{ item.steps }} · {{ fmtRel(item.started, t) }}</span>
          <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="cancelRun(item)">
            {{ $t("cancel") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("running_none") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("orch_subjobs") }}</span>
        <div class="view-toggle">
          <button type="button" class="view-btn" :class="{ active: jobView === 'active' }" @click="jobView = 'active'">
            {{ $t("plat_running") }} {{ activeJobs.length }}
          </button>
          <button type="button" class="view-btn" :class="{ active: jobView === 'archive' }" @click="jobView = 'archive'">
            {{ $t("chat_archived") }} {{ archivedJobs.length }}
          </button>
        </div>
        <span class="spacer" />
        <button type="button" class="btn btn-icon btn-ghost" :disabled="loading" :title="$t('refresh')" @click="loadJobs()">
          <Icon name="refresh" :size="15" />
        </button>
      </div>
      <div v-if="shownJobs.length" class="run-rows">
        <div v-for="job in shownJobs" :key="job.sub_key" class="run-row">
          <span class="run-name truncate">{{ job.task || "—" }}</span>
          <button
            v-if="job.parent_chat_key"
            type="button"
            class="link-key mono truncate run-parent"
            @click="navigate(chatPath(job.parent_chat_key))"
          >
            <ChatLabel :chat-key="job.parent_chat_key" />
          </button>
          <span class="num run-meta" :class="statusClass(job.status)">{{ statusText(job.status) }}</span>
          <span class="muted num run-meta">{{ job.ms ? fmtMs(job.ms) : "" }}</span>
          <button
            v-if="job.status === 'running'"
            type="button"
            class="btn btn-xs btn-secondary"
            :disabled="busy"
            @click="cancelJob(job)"
          >
            {{ $t("cancel") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("subjobs_none") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("breakers_title") }}</span>
      </div>
      <div v-if="breakers.length" class="run-rows">
        <div v-for="breaker in breakers" :key="breaker.model" class="run-row">
          <span class="mono truncate">{{ breaker.model }}</span>
          <span class="muted num run-meta">{{ breaker.fails }}</span>
          <span class="muted num run-meta">{{ Math.ceil(breaker.cooldown_left) }}s</span>
          <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="resetOne(breaker.model)">
            {{ $t("breakers_reset") }}
          </button>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("qvq.models.no_breaker") }}</div>
    </section>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("usage_records_title") }}</span>
      </div>
      <div v-if="records.length" class="run-rows">
        <div v-for="(item, index) in records" :key="`${item.chat_key}-${item.ts}-${index}`" class="run-row record-row">
          <div class="record-main">
            <span class="record-title truncate">{{ item.name }}</span>
            <span class="muted truncate record-preview">{{ item.preview }}</span>
          </div>
          <span class="muted num run-meta">{{ item.model }}</span>
          <span class="muted num run-meta">{{ item.tokens ? fmtTokens(item.tokens) : "" }}</span>
          <span class="muted num run-meta">{{ fmtRel(item.ts, t) }}</span>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("usage_records_empty") }}</div>
    </section>
  </div>
</template>

<style scoped>
.panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.run-rows {
  display: flex;
  flex-direction: column;
  margin-top: 6px;
}

.run-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 2px;
  border-bottom: 1px solid var(--bd);
  font-size: 13px;
}

.run-row:last-child {
  border-bottom: none;
}

.link-key {
  max-width: 220px;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--accent);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.run-head {
  flex: 1;
  min-width: 0;
  font-size: 12px;
}

.run-name {
  min-width: 140px;
  font-weight: 600;
}

.run-parent {
  max-width: 200px;
}

.run-meta {
  flex-shrink: 0;
  font-size: 12px;
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

.record-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.record-title {
  font-size: 13px;
  font-weight: 600;
}

.record-preview {
  font-size: 12px;
}
</style>
