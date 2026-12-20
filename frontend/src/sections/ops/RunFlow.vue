<script setup lang="ts">
import { computed, nextTick, onMounted, watch } from "vue";
import { Handle, Position, useVueFlow, VueFlow, type Edge, type Node } from "@vue-flow/core";
import { ControlButton, Controls } from "@vue-flow/controls";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/core/dist/theme-default.css";
import "@vue-flow/controls/dist/style.css";

import type { RunEventRecord, RunRecord } from "@/api/runs";
import { t } from "@/i18n";
import { fmtMs, fmtTokens } from "@/utils/format";
import { toolInjectReasonLabel, toolOriginLabel } from "@/utils/tools";
import ChatLabel from "@/ui/ChatLabel.vue";

type FlowItem = {
  key: string;
  kind: "input" | "compaction" | "context" | "injection" | "tool" | "model" | "delivery";
  title: string;
  meta?: string;
  primary?: string;
  note?: string;
  args?: string;
  output?: string;
  chatKey?: string;
  failed?: boolean;
  match?: string;
};

type RunSpan = {
  id: string;
  kind: "tool" | "model";
  name: string;
  start: number;
  ms?: number;
  ok?: boolean;
  key?: string;
  attempt?: number;
  firstToken?: number;
  status?: number;
  origin?: string;
  owner?: string;
  access?: string;
  args?: string;
  output?: string;
  duplicate?: boolean;
};

type FlowNodeData = {
  kind: FlowItem["kind"];
  title: string;
  meta?: string;
  primary?: string;
  args?: string;
  output?: string;
  chatKey?: string;
  branch?: string;
  failed?: boolean;
  selectId?: string;
  tooltip?: string;
};

const X_STEP = 256;
const Y_ROW = 136;

const props = withDefaults(defineProps<{
  run: RunRecord;
  events: RunEventRecord[];
  runs?: RunRecord[];
  branchEvents?: Record<string, RunEventRecord[]>;
  selected?: string;
}>(), {
  runs: () => [],
  branchEvents: () => ({}),
  selected: "",
});
const emit = defineEmits<{ select: [id: string] }>();

const flow = useVueFlow("qvq-run-flow");

