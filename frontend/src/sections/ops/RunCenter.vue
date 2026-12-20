<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useQuery } from "@tanstack/vue-query";
import { answerRun, cancelRecordedRun, getRunDetail, getRuns, type RunEventRecord, type RunRecord } from "@/api/runs";
import { subscribeEvents } from "@/app/events";
import { RUN_CHAIN_BATCH, RUN_LIST_BATCH } from "@/app/constants";
import { queryClient } from "@/app/query";
import { confirm } from "@/app/confirm";
import { chatPath, navigate, useRoute } from "@/app/router";
import { sessionName } from "@/app/sessionNames";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { fmtMs, fmtTokens, fmtTs } from "@/utils/format";
import { baseChatKey } from "@/utils/chatKey";
import { toolInjectReasonLabel } from "@/utils/tools";
import ChatLabel from "@/ui/ChatLabel.vue";
import EpSelect from "@/ui/EpSelect.vue";
import RunFlow from "./RunFlow.vue";
import RunGraph from "./RunGraph.vue";
import RunTimeline from "./RunTimeline.vue";

const route = useRoute();
const sessionFilter = ref("");
const selected = ref("");
const view = ref<"flow" | "list" | "graph">("flow");
const busy = ref(false);
const runLimit = ref(RUN_LIST_BATCH);
const chainLimit = ref(RUN_CHAIN_BATCH);
const pendingRoute = ref("");
let lastParam = "";
const queryKey = computed(() => ["runs"]);
const runsQuery = useQuery({
  queryKey,
  queryFn: async ({ signal }) => {
    const data = await getRuns("", signal);
    if (data.__http !== 200) throw new Error(String(data.error || `HTTP ${data.__http}`));
    return { runs: data.runs, total: data.total };
  },
});

function sessionKeyOf(run: RunRecord): string {
  return baseChatKey(run.chat_key || "");
}

function stateClass(state: string): Record<string, boolean> {
  return {
    "is-active": ["queued", "running", "waiting"].includes(state),
    "is-failed": ["failed", "interrupted"].includes(state),
  };
}

function selectDefault(rows: RunRecord[]): void {
  selected.value = rows.find((row) => !row.parent_id)?.id ?? rows[0]?.id ?? "";
}

