<script setup lang="ts">
import { computed } from "vue";
import { Handle, Position, useVueFlow, VueFlow, type Edge, type Node } from "@vue-flow/core";
import { ControlButton, Controls } from "@vue-flow/controls";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/core/dist/theme-default.css";
import "@vue-flow/controls/dist/style.css";
import type { RunRecord } from "@/api/runs";
import { RUN_NODE_PREVIEW_CHARS } from "@/app/constants";
import { t } from "@/i18n";
import ChatLabel from "@/ui/ChatLabel.vue";

const props = defineProps<{ runs: RunRecord[]; selected: string }>();
const emit = defineEmits<{ select: [id: string] }>();
const flow = useVueFlow("qvq-execution-graph");
const nodes = computed<Node[]>(() => {
  const rows = [...props.runs].sort((a, b) => a.created_at - b.created_at || a.id.localeCompare(b.id));
  const byId = new Map(rows.map((run) => [run.id, run]));
  function depth(run: RunRecord, seen = new Set<string>()): number {
    if (seen.has(run.id)) return 0;
    seen.add(run.id);
    const parent = byId.get(run.parent_id || run.cause_id);
    return parent ? depth(parent, seen) + 1 : 0;
  }
  return rows.map((run, index) => ({ id: run.id, type: "run", position: { x: depth(run) * 290, y: index * 120 }, data: run }));
});
const edges = computed<Edge[]>(() => {
  const ids = new Set(props.runs.map((run) => run.id));
  return props.runs.flatMap((run) => {
    const links: Edge[] = [];
    if (run.parent_id && ids.has(run.parent_id)) links.push({ id: `dispatch:${run.id}`, source: run.parent_id, target: run.id, label: t("run_dispatch"), type: "smoothstep" });
    if (run.cause_id && ids.has(run.cause_id)) links.push({ id: `report:${run.id}`, source: run.cause_id, target: run.id, label: t("run_report"), type: "smoothstep", style: { strokeDasharray: "5 4" } });
    return links;
  });
});
const incomplete = computed(() => props.runs.some((run) => (run.parent_id && !props.runs.some((row) => row.id === run.parent_id)) || (run.cause_id && !props.runs.some((row) => row.id === run.cause_id))));
</script>

<template>
  <div class="run-graph" :aria-label="$t('run_graph')">
    <p v-if="incomplete" class="muted graph-note">{{ $t("run_partial_graph") }}</p>
    <VueFlow id="qvq-execution-graph" :nodes="nodes" :edges="edges" :nodes-draggable="false" :nodes-connectable="false" :delete-key-code="null" fit-view-on-init :min-zoom="0.15" :max-zoom="2">
      <Controls :show-zoom="false" :show-fit-view="false" :show-interactive="false">
        <ControlButton :title="$t('run_zoom_in')" :aria-label="$t('run_zoom_in')" @click="flow.zoomIn()">+</ControlButton>
        <ControlButton :title="$t('run_zoom_out')" :aria-label="$t('run_zoom_out')" @click="flow.zoomOut()">−</ControlButton>
        <ControlButton :title="$t('run_fit')" :aria-label="$t('run_fit')" @click="flow.fitView()">↔</ControlButton>
      </Controls>
      <template #node-run="{ data }">
        <div class="graph-node" :class="[`is-${data.state}`, { selected: data.id === selected }]">
          <Handle type="target" :position="Position.Left" />
          <button type="button" class="node-button" @click="emit('select', data.id)">
            <span class="node-head"><span>{{ $t(`run_state_${data.state}`) }}</span><span class="muted">{{ data.origin }}</span></span>
            <ChatLabel :chat-key="data.chat_key" />
            <span class="node-task">{{ (data.text_head || $t('run_untitled')).slice(0, RUN_NODE_PREVIEW_CHARS) }}</span>
          </button>
          <Handle type="source" :position="Position.Right" />
        </div>
      </template>
    </VueFlow>
    <div class="graph-list" :aria-label="$t('run_list')">
      <button v-for="run in runs" :key="run.id" type="button" class="graph-list-row" :class="{ selected: selected === run.id }" @click="emit('select', run.id)">
        <span>{{ $t(`run_state_${run.state}`) }}</span><ChatLabel :chat-key="run.chat_key" /><span class="muted truncate">{{ run.text_head || $t('run_untitled') }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.run-graph { height: 520px; min-width: 0; position: relative; border: 1px solid var(--bd); border-radius: var(--radius-md); background: transparent; }
.graph-node { width: 240px; background: var(--bg-t); border: 1px solid var(--bd); border-radius: var(--radius-md); box-shadow: 0 1px 2px var(--sh); }
.graph-node.selected { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent-ring); }
.node-button { border: 0; color: inherit; background: none; width: 100%; text-align: left; padding: 10px 12px; display: grid; gap: 7px; cursor: pointer; }
.node-head { display: flex; justify-content: space-between; gap: 12px; font-size: 11px; color: var(--tx-s); }
.node-task { font-size: 12px; line-height: 18px; max-height: 36px; overflow: hidden; }
.run-graph :deep(.vue-flow__handle) { width: 2px; height: 2px; opacity: 0; border: 0; }
.graph-note { position: absolute; top: 0; left: 12px; z-index: 2; font-size: 12px; }
.graph-list { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
.graph-list:focus-within { position: relative; width: auto; height: auto; clip-path: none; }
.graph-list-row { display: grid; gap: 6px; background: none; color: inherit; border: 0; border-bottom: 1px solid var(--bd); padding: 12px; text-align: left; width: 100%; cursor: pointer; }
.graph-list-row.selected { background: var(--accent-soft); }
.run-graph :deep(.vue-flow__controls) {
  margin: 12px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--bd);
  border-radius: var(--radius-sm);
  background: var(--bg-t);
  box-shadow: var(--shadow-card);
}
.run-graph :deep(.vue-flow__controls-button) {
  width: 34px;
  height: 34px;
  padding: 0;
  box-sizing: border-box;
  display: grid;
  place-items: center;
  border: 0;
  border-bottom: 1px solid var(--bd);
  background: transparent;
  color: var(--tx-s);
  font-size: 17px;
  font-weight: 600;
  line-height: 1;
  transition: background-color var(--dur-fast) var(--ease-smooth), color var(--dur-fast) var(--ease-smooth);
}
.run-graph :deep(.vue-flow__controls-button:last-child) { border-bottom: 0; }
.run-graph :deep(.vue-flow__controls-button:hover) { background: var(--accent-soft); color: var(--accent); }
@media (max-width: 860px) { .run-graph { height: auto; } .run-graph :deep(.vue-flow) { display: none; } .graph-list { display: grid; position: static; width: auto; height: auto; overflow: visible; clip-path: none; } }
</style>
