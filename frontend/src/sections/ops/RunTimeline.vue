<script setup lang="ts">
import { computed } from "vue";
import type { RunEventRecord, RunRecord } from "@/api/runs";
import { chatPath, navigate } from "@/app/router";
import { t } from "@/i18n";
import ChatLabel from "@/ui/ChatLabel.vue";
import { fmtCost, fmtMs, fmtTokens, fmtTs } from "@/utils/format";
import { toolOriginLabel } from "@/utils/tools";

const props = defineProps<{ events: RunEventRecord[]; run?: RunRecord }>();
type Span = { id: string; kind: string; name: string; start: number; end?: number; ms?: number; ok?: boolean; key?: string; attempt?: number; firstToken?: number; status?: number; origin?: string; owner?: string; args?: string; output?: string; duplicate?: boolean };
const spans = computed(() => {
  const result = new Map<string, Span>();
  for (const event of props.events) {
    if (event.type !== "run.tool" && event.type !== "model.call") continue;
    const data = event.data;
    const id = `${event.type}:${data.span_id || data.call_id || data.step_id}`;
    const row = result.get(id) ?? { id, kind: event.type, name: String(data.name || data.model || "—"), start: event.ts - (data.phase === "end" && typeof data.ms === "number" ? data.ms / 1000 : 0) };
    if (typeof data.origin === "string" && data.origin) row.origin = data.origin;
    if (typeof data.owner === "string" && data.owner) row.owner = data.owner;
    if (typeof data.arguments === "string" && data.arguments) row.args = data.arguments;
    if (typeof data.output === "string" && data.output) row.output = data.output;
    if (data.duplicate === true) row.duplicate = true;
    if (data.phase === "end") {
      row.end = event.ts;
      row.ms = typeof data.ms === "number" ? data.ms : undefined;
      row.ok = typeof data.ok === "boolean" ? data.ok : undefined;
      row.firstToken = typeof data.first_token_ms === "number" ? data.first_token_ms : undefined;
      row.status = typeof data.http_status === "number" ? data.http_status : undefined;
    }
    if (data.key_id) row.key = String(data.key_id);
    if (typeof data.attempt === "number") row.attempt = data.attempt;
    result.set(id, row);
  }
  return [...result.values()];
});
const models = computed(() => spans.value.filter(span => span.kind === "model.call"));
const origin = computed(() => Math.min(...spans.value.map(row => row.start)));
const scale = computed(() => Math.max(1, ...spans.value.map(row => (row.start - origin.value) * 1000 + (row.ms ?? 0))));
const contextParts = computed(() => {
  if (!props.run?.context) return [];
  const totals = new Map<string, number>();
  for (const part of [...props.run.context.parts, { kind: "history", tokens: props.run.context.history_tokens }, { kind: "current_message", tokens: props.run.context.user_tokens }]) totals.set(part.kind, (totals.get(part.kind) ?? 0) + part.tokens);
  return [...totals].map(([kind, tokens]) => ({ kind, tokens }));
});
const contextTotal = computed(() => contextParts.value.reduce((sum, part) => sum + part.tokens, 0));
function stateOf(row: Span): string {
  return !row.end ? "run_state_running" : row.ok === false ? "run_state_failed" : row.ok === true ? "run_state_succeeded" : "run_unknown";
}
function partName(kind: string): string {
  return kind === "history" || kind === "current_message" ? t(`run_context_${kind}`) : kind;
}
</script>