const allRuns = computed(() => runsQuery.data.value?.runs ?? []);
const runs = computed(() => allRuns.value.filter((run) => !sessionFilter.value || sessionKeyOf(run) === sessionFilter.value));
const shownRuns = computed(() => runs.value.slice(0, runLimit.value));
const detailQuery = useQuery({
  queryKey: computed(() => ["run-detail", selected.value]),
  enabled: computed(() => Boolean(selected.value)),
  queryFn: async () => {
    const data = await getRunDetail(selected.value);
    if (data.__http !== 200) throw new Error(String(data.error || `HTTP ${data.__http}`));
    return data;
  },
});
const selectedRun = computed<RunRecord | undefined>(() => {
  const found = runs.value.find((run) => run.id === selected.value);
  if (found) return found;
  const detail = detailQuery.data.value?.run;
  return detail && detail.id === selected.value ? detail : undefined;
});
const branchIds = computed(() => {
  const children = new Map<string, string[]>();
  for (const run of allRuns.value) {
    if (!run.parent_id || run.parent_id === run.id) continue;
    const list = children.get(run.parent_id) ?? [];
    list.push(run.id);
    children.set(run.parent_id, list);
  }
  const ids = new Set<string>();
  const walk = (id: string): void => {
    for (const child of children.get(id) ?? []) {
      if (ids.has(child)) continue;
      ids.add(child);
      walk(child);
    }
  };
  if (selected.value) walk(selected.value);
  return ids;
});
const branchQuery = useQuery({
  queryKey: computed(() => ["run-branches", selected.value, [...branchIds.value].sort().join(",")]),
  enabled: computed(() => branchIds.value.size > 0),
  queryFn: async () => {
    const entries = await Promise.all([...branchIds.value].map(async (id) => {
      try {
        const data = await getRunDetail(id);
        return [id, data.__http === 200 ? data.events ?? [] : []] as const;
      } catch {
        return [id, []] as const;
      }
    }));
    return Object.fromEntries(entries) as Record<string, RunEventRecord[]>;
  },
});
const branchEvents = computed(() => branchQuery.data.value ?? {});
const sessionKeys = computed(() => {
  const keys = new Set<string>();
  for (const run of allRuns.value) {
    const key = sessionKeyOf(run);
    if (key) keys.add(key);
  }
  if (sessionFilter.value) keys.add(sessionFilter.value);
  return [...keys].sort((a, b) => {
    const latest = (key: string): number => allRuns.value.find((run) => sessionKeyOf(run) === key)?.created_at ?? 0;
    return latest(b) - latest(a) || a.localeCompare(b);
  });
});
const sessionOptions = computed(() => [
  { value: "", label: t("run_all_sessions") },
  ...sessionKeys.value.map((key) => ({ value: key, label: sessionName(key) || key })),
]);
const runOptions = computed(() =>
  runs.value.map((run) => ({
    value: run.id,
    label: `${kindLabel(run) ? `${kindLabel(run)} · ` : ""}${stateText(run.state)} · ${fmtTs(run.created_at)} · ${run.text_head || t("run_untitled")}`,
  })),
);
const chainSession = computed(() => {
  if (sessionFilter.value) return sessionFilter.value;
  return selectedRun.value ? sessionKeyOf(selectedRun.value) : "";
});
const chainRuns = computed(() => {
  const key = chainSession.value;
  if (!key) return [];
  return allRuns.value
    .filter((run) => sessionKeyOf(run) === key)
    .slice()
    .sort((a, b) => a.created_at - b.created_at || a.id.localeCompare(b.id));
});
const shownChainRuns = computed(() => chainRuns.value.slice(Math.max(0, chainRuns.value.length - chainLimit.value)));
const chainOffset = computed(() => Math.max(0, chainRuns.value.length - chainLimit.value));
const activeCount = computed(() => runs.value.filter((run) => ["queued", "running", "waiting"].includes(run.state)).length);
const failedCount = computed(() => runs.value.filter((run) => ["failed", "interrupted"].includes(run.state)).length);
const totalTokens = computed(() => runs.value.reduce((sum, run) => sum + (run.total_tokens ?? 0), 0));
const linkedIds = computed(() => {
  const ids = new Set<string>();
  const known = new Set(runs.value.map((run) => run.id));
  for (const run of runs.value) {
    if (run.parent_id && known.has(run.parent_id)) {
      ids.add(run.id);
      ids.add(run.parent_id);
    }
    if (run.cause_id && known.has(run.cause_id)) {
      ids.add(run.id);
      ids.add(run.cause_id);
    }
  }
  return ids;
});
const hasRelations = computed(() => linkedIds.value.size > 0);
const graphRuns = computed(() => runs.value.filter((run) => linkedIds.value.has(run.id)));

function applyRouteParam(): void {
  const raw = pendingRoute.value;
  if (!raw) return;
  if (raw.startsWith("session/")) {
    const match = /^session\/([^/]+)(?:\/at\/([0-9]+(?:\.[0-9]+)?))?$/.exec(raw);
    if (!match) return;
    const wanted = baseChatKey(decodeURIComponent(match[1] ?? ""));
    const at = match[2] ? Number(match[2]) : 0;
    sessionFilter.value = wanted;
    pendingRoute.value = "";
    if (at > 0) {
      let nearest = "";
      let best = Number.POSITIVE_INFINITY;
      for (const run of runs.value) {
        const stamp = Number(run.finished_at || run.created_at || 0);
        const diff = Math.abs(stamp - at);
        if (diff < best) {
          best = diff;
          nearest = run.id;
        }
      }
      if (nearest) {
        selected.value = nearest;
        return;
      }
    }
    if (!runs.value.some((run) => run.id === selected.value)) selectDefault(runs.value);
    return;
  }
  const id = decodeURIComponent(raw);
  const found = allRuns.value.find((run) => run.id === id);
  if (!found) return;
  sessionFilter.value = sessionKeyOf(found);
  selected.value = found.id;
  pendingRoute.value = "";
}

