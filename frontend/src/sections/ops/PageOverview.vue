<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";

import { getTasks, type Task } from "@/api/automation";
import { type ApiResultOf } from "@/api/client";
import { getRunning, getSessions, getStatus, type RunningItem, type StatusData } from "@/api/ops";
import { chatPath, navigate } from "@/app/router";
import { noteSessionNames } from "@/app/sessionNames";
import { subscribeEvents } from "@/app/events";
import ChatLabel from "@/ui/ChatLabel.vue";
import { t } from "@/i18n";
import type { Session } from "@/sections/chat/types";
import { fmtNum, fmtPct, fmtRel, fmtTokens } from "@/utils/format";

const status = ref<StatusData | null>(null);
const running = ref<RunningItem[]>([]);
const upcoming = ref<Task[]>([]);
const recent = ref<Session[]>([]);
type Panel = "status" | "running" | "tasks" | "sessions";
const loading = reactive<Record<Panel, boolean>>({ status: true, running: true, tasks: true, sessions: true });
const errors = reactive<Record<Panel, string>>({ status: "", running: "", tasks: "", sessions: "" });

const toolCount = computed(() => Object.values(status.value?.tools ?? {}).reduce((sum, count) => sum + count, 0));
const usage = computed(() => status.value?.usage_today);
const usagePct = computed(() => usage.value?.limit ? fmtPct(usage.value.tokens, usage.value.limit) : "");
const stats = computed(() => [
  { label: t("stat_models"), value: status.value ? String(status.value.models) : "—" },
  { label: t("stat_tools"), value: status.value ? String(toolCount.value) : "—" },
  { label: t("stat_sessions"), value: status.value ? String(status.value.sessions) : "—" },
  { label: t("stat_tasks"), value: status.value ? String(status.value.tasks) : "—" },
  { label: t("stat_mcp"), value: status.value ? String(status.value.mcp.filter((item) => item.status === "connected").length) : "—" },
  { label: t("stat_usage"), value: status.value ? fmtTokens(usage.value?.tokens) : "—", note: usage.value?.limit ? usagePct.value : "" },
]);

async function loadPanel<T>(panel: Panel, request: () => Promise<ApiResultOf<T>>, apply: (data: T) => void): Promise<void> {
  if (loading[panel] && !initial) return;
  loading[panel] = true;
  errors[panel] = "";
  try {
    const data = await request();
    if (data.__http !== 200) throw new Error(String(data.error || `HTTP ${data.__http}`));
    apply(data);
  } catch (error) {
    errors[panel] = String(error);
  } finally {
    loading[panel] = false;
  }
}
let initial = true;

function load(): Promise<void> {
  const requests = [
    loadPanel("status", getStatus, (data) => { status.value = data; }),
    loadPanel("running", getRunning, (data) => { running.value = data.running ?? []; }),
    loadPanel("tasks", getTasks, (data) => {
      upcoming.value = [...(data.tasks ?? [])].filter((task) => task.next_run)
        .sort((a, b) => (a.next_run ?? 0) - (b.next_run ?? 0)).slice(0, 5);
    }),
    loadPanel("sessions", () => getSessions({ limit: 6 }), (data) => {
      recent.value = (data.sessions ?? []).filter((item) => !item.kind);
      noteSessionNames(data.sessions);
    }),
  ];
  initial = false;
  return Promise.all(requests).then(() => undefined);
}

function openSession(chatKey: string): void { navigate(chatPath(chatKey)); }
let stopEvents: (() => void) | undefined;
onMounted(() => {
  void load();
  stopEvents = subscribeEvents((event) => {
    if (event.type === "snapshot") void load();
    else if (event.type.startsWith("run.")) void loadPanel("running", getRunning, (data) => { running.value = data.running ?? []; });
    else if (event.type === "session.changed" || event.type === "usage.changed") void loadPanel("status", getStatus, (data) => { status.value = data; });
    else if (event.type === "task.changed") void load();
  });
});
onBeforeUnmount(() => stopEvents?.());
</script>