function textOf(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function spansOf(events: RunEventRecord[]): RunSpan[] {
  const result = new Map<string, RunSpan>();
  for (const event of events) {
    if (event.type !== "run.tool" && event.type !== "model.call") continue;
    const data = event.data;
    const id = `${event.type}:${data.span_id || data.call_id || data.step_id}`;
    const prior = result.get(id);
    const start = event.ts - (data.phase === "end" && typeof data.ms === "number" ? data.ms / 1000 : 0);
    const row: RunSpan = prior ?? {
      id,
      kind: event.type === "model.call" ? "model" : "tool",
      name: String(data.name || data.model || "—"),
      start,
    };
    const origin = textOf(data.origin);
    const owner = textOf(data.owner);
    const access = textOf(data.access);
    const args = textOf(data.arguments);
    const output = textOf(data.output);
    if (origin) row.origin = origin;
    if (owner) row.owner = owner;
    if (access) row.access = access;
    if (args) row.args = args;
    if (output) row.output = output;
    if (data.duplicate === true) row.duplicate = true;
    if (data.phase === "end") {
      row.start = Math.min(row.start, start);
      row.ms = typeof data.ms === "number" ? data.ms : undefined;
      row.ok = typeof data.ok === "boolean" ? data.ok : undefined;
      row.firstToken = typeof data.first_token_ms === "number" ? data.first_token_ms : undefined;
      row.status = typeof data.http_status === "number" ? data.http_status : undefined;
    }
    if (data.key_id) row.key = String(data.key_id);
    if (typeof data.attempt === "number") row.attempt = data.attempt;
    result.set(id, row);
  }
  return [...result.values()].sort((a, b) => a.start - b.start || a.id.localeCompare(b.id));
}

function partName(kind: string): string {
  return kind === "history" || kind === "current_message" ? t(`run_context_${kind}`) : kind;
}

function contextSummary(run: RunRecord): { total: number; text: string } | null {
  const context = run.context;
  if (!context) return null;
  const totals = new Map<string, number>();
  for (const part of [
    ...context.parts,
    { kind: "history", tokens: context.history_tokens },
    { kind: "current_message", tokens: context.user_tokens },
  ]) {
    totals.set(part.kind, (totals.get(part.kind) ?? 0) + part.tokens);
  }
  const entries = [...totals].filter(([, tokens]) => tokens > 0).sort((a, b) => b[1] - a[1]);
  const total = entries.reduce((sum, [, tokens]) => sum + tokens, 0);
  const shown = entries.slice(0, 8).map(([kind, tokens]) => `${partName(kind)} ${fmtTokens(tokens)}`);
  const extra: string[] = [];
  if (entries.length > shown.length) extra.push(`+${entries.length - shown.length}`);
  if (context.sources.length) extra.push(`${t("context_sources")} ${context.sources.length}`);
  if (context.memories.length) extra.push(`${t("run_memory_sources")} ${context.memories.length}`);
  const docs = run.retrieval?.documents.length ?? 0;
  if (docs) extra.push(`${t("run_retrieval_evidence")} ${docs}`);
  return { total, text: [...shown, ...extra].join(" · ") };
}

function stateOf(row: RunSpan): string {
  return !row.ms ? t("run_state_running") : row.ok === false ? t("run_state_failed") : row.ok === true ? t("run_state_succeeded") : t("run_unknown");
}

function deliveryText(run: RunRecord): string {
  if (run.delivery === "sent") return t("run_sent");
  if (run.delivery && ["queued", "failed", "unavailable"].includes(run.delivery)) {
    return t(`run_delivery_${run.delivery}`);
  }
  return t("run_unknown");
}

function branchLabel(run: RunRecord): string {
  if (run.kind === "handover" || run.origin === "handover") return t("run_branch_handover");
  if (run.kind === "subagent" || run.origin === "subagent") return t("run_branch_subagent");
  return run.kind || run.origin || "";
}

function buildItems(run: RunRecord, events: RunEventRecord[]): FlowItem[] {
  const result: FlowItem[] = [{
    key: "input",
    kind: "input",
    title: t("run_flow_input"),
    meta: t(`run_state_${run.state}`),
    primary: run.text_head || t("run_untitled"),
    chatKey: run.chat_key,
  }];
  for (const event of events) {
    if (event.type !== "run.note" || event.data.kind !== "compaction") continue;
    const actions = Array.isArray(event.data.actions) ? event.data.actions.map(String) : [];
    result.push({
      key: `compaction-${event.seq}`,
      kind: "compaction",
      title: t("run_flow_compaction"),
      primary: actions.join(" · ") || String(event.data.reason || ""),
      note: t("run_flow_compaction_hint"),
    });
  }
  const summary = contextSummary(run);
  if (summary) {
    result.push({
      key: "context",
      kind: "context",
      title: t("run_flow_context"),
      meta: `${fmtTokens(summary.total)} token`,
      primary: summary.text,
    });
  }
  const injection = run.tool_injection;
  if (injection && (injection.mode || injection.reason)) {
    const activated = Array.isArray(injection.activated) ? injection.activated : [];
    const parts = [
      `${injection.active_count ?? 0}/${injection.catalog_count ?? 0}`,
      `${t("run_injection_hidden")} ${injection.hidden_count ?? 0}`,
      injection.injected_tokens ? `${fmtTokens(injection.injected_tokens)} token` : "",
    ].filter(Boolean);
    if (activated.length) parts.push(`${t("run_injection_activated")} ${activated.join(", ")}`);
    result.push({
      key: "injection",
      kind: "injection",
      title: t("run_flow_injection"),
      meta: [injection.mode, toolInjectReasonLabel(injection.reason)].filter(Boolean).join(" · "),
      primary: parts.join(" · "),
    });
  }
  for (const row of spansOf(events)) {
    const bits = [stateOf(row)];
    if (row.ms != null) bits.push(fmtMs(row.ms));
    if (row.kind === "model") {
      if (row.attempt) bits.unshift(`${t("run_model_attempts")} #${row.attempt}`);
      if (row.key) bits.push(`${t("models_apikey")} ${row.key}`);
      if (row.status) bits.push(`HTTP ${row.status}`);
      if (row.firstToken != null) bits.push(`${t("run_first_token")} ${fmtMs(row.firstToken)}`);
    } else {
      const originLabel = toolOriginLabel(row.origin);
      if (originLabel) bits.push(originLabel);
      if (row.owner) bits.push(row.owner);
      if (row.duplicate) bits.push(t("tool_duplicate"));
    }
    result.push({
      key: row.id,
      kind: row.kind,
      title: row.kind === "model" ? t("run_flow_model") : t("run_flow_tool"),
      meta: bits.join(" · "),
      primary: row.name,
      args: row.kind === "tool" ? row.args : undefined,
      output: row.kind === "tool" ? row.output : undefined,
      failed: row.ok === false,
      match: row.name,
    });
  }
  result.push({
    key: "delivery",
    kind: "delivery",
    title: t("run_delivery"),
    meta: [run.model, run.total_tokens ? `${fmtTokens(run.total_tokens)} token` : ""].filter(Boolean).join(" · "),
    primary: deliveryText(run),
  });
  return result;
}

const graph = computed<{ nodes: Node<FlowNodeData>[]; edges: Edge[] }>(() => {
  const nodes: Node<FlowNodeData>[] = [];
  const edges: Edge[] = [];
  const seen = new Set<string>();
  let rowCursor = 0;

  const addChain = (
    run: RunRecord,
    events: RunEventRecord[],
    colStart: number,
    row: number,
    branch: string,
    selectable: boolean,
  ): { firstId: string; sourceForBranch: string } => {
    const items = buildItems(run, events);
    let firstId = "";
    let sourceForBranch = "";
    let lastId = "";
    let xCol = colStart;
    items.forEach((item, index) => {
      const id = `${run.id}:${item.key}`;
      const data: FlowNodeData = {
        kind: item.kind,
        title: item.title,
        meta: item.meta,
        primary: item.primary,
        args: item.args,
        output: item.output,
        chatKey: item.chatKey,
        branch: index === 0 ? branch : undefined,
        failed: item.failed,
        selectId: selectable && index === 0 ? run.id : undefined,
      };
      nodes.push({
        id,
        type: "flownode",
        position: { x: xCol * X_STEP, y: row * Y_ROW },
        data,
      });
      if (!firstId) firstId = id;
      if (lastId) {
        edges.push({
          id: `e:${lastId}->${id}`,
          source: lastId,
          target: id,
          type: "smoothstep",
          style: { stroke: "var(--tx-t)", strokeWidth: 1.2 },
        });
      }
      if (item.kind === "tool" && /spawn_agent|handover_session|subagent|handover/i.test(item.match || "")) {
        sourceForBranch = id;
      }
      lastId = id;
      xCol += 1;
    });
    return { firstId, sourceForBranch: sourceForBranch || firstId };
  };

  const addTree = (
    run: RunRecord,
    events: RunEventRecord[],
    colStart: number,
    row: number,
    branch: string,
    selectable: boolean,
  ): void => {
    if (seen.has(run.id)) return;
    seen.add(run.id);
    const chain = addChain(run, events, colStart, row, branch, selectable);
    const children = props.runs
      .filter((item) => item.parent_id === run.id && item.id !== run.id)
      .sort((a, b) => a.created_at - b.created_at || a.id.localeCompare(b.id));
    for (const child of children) {
      if (seen.has(child.id)) continue;
      const childEvents = props.branchEvents[child.id] ?? [];
      const childRow = ++rowCursor;
      const childFirst = `${child.id}:input`;
      const sourceNode = chain.sourceForBranch;
      edges.push({
        id: `branch:${sourceNode}->${childFirst}`,
        source: sourceNode,
        target: childFirst,
        type: "smoothstep",
        style: { stroke: "var(--bd-h)", strokeWidth: 1.2, strokeDasharray: "4 4" },
      });
      addTree(child, childEvents, colStart + 1, childRow, branchLabel(child), true);
    }
  };

  addTree(props.run, props.events, 0, 0, "", false);
  return { nodes, edges };
});

const nodes = computed(() => graph.value.nodes);
const edges = computed(() => graph.value.edges);

function onNodeClick(event: { node: Node<FlowNodeData> }): void {
  const id = event.node.data?.selectId;
  if (id) emit("select", id);
}

async function fitCanvas(): Promise<void> {
  await nextTick();
  await flow.fitView({ padding: 0.14, minZoom: 0.72, maxZoom: 1 });
}

onMounted(() => { void fitCanvas(); });
watch(
  () => [props.run.id, nodes.value.length] as const,
  () => { void fitCanvas(); },
);
</script>

<template>
  <div class="run-flow-canvas" :aria-label="t('run_flow_title')">
    <VueFlow
      id="qvq-run-flow"
      :nodes="nodes"
      :edges="edges"
      :nodes-draggable="false"
      :nodes-connectable="false"
      :delete-key-code="null"
      :zoom-on-scroll="false"
      :pan-on-scroll="false"
      :zoom-on-double-click="false"
      :min-zoom="0.15"
      :max-zoom="2"
      @node-click="onNodeClick"
    >
      <Controls :show-zoom="false" :show-fit-view="false" :show-interactive="false">
        <ControlButton :title="t('run_zoom_in')" :aria-label="t('run_zoom_in')" @click="flow.zoomIn()">+</ControlButton>
        <ControlButton :title="t('run_zoom_out')" :aria-label="t('run_zoom_out')" @click="flow.zoomOut()">−</ControlButton>
        <ControlButton :title="t('run_fit')" :aria-label="t('run_fit')" @click="flow.fitView({ padding: 0.14, minZoom: 0.35, maxZoom: 1 })">↔</ControlButton>
      </Controls>
      <template #node-flownode="{ data }">
        <div
          class="flow-node"
          :class="[
            `is-${data.kind}`,
            {
              'is-failed': data.failed,
              'is-clickable': Boolean(data.selectId),
              'is-selected': Boolean(data.selectId && data.selectId === selected),
            },
          ]"
          :role="data.selectId ? 'button' : undefined"
          :tabindex="data.selectId ? 0 : undefined"
          @keydown.enter="data.selectId && emit('select', data.selectId)"
        >
          <Handle type="target" :position="Position.Left" />
          <div class="flow-node-head">
            <span class="flow-node-kind">{{ data.title }}</span>
            <span v-if="data.branch" class="flow-node-chip">{{ data.branch }}</span>
            <span v-if="data.meta" class="flow-node-meta muted">{{ data.meta }}</span>
          </div>
          <div v-if="data.primary" class="flow-node-primary">{{ data.primary }}</div>
          <div v-if="data.args" class="flow-node-io mono">→ {{ data.args }}</div>
          <div v-if="data.output" class="flow-node-io mono">← {{ data.output }}</div>
          <ChatLabel v-if="data.chatKey" :chat-key="data.chatKey" />
          <Handle type="source" :position="Position.Right" />
        </div>
      </template>
    </VueFlow>
  </div>