watch(
  () => route.param,
  (param) => {
    if (!param) {
      if (lastParam) {
        sessionFilter.value = "";
        selected.value = "";
        pendingRoute.value = "";
      }
      lastParam = "";
      return;
    }
    lastParam = param;
    pendingRoute.value = param;
    applyRouteParam();
  },
  { immediate: true },
);
watch(allRuns, () => { applyRouteParam(); }, { immediate: true });
watch(sessionFilter, () => {
  runLimit.value = RUN_LIST_BATCH;
  chainLimit.value = RUN_CHAIN_BATCH;
  if (!runs.value.some((row) => row.id === selected.value)) selectDefault(runs.value);
});
watch(chainSession, () => {
  chainLimit.value = RUN_CHAIN_BATCH;
});
watch(runs, (rows) => {
  if (!rows.some((row) => row.id === selected.value)) selectDefault(rows);
}, { immediate: true });
watch(hasRelations, (linked) => {
  if (!linked && view.value === "graph") view.value = "flow";
});

function openGraph(): void {
  if (!hasRelations.value) return;
  if (!graphRuns.value.some((run) => run.id === selected.value)) selected.value = graphRuns.value[0]?.id ?? selected.value;
  view.value = "graph";
}

function stateText(state: string): string {
  return t(`run_state_${state}`);
}

function kindLabel(run: RunRecord): string {
  if (run.kind === "handover" || run.origin === "handover") return t("run_branch_handover");
  if (run.kind === "subagent" || run.origin === "subagent") return t("run_branch_subagent");
  return "";
}

async function cancel(run: RunRecord): Promise<void> {
  if (!(await confirm(t("run_cancel_confirm")))) return;
  busy.value = true;
  try {
    const result = await cancelRecordedRun(run.id);
    if (result.__http !== 200 || !result.ok) throw new Error(String(result.error || t("operation_failed")));
    await runsQuery.refetch();
  } catch (error) { toast(String(error), "er"); }
  finally { busy.value = false; }
}
async function answer(run: RunRecord, accepted: boolean): Promise<void> {
  if (!run.interaction) return;
  busy.value = true;
  try {
    const result = await answerRun(run.id, run.interaction.id, accepted);
    if (result.__http !== 200 || !result.ok) throw new Error(String(result.error || t("operation_failed")));
    await runsQuery.refetch();
  } catch (error) { toast(String(error), "er"); }
  finally { busy.value = false; }
}
let stopEvents: (() => void) | undefined;
onMounted(() => {
  stopEvents = subscribeEvents((event) => {
    if (event.type === "snapshot" && Array.isArray(event.data.runs)) {
      const rows = event.data.runs as RunRecord[];
      queryClient.setQueryData(queryKey.value, { runs: rows, total: rows.length });
    } else if (event.data.run && typeof event.data.run === "object") {
      const row = event.data.run as RunRecord;
      queryClient.setQueryData<{ runs: RunRecord[]; total: number }>(queryKey.value, (prior) => {
        const rows = [...(prior?.runs ?? [])];
        const index = rows.findIndex((run) => run.id === row.id);
        if (index < 0) rows.unshift(row); else rows[index] = row;
        return { runs: rows, total: rows.length };
      });
    }
    if (event.run_id === selected.value) {
      void queryClient.invalidateQueries({ queryKey: ["run-detail", selected.value] });
    } else if (event.run_id && branchIds.value.has(event.run_id)) {
      void queryClient.invalidateQueries({ queryKey: ["run-branches", selected.value] });
    }
  });
});
onBeforeUnmount(() => stopEvents?.());
</script>