<template>
  <div class="page-body">
    <div class="stat-grid" :aria-busy="loading.status">
      <div v-for="item in stats" :key="item.label" class="stat-card">
        <span v-if="loading.status && !status" class="skeleton skeleton-text" />
        <span v-else class="stat-val">{{ item.value }}</span>
        <span class="stat-label">{{ item.label }}<template v-if="item.note"> · {{ item.note }}</template></span>
      </div>
    </div>
    <div v-if="errors.status" class="ov-error" role="status">
      <span>{{ errors.status }}</span><button type="button" class="btn btn-xs btn-secondary" @click="load">{{ $t("retry") }}</button>
    </div>
    <div class="ov-grid">
      <section class="list-panel" :aria-busy="loading.running">
        <div class="panel-head"><span class="panel-title">{{ $t("plat_running") }}</span><span v-if="running.length" class="chip chip-ok">{{ running.length }}</span></div>
        <div v-if="errors.running" class="ov-error" role="status"><span>{{ errors.running }}</span><button type="button" class="btn btn-xs btn-secondary" @click="load">{{ $t("retry") }}</button></div>
        <div v-if="loading.running && !running.length" class="ov-skeleton"><div v-for="n in 3" :key="n" class="skeleton skeleton-text" /></div>
        <div v-else-if="running.length" class="p-rows">
          <button v-for="item in running" :key="item.session" type="button" class="p-row ov-row" @click="openSession(item.session)">
            <div class="p-row-main"><ChatLabel :chat-key="item.session" detail /><span class="muted truncate ov-sub">{{ item.text_head || item.error || "—" }}</span></div>
            <span class="muted num ov-meta">{{ item.steps }} · {{ fmtRel(item.started, t) }}</span>
          </button>
        </div>
        <div v-else-if="!errors.running" class="muted empty-hint">{{ $t("running_none") }}</div>
      </section>
      <section class="list-panel" :aria-busy="loading.tasks">
        <div class="panel-head"><span class="panel-title">{{ $t("home_upcoming") }}</span></div>
        <div v-if="errors.tasks" class="ov-error" role="status"><span>{{ errors.tasks }}</span><button type="button" class="btn btn-xs btn-secondary" @click="load">{{ $t("retry") }}</button></div>
        <div v-if="loading.tasks && !upcoming.length" class="ov-skeleton"><div v-for="n in 3" :key="n" class="skeleton skeleton-text" /></div>
        <div v-else-if="upcoming.length" class="p-rows">
          <div v-for="task in upcoming" :key="task.id" class="p-row"><div class="p-row-main"><span class="truncate">{{ task.name }}</span><span class="mono muted truncate">{{ task.schedule_raw }}</span></div><span class="muted num ov-meta">{{ task.next_formatted }}</span></div>
        </div>
        <div v-else-if="!errors.tasks" class="muted empty-hint">{{ $t("home_upcoming_empty") }}</div>
      </section>
    </div>
    <section class="list-panel" :aria-busy="loading.sessions">
      <div class="panel-head"><span class="panel-title">{{ $t("home_recent") }}</span></div>
      <div v-if="errors.sessions" class="ov-error" role="status"><span>{{ errors.sessions }}</span><button type="button" class="btn btn-xs btn-secondary" @click="load">{{ $t("retry") }}</button></div>
      <div v-if="loading.sessions && !recent.length" class="ov-skeleton"><div v-for="n in 3" :key="n" class="skeleton skeleton-text" /></div>
      <div v-else-if="recent.length" class="p-rows">
        <button v-for="item in recent" :key="item.chat_key" type="button" class="p-row ov-row" @click="openSession(item.chat_key)"><div class="p-row-main"><ChatLabel :chat-key="item.chat_key" :name="item.name" detail /></div><span class="muted num ov-meta">{{ fmtNum(item.turns) }} · {{ fmtRel(item.updated, t) }}</span></button>
      </div>
      <div v-else-if="!errors.sessions" class="muted empty-hint">{{ $t("home_recent_empty") }}</div>
    </section>
    <div v-if="status" class="ov-facts muted"><span>{{ $t("qvq.ext.version") }} <span class="mono">{{ status.version }}</span></span><span>{{ $t("stat_security") }} <span class="mono">{{ status.security_level }}</span></span><span v-if="status.takeovers">{{ $t("takeovers") }} {{ status.takeovers }}</span></div>
  </div>
</template>

<style scoped>
.ov-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.ov-row { width: 100%; border: none; background: transparent; color: inherit; text-align: left; cursor: pointer; transition: background-color var(--dur-hover) var(--ease-smooth); }
.ov-row:hover { background: var(--accent-soft); }
.ov-meta { flex-shrink: 0; font-size: 12px; }
.empty-hint { margin-top: 8px; font-size: 12px; }
.ov-facts { display: flex; flex-wrap: wrap; gap: 16px; font-size: 12px; }
.ov-sub { margin-left: 32px; }
.ov-skeleton { display: grid; gap: 16px; padding: 16px 0; }
.ov-error { display: flex; align-items: center; gap: 12px; color: var(--tx-t); font-size: 12px; overflow-wrap: anywhere; }
@media (max-width: 900px) { .ov-grid { grid-template-columns: minmax(0, 1fr); } }
</style>