</template>

<style scoped>
.run-flow-canvas {
  position: relative;
  height: 420px;
  min-width: 0;
  overflow: hidden;
  border: 1px solid var(--bd);
  border-radius: var(--radius-md);
  background: var(--bg-s);
}

.run-flow-canvas :deep(.vue-flow__pane) {
  background-image: radial-gradient(var(--bd-h) 1px, transparent 1px);
  background-size: 18px 18px;
}

.run-flow-canvas :deep(.vue-flow__node) {
  padding: 0;
  border: 0;
  background: transparent;
  font-family: var(--font-body);
}

.run-flow-canvas :deep(.vue-flow__handle) {
  width: 7px;
  height: 7px;
  border: 1px solid var(--bd-h);
  background: var(--bg-t);
}

.flow-node {
  width: 220px;
  max-height: 112px;
  padding: 9px 10px;
  overflow: hidden;
  display: grid;
  gap: 3px;
  border: 1px solid var(--bd);
  border-radius: var(--radius-md);
  background: var(--bg-t);
  color: var(--tx-p);
  text-align: left;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.flow-node.is-clickable {
  cursor: pointer;
}

.flow-node.is-clickable:hover,
.flow-node.is-selected {
  border-color: var(--accent);
  box-shadow: 0 0 0 2px var(--accent-ring);
}

.flow-node.is-compaction {
  border-style: dashed;
}

.flow-node.is-injection {
  border-style: dashed;
}

.flow-node-head {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.flow-node-kind {
  flex-shrink: 0;
  color: var(--tx-s);
  font-size: 11px;
  font-weight: 600;
}

.flow-node-chip {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: var(--radius-pill);
  background: var(--accent-soft);
  color: var(--tx-s);
  font-size: 10px;
  line-height: 16px;
}

.flow-node-meta {
  min-width: 0;
  margin-left: auto;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 10px;
}

.flow-node-primary {
  color: var(--tx-p);
  font-size: 12px;
  line-height: 1.45;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow-wrap: anywhere;
}

.flow-node.is-model .flow-node-primary,
.flow-node.is-tool .flow-node-primary {
  font-family: var(--font-mono);
  font-size: 11.5px;
}

.flow-node-io {
  color: var(--tx-t);
  font-size: 10px;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.flow-node.is-failed .flow-node-kind::after {
  content: " · !";
  color: var(--er-c);
}

.flow-node :deep(.chat-name) {
  color: var(--tx-t);
  font-size: 11px;
}

.run-flow-canvas :deep(.vue-flow__controls) {
  position: absolute;
  bottom: 10px;
  left: 10px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--bd);
  border-radius: var(--radius-sm);
  background: var(--bg-t);
  box-shadow: var(--shadow-card);
}

.run-flow-canvas :deep(.vue-flow__controls-button) {
  width: 32px;
  height: 32px;
  padding: 0;
  box-sizing: border-box;
  display: grid;
  place-items: center;
  border: 0;
  border-bottom: 1px solid var(--bd);
  background: transparent;
  color: var(--tx-s);
  font-size: 16px;
  font-weight: 600;
  line-height: 1;
  transition: background-color var(--dur-fast) var(--ease-smooth), color var(--dur-fast) var(--ease-smooth);
}

.run-flow-canvas :deep(.vue-flow__controls-button:last-child) {
  border-bottom: 0;
}

.run-flow-canvas :deep(.vue-flow__controls-button:hover) {
  background: var(--accent-soft);
  color: var(--accent);
}

@media (max-width: 860px) {
  .run-flow-canvas {
    height: 340px;
  }
}
</style>