<template>
  <section class="list-panel run-center">
    <div class="panel-head">
      <span class="panel-title">{{ $t("run_flow_title") }}</span><span class="spacer" />
      <div class="view-toggle">
        <button type="button" class="view-btn" :class="{ active: view === 'flow' }" @click="view = 'flow'">{{ $t("run_flow_view") }}</button>
        <button type="button" class="view-btn" :class="{ active: view === 'list' }" @click="view = 'list'">{{ $t("run_list") }}</button>
        <button v-if="hasRelations" type="button" class="view-btn" :class="{ active: view === 'graph' }" @click="openGraph">{{ $t("run_graph_view") }}</button>
      </div>
      <button type="button" class="btn btn-xs btn-secondary" @click="runsQuery.refetch()">{{ $t("refresh") }}</button>
    </div>
    <div class="run-summary">
      <span>{{ $t("plat_running") }} <b class="num">{{ activeCount }}</b></span>
      <span>{{ $t("run_state_failed") }} <b class="num">{{ failedCount }}</b></span>
      <span>Token <b class="num">{{ fmtTokens(totalTokens) }}</b></span>
      <EpSelect v-model="sessionFilter" :options="sessionOptions" searchable />
    </div>
    <div v-if="runsQuery.isPending.value" class="skeleton skeleton-text" />
    <div v-else-if="runsQuery.error.value" class="text-er" role="status">{{ runsQuery.error.value.message }}</div>
    <div v-else-if="!runs.length" class="muted empty-hint">{{ $t("run_empty") }}</div>
    <template v-else>
      <div v-if="view === 'flow'" class="flow-layout">
        <div class="flow-runs" role="listbox" :aria-label="$t('run_flow_title')">
          <button
            v-for="run in shownRuns"
            :key="run.id"
            type="button"
            class="flow-run"
            :class="{ selected: run.id === selected }"
            role="option"
            :aria-selected="run.id === selected"
            @click="selected = run.id"
          >
            <span class="flow-run-top">
              <span class="flow-run-state" :class="stateClass(run.state)">
                {{ kindLabel(run) ? `${kindLabel(run)} · ` : "" }}{{ stateText(run.state) }}
              </span>
              <span class="flow-run-time muted num">{{ fmtTs(run.created_at) }}</span>
            </span>
            <span class="flow-run-text truncate">{{ run.text_head || $t("run_untitled") }}</span>
            <span class="flow-run-chat truncate"><ChatLabel :chat-key="run.chat_key" /></span>
          </button>
          <button
            v-if="runs.length > shownRuns.length"
            type="button"
            class="flow-more"
            @click="runLimit += RUN_LIST_BATCH"
          >
            {{ $t("run_load_more").replace("{n}", String(runs.length - shownRuns.length)) }}
          </button>
        </div>
        <div class="flow-pane">
          <div v-if="detailQuery.isPending.value" class="skeleton skeleton-text" />
          <div v-else-if="detailQuery.error.value" class="text-er" role="status">{{ detailQuery.error.value.message }}</div>
          <template v-else-if="selectedRun">
            <div class="flow-mobile-pick">
              <EpSelect v-model="selected" :options="runOptions" searchable />
            </div>
            <section v-if="chainRuns.length > 1" class="session-chain" :aria-label="$t('run_session_chain')">
              <div class="panel-head session-chain-head">
                <span class="panel-title">{{ $t("run_session_chain") }}</span>
                <span class="muted">{{ $t("run_session_chain_hint") }}</span>
                <span class="spacer" />
                <span class="muted num">{{ chainRuns.length }}</span>
                <ChatLabel v-if="chainSession" :chat-key="chainSession" />
              </div>
              <div class="session-chain-list" role="listbox" :aria-label="$t('run_session_chain')">
                <button
                  v-if="chainRuns.length > shownChainRuns.length"
                  type="button"
                  class="chain-more"
                  @click="chainLimit += RUN_CHAIN_BATCH"
                >
                  {{ $t("run_load_older").replace("{n}", String(chainRuns.length - shownChainRuns.length)) }}
                </button>
                <button
                  v-for="(item, index) in shownChainRuns"
                  :key="item.id"
                  type="button"
                  class="chain-row"
                  :class="{ selected: item.id === selected }"
                  role="option"
                  :aria-selected="item.id === selected"
                  @click="selected = item.id"
                >
                  <span class="chain-index muted num">{{ chainOffset + index + 1 }}</span>
                  <span class="chain-main">
                    <span class="chain-meta">
                      <span class="chain-state" :class="stateClass(item.state)">
                        {{ kindLabel(item) ? `${kindLabel(item)} · ` : "" }}{{ stateText(item.state) }}
                      </span>
                      <span class="muted num">{{ fmtTs(item.created_at) }}</span>
                      <span v-if="item.model" class="mono muted truncate">{{ item.model }}</span>
                      <span v-if="item.tool_calls" class="muted num">{{ item.tool_calls }} {{ $t("run_flow_tool") }}</span>
                      <span class="muted num">{{ fmtTokens(item.total_tokens) }} token</span>
                    </span>
                    <span class="chain-text truncate">{{ item.text_head || $t("run_untitled") }}</span>
                  </span>
                </button>
              </div>
            </section>
            <div class="flow-pane-head">
              <div class="flow-pane-meta">
                <span class="mono muted">{{ selectedRun.id }}</span>
                <span class="muted">{{ stateText(selectedRun.state) }}</span>
                <span class="mono muted">{{ selectedRun.model || "—" }}</span>
                <span class="muted num">{{ fmtTokens(selectedRun.total_tokens) }} token</span>
              </div>
              <span class="spacer" />
              <button type="button" class="btn btn-xs btn-secondary" @click="navigate(chatPath(selectedRun.chat_key))">{{ $t("run_open_chat") }}</button>
              <button v-if="['queued', 'running', 'waiting'].includes(selectedRun.state)" type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="cancel(selectedRun)">{{ $t("cancel") }}</button>
            </div>
            <div v-if="selectedRun.budget?.enabled" class="muted run-facts flow-facts">
              <span>{{ $t("budget_settings") }} · {{ $t(`budget_source_${selectedRun.budget.source}`) }} · {{ $t(`budget_preset_${selectedRun.budget.preset}`) }}</span>
              <span v-for="behavior in selectedRun.budget.behaviors" :key="behavior">{{ $t(`budget_behavior_${behavior}`) }}</span>
            </div>
            <div v-if="selectedRun.tool_injection" class="muted run-facts flow-facts">
              <span>{{ $t("run_flow_injection") }} · {{ selectedRun.tool_injection.mode }} · {{ toolInjectReasonLabel(selectedRun.tool_injection.reason) }}</span>
              <span>{{ selectedRun.tool_injection.active_count ?? 0 }}/{{ selectedRun.tool_injection.catalog_count ?? 0 }}</span>
              <span>{{ $t("run_injection_hidden") }} {{ selectedRun.tool_injection.hidden_count ?? 0 }}</span>
              <span>{{ fmtTokens(selectedRun.tool_injection.injected_tokens || 0) }} token</span>
              <span v-if="selectedRun.tool_injection.activated?.length">{{ $t("run_injection_activated") }}: {{ selectedRun.tool_injection.activated.join(", ") }}</span>
            </div>
            <div v-if="selectedRun.error" class="text-er" role="status">{{ selectedRun.error }}</div>
            <div v-if="selectedRun.interaction" class="run-interaction">
              <span>{{ selectedRun.interaction.prompt }}</span>
              <button type="button" class="btn btn-xs btn-primary" :disabled="busy" @click="answer(selectedRun, true)">{{ $t("run_accept") }}</button>
              <button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="answer(selectedRun, false)">{{ $t("run_decline") }}</button>
            </div>
            <RunFlow
              :run="selectedRun"
              :events="detailQuery.data.value?.events ?? []"
              :runs="runs"
              :branch-events="branchEvents"
              :selected="selected"
              @select="selected = $event"
            />
            <section class="flow-detail">
              <div class="panel-head flow-detail-head">
                <span class="panel-title">{{ $t("run_detail") }}</span>
                <span class="muted mono">{{ selectedRun.id }}</span>
              </div>
              <RunTimeline :run="selectedRun" :events="detailQuery.data.value?.events ?? []" />
            </section>
          </template>
        </div>
      </div>
      <RunGraph v-else-if="view === 'graph'" :runs="graphRuns" :selected="selected" @select="selected = $event" />
      <div v-else class="run-table"><button v-for="run in shownRuns" :key="run.id" type="button" class="run-table-row" :class="{ selected: selected === run.id }" @click="selected = run.id"><span>{{ $t(`run_state_${run.state}`) }}</span><ChatLabel :chat-key="run.chat_key" /><span class="truncate muted">{{ run.text_head }}</span><span class="num muted">{{ run.finished_at ? fmtMs(run.duration * 1000) : '—' }}</span></button><button v-if="runs.length > shownRuns.length" type="button" class="flow-more" @click="runLimit += RUN_LIST_BATCH">{{ $t("run_load_more").replace("{n}", String(runs.length - shownRuns.length)) }}</button></div>
      <section v-if="selectedRun && view !== 'flow'" class="run-detail">
        <div class="panel-head"><span class="panel-title">{{ $t("run_detail") }}</span><span class="muted mono">{{ selectedRun.id }}</span><span class="spacer" /><button type="button" class="btn btn-xs btn-secondary" @click="navigate(chatPath(selectedRun.chat_key))">{{ $t("run_open_chat") }}</button><button v-if="['queued', 'running', 'waiting'].includes(selectedRun.state)" type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="cancel(selectedRun)">{{ $t("cancel") }}</button></div>
        <div class="run-facts"><span>{{ $t(`run_state_${selectedRun.state}`) }}</span><span class="mono muted">{{ selectedRun.model || '—' }}</span><span class="muted">{{ fmtTokens(selectedRun.total_tokens) }} token</span><span class="muted">{{ $t("run_delivery") }}: {{ selectedRun.delivery === 'sent' ? $t('run_sent') : ['queued', 'failed', 'unavailable'].includes(selectedRun.delivery ?? '') ? $t(`run_delivery_${selectedRun.delivery}`) : $t('run_unknown') }}</span></div>
        <div v-if="selectedRun.budget?.enabled" class="muted run-facts"><span>{{ $t('budget_settings') }} · {{ $t(`budget_source_${selectedRun.budget.source}`) }} · {{ $t(`budget_preset_${selectedRun.budget.preset}`) }}</span><span v-for="behavior in selectedRun.budget.behaviors" :key="behavior">{{ $t(`budget_behavior_${behavior}`) }}</span></div>
        <div v-if="selectedRun.tool_injection" class="muted run-facts"><span>{{ $t("run_flow_injection") }} · {{ selectedRun.tool_injection.mode }} · {{ toolInjectReasonLabel(selectedRun.tool_injection.reason) }}</span><span>{{ selectedRun.tool_injection.active_count ?? 0 }}/{{ selectedRun.tool_injection.catalog_count ?? 0 }} · {{ $t("run_injection_hidden") }} {{ selectedRun.tool_injection.hidden_count ?? 0 }} · {{ fmtTokens(selectedRun.tool_injection.injected_tokens || 0) }} token</span><span v-if="selectedRun.tool_injection.activated?.length">{{ $t("run_injection_activated") }}: {{ selectedRun.tool_injection.activated.join(", ") }}</span></div>
        <div v-if="selectedRun.error" class="text-er" role="status">{{ selectedRun.error }}</div>
        <div v-if="selectedRun.interaction" class="run-interaction"><span>{{ selectedRun.interaction.prompt }}</span><button type="button" class="btn btn-xs btn-primary" :disabled="busy" @click="answer(selectedRun, true)">{{ $t("run_accept") }}</button><button type="button" class="btn btn-xs btn-secondary" :disabled="busy" @click="answer(selectedRun, false)">{{ $t("run_decline") }}</button></div>
        <div v-if="detailQuery.isPending.value" class="skeleton skeleton-text" />
        <div v-else-if="detailQuery.error.value" class="text-er" role="status">{{ detailQuery.error.value.message }}</div>
        <RunTimeline v-else :run="selectedRun" :events="detailQuery.data.value?.events ?? []" />
      </section>
    </template>
  </section>