<template>
  <section v-if="run?.model_calls" class="insight-section">
    <div class="panel-head"><span class="panel-title">{{ $t('run_observed_usage') }}</span></div>
    <div class="usage-facts">
      <span>{{ $t('run_model_attempts') }} <b class="num">{{ run.model_calls }}</b></span>
      <span>{{ $t('run_observed_tokens') }} <b class="num">{{ run.observed_tokens != null ? fmtTokens(run.observed_tokens) : '—' }}</b> · {{ run.usage_known_calls ?? 0 }}/{{ run.model_calls }}</span>
      <span>{{ $t('usage_cost_est') }} <b class="num">{{ run.estimated_cost != null ? fmtCost(run.estimated_cost) : '—' }}</b> · {{ run.priced_calls ?? 0 }}/{{ run.model_calls }}</span>
    </div>
    <p class="muted insight-hint">{{ $t('run_usage_coverage') }}</p>
  </section>
  <section v-if="models.length" class="insight-section">
    <div class="panel-head"><span class="panel-title">{{ $t('run_model_chain') }}</span></div>
    <ol class="model-chain">
      <li v-for="(row, index) in models" :key="row.id" class="model-attempt">
        <span class="num muted">{{ row.attempt ?? index + 1 }}</span><span class="mono truncate">{{ row.name }}</span><span class="muted truncate">{{ $t('models_apikey') }} · {{ row.key ?? '—' }}</span><span :class="{ 'text-er': row.ok === false }">{{ $t(stateOf(row)) }}<template v-if="row.status"> · HTTP {{ row.status }}</template></span>
        <span class="muted num">{{ row.ms != null ? fmtMs(row.ms) : '—' }}</span><span class="muted num">{{ $t('run_first_token') }} · {{ row.firstToken != null ? fmtMs(row.firstToken) : '—' }}</span>
      </li>
    </ol>
  </section>
  <section v-if="run?.context" class="insight-section">
    <div class="panel-head"><span class="panel-title">{{ $t('run_context_composition') }}</span><span class="spacer" /><span class="muted num">{{ fmtTokens(contextTotal) }} token</span></div>
    <p class="muted insight-hint">{{ $t('run_context_estimate_hint') }}</p>
    <div class="context-bar" role="img" :aria-label="$t('run_context_composition')"><span v-for="part in contextParts" :key="part.kind" :title="`${partName(part.kind)} · ${part.tokens}`" :style="{ flexGrow: part.tokens }" /></div>
    <div class="context-parts"><span v-for="part in contextParts" :key="part.kind">{{ partName(part.kind) }} <b class="num">{{ fmtTokens(part.tokens) }}</b></span></div>
    <div class="context-parts muted"><span>{{ $t('run_context_capacity') }} · {{ run.context.context_length ?? '—' }}</span><span>{{ $t('run_context_budget') }} · {{ run.context.packed_budget ?? '—' }}</span><span>{{ $t('run_context_omitted') }} · {{ run.context.overflow_turns }}</span><span v-for="(count, kind) in run.context.dropped" :key="kind">{{ kind }} · {{ count }}</span></div>
    <div v-if="run.context.sources.length" class="context-sources"><span class="muted">{{ $t('context_sources') }}</span><button v-for="source in run.context.sources" :key="source.chat_key" type="button" class="btn btn-xs btn-ghost" @click="navigate(chatPath(source.chat_key))"><ChatLabel :chat-key="source.chat_key" /></button></div>
    <div v-if="run.context.memories.length" class="context-sources"><span class="muted">{{ $t('run_memory_sources') }}</span><span v-for="(memory, index) in run.context.memories" :key="memory.id ?? index" class="memory-source"><span class="mono">{{ memory.id ?? '—' }}</span><ChatLabel v-if="memory.source_chat_key" :chat-key="memory.source_chat_key" /><span v-else class="muted">{{ memory.scope ?? '—' }}</span></span></div>
  </section>
  <section v-if="run?.retrieval?.documents.length" class="insight-section">
    <div class="panel-head"><span class="panel-title">{{ $t('run_retrieval_evidence') }}</span></div>
    <div v-for="(document, index) in run.retrieval.documents" :key="`${document.id}-${index}`" class="evidence-row"><span class="truncate">{{ document.title || document.id }}</span><span class="mono muted truncate">{{ document.id || '—' }}</span><span class="num muted">{{ document.score ?? '—' }}</span><span class="muted">{{ document.triggered ? $t('run_retrieval_triggered') : $t('run_retrieval_search') }}</span></div>
  </section>
  <div class="timeline">
    <div v-if="!spans.length" class="muted empty-hint">{{ $t('run_no_events') }}</div>
    <div v-for="row in spans" :key="row.id" class="timeline-row">
      <span class="muted num">{{ fmtTs(row.start) }}</span>
      <span class="truncate timeline-name" :title="row.kind === 'run.tool' ? [row.args, row.output].filter(Boolean).join('\n') : undefined">
        <span class="mono">{{ row.name }}</span>
        <span v-if="row.kind === 'run.tool' && toolOriginLabel(row.origin)" class="muted"> · {{ toolOriginLabel(row.origin) }}</span>
        <span v-if="row.owner" class="muted"> · {{ row.owner }}</span>
        <span v-if="row.duplicate" class="muted"> · {{ $t('tool_duplicate') }}</span>
      </span>
      <span class="timeline-track"><span v-if="row.ms != null" class="timeline-fill" :class="{ failed: row.ok === false }" :style="{ marginLeft: `${(row.start - origin) * 1000 / scale * 100}%`, width: `${Math.max(1, row.ms / scale * 100)}%` }" /></span>
      <span class="muted num">{{ row.ms != null ? fmtMs(row.ms) : $t('run_state_running') }}</span><span v-if="row.ok === false" class="text-er">{{ $t('run_state_failed') }}</span>
    </div>
  </div>
</template>

<style scoped>
.insight-section { padding: 12px 0; border-bottom: 1px solid var(--bd); font-size: 12px; }
.insight-hint { margin: 4px 0 12px; font-size: 12px; }
.usage-facts, .context-parts, .context-sources { display: flex; align-items: center; flex-wrap: wrap; gap: 12px 20px; padding: 8px 0; }
.model-chain { margin: 0; padding: 0; list-style: none; }
.model-attempt { display: grid; grid-template-columns: 24px minmax(100px, 1fr) minmax(80px, 1fr) minmax(100px, 1fr) 70px 160px; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--bd); }
.context-bar { display: flex; height: 12px; gap: 2px; overflow: hidden; }
.context-bar > span { flex-basis: 0; background: var(--accent); min-width: 0; }
.context-bar > span:nth-child(even) { background: var(--tx-t); }
.memory-source { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.evidence-row { display: grid; grid-template-columns: minmax(120px, 2fr) minmax(80px, 1fr) 80px 100px; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--bd); }
.timeline { display: grid; }
.timeline-row { display: grid; grid-template-columns: 130px minmax(100px, 1fr) minmax(80px, 1fr) 70px 50px; gap: 12px; padding: 12px 0; align-items: center; border-bottom: 1px solid var(--bd); font-size: 12px; }
.timeline-track { height: 8px; background: var(--accent-soft); border-radius: 2px; overflow: hidden; }
.timeline-fill { display: block; height: 100%; background: var(--tx-t); }
.timeline-fill.failed { background: var(--er-c); opacity: 0.65; }
@media (max-width: 860px) { .timeline-row { grid-template-columns: minmax(0, 1fr) 70px; } .timeline-row > :first-child, .timeline-track { display: none; } .model-attempt { grid-template-columns: 24px minmax(0, 1fr) minmax(0, 1fr); } .evidence-row { grid-template-columns: minmax(0, 1fr) 80px; } }
</style>