</template>

<style scoped>
.run-center { min-width: 0; }
.run-summary, .run-facts { display: flex; align-items: center; flex-wrap: wrap; gap: 20px; padding: 12px 0; font-size: 12px; }
.run-summary > :last-child { max-width: 320px; margin-left: auto; }
.run-detail { padding-top: 16px; border-top: 1px solid var(--bd); }
.run-interaction { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; padding: 12px 0; }
.run-interaction > :first-child { flex: 1; min-width: 180px; }
.run-table-row { display: grid; grid-template-columns: 90px minmax(120px, 1fr) minmax(120px, 2fr) 80px; width: 100%; gap: 16px; text-align: left; padding: 12px 0; border: 0; border-bottom: 1px solid var(--bd); background: none; color: inherit; cursor: pointer; }
.run-table-row.selected { background: var(--accent-soft); }
.flow-layout { display: grid; grid-template-columns: minmax(220px, 290px) minmax(0, 1fr); gap: 24px; align-items: start; }
.flow-mobile-pick { display: none; }
.flow-runs { display: flex; flex-direction: column; min-width: 0; }
.flow-run { display: flex; flex-direction: column; gap: 4px; width: 100%; padding: 12px 10px; border: 0; border-bottom: 1px solid var(--bd); border-radius: 0; background: transparent; color: inherit; text-align: left; cursor: pointer; transition: background-color var(--dur-fast) var(--ease-smooth); }
.flow-run:last-child { border-bottom: 0; }
.flow-run:hover, .flow-run.selected { background: var(--accent-soft); }
.flow-more, .chain-more { width: 100%; padding: 10px 8px; border: 0; border-top: 1px solid var(--bd); border-radius: 0; background: transparent; color: var(--tx-t); font-size: 12px; text-align: left; cursor: pointer; transition: background-color var(--dur-fast) var(--ease-smooth); }
.flow-more:hover, .chain-more:hover { background: var(--accent-soft); color: var(--tx-p); }
.flow-run-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.flow-run-state { font-size: 11px; color: var(--tx-t); }
.flow-run-state.is-active { color: var(--accent); }
.flow-run-state.is-failed { color: var(--er-c); }
.flow-run-time { flex-shrink: 0; font-size: 11px; }
.flow-run-text { color: var(--tx-p); font-size: 13px; font-weight: 500; }
.flow-run-chat { font-size: 11px; }
.flow-run-chat :deep(.chat-name) { color: var(--tx-t); font-size: 11px; }
.flow-pane { min-width: 0; padding: 0; }
.flow-pane-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 2px 0 12px; border-bottom: 1px solid var(--bd); }
.flow-pane-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; min-width: 0; font-size: 12px; }
.flow-facts { padding: 8px 0; gap: 8px 16px; }
.flow-detail { margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--bd); }
.flow-detail-head { padding-bottom: 4px; }
.session-chain { padding-bottom: 14px; border-bottom: 1px solid var(--bd); }
.session-chain-head { flex-wrap: wrap; gap: 4px 10px; padding-bottom: 4px; }
.session-chain-head .panel-title { flex-shrink: 0; }
.session-chain-list { display: flex; flex-direction: column; margin-top: 6px; }
.chain-row { display: grid; grid-template-columns: 24px minmax(0, 1fr); gap: 8px; width: 100%; padding: 9px 8px; border: 0; border-bottom: 1px solid var(--bd); border-radius: 0; background: transparent; color: inherit; text-align: left; cursor: pointer; transition: background-color var(--dur-fast) var(--ease-smooth); }
.chain-row:last-child { border-bottom: 0; }
.chain-row:hover, .chain-row.selected { background: var(--accent-soft); }
.chain-index { padding-top: 1px; font-size: 11px; }
.chain-main { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.chain-meta { display: flex; align-items: center; flex-wrap: wrap; gap: 4px 10px; font-size: 11px; }
.chain-state { color: var(--tx-t); }
.chain-state.is-active { color: var(--accent); }
.chain-state.is-failed { color: var(--er-c); }
.chain-text { color: var(--tx-p); font-size: 13px; }
@media (max-width: 860px) { .run-table-row { grid-template-columns: 80px minmax(0, 1fr); } .run-summary > :last-child { max-width: 100%; margin-left: 0; } .flow-layout { grid-template-columns: minmax(0, 1fr); gap: 16px; } .flow-runs { display: none; } .flow-mobile-pick { display: block; margin-bottom: 12px; } .session-chain { display: none; } .flow-pane { padding: 0; } }
</style>
