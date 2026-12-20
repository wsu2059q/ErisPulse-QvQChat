<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onMounted, ref } from "vue";

import { getCosts, getUsage, type CostData, type FlowRow, type UsageData } from "@/api/ops";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { ensureSessionNames } from "@/app/sessionNames";
import ChatLabel from "@/ui/ChatLabel.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpMenu from "@/ui/EpMenu.vue";
import Icon from "@/ui/Icon.vue";
import { downloadText } from "@/utils/download";
import { fmtCost, fmtNum, fmtPct, fmtTokens, fmtTs } from "@/utils/format";

const RANGES = ["7", "14", "30"];

const { read } = useLoader();

const range = ref("14");
const usage = ref<UsageData>({});
const costs = ref<CostData>({});

const days = computed(() => usage.value.days ?? []);

const today = computed(() => days.value[days.value.length - 1]);

const totalTokens = computed(() => days.value.reduce((sum, day) => sum + day.tokens, 0));

const totalCalls = computed(() => days.value.reduce((sum, day) => sum + day.calls, 0));

const maxTokens = computed(() => Math.max(1, ...days.value.map((day) => day.tokens)));

const limitPct = computed(() =>
  usage.value.limit && today.value ? fmtPct(today.value.tokens, usage.value.limit) : "",
);

const models = computed(() => {
  const agg = new Map<string, number>();
  for (const day of days.value) {
    for (const [model, info] of Object.entries(day.by_model ?? {})) {
      agg.set(model, (agg.get(model) ?? 0) + Number(info.tokens ?? 0));
    }
  }
  return [...agg.entries()]
    .map(([model, tokens]) => ({ model, tokens }))
    .sort((a, b) => b.tokens - a.tokens)
    .slice(0, 8);
});

const modelMax = computed(() => Math.max(1, ...models.value.map((item) => item.tokens)));

const origins = computed(() => {
  const agg = new Map<string, number>();
  for (const day of days.value) {
    for (const [origin, info] of Object.entries(day.by_origin ?? {})) {
      agg.set(origin, (agg.get(origin) ?? 0) + Number(info.tokens ?? 0));
    }
  }
  return [...agg.entries()]
    .map(([origin, tokens]) => ({ origin, tokens }))
    .sort((a, b) => b.tokens - a.tokens);
});

const originTotal = computed(() => origins.value.reduce((sum, item) => sum + item.tokens, 0) || 1);

const flow = computed(() => (usage.value.flow ?? []).slice(-40).reverse());

function originLabel(origin: string): string {
  const known = ["chat", "dashboard", "handover", "proactive", "subagent", "task"];
  return known.includes(origin) ? t(`usage_origin_${origin}`) : origin || "—";
}

function barHeight(tokens: number): string {
  return `${Math.max(2, Math.round((tokens / maxTokens.value) * 100))}%`;
}

function costOf(model: string): string {
  const value = costs.value.by_model?.[model];
  return value ? fmtCost(value) : "";
}

function flowText(row: FlowRow): string {
  return `${row.in} → ${row.out}`;
}

async function load(): Promise<void> {
  const [usageData, costData] = await Promise.all([
    read(() => getUsage(Number(range.value), 3)),
    read(() => getCosts()),
  ]);
  if (!isOk(usageData)) {
    toast(String(usageData?.error ?? `HTTP ${usageData?.__http}`), "er");
    return;
  }
  usage.value = usageData;
  if (isOk(costData)) costs.value = costData;
}

function setRange(value: string): void {
  range.value = value;
  void load();
}

function exportCsv(): void {
  const head = ["date", "tokens", "calls"];
  const lines = days.value.map((day) => [day.date, day.tokens, day.calls].join(","));
  downloadText("qvqchat-usage.csv", `${head.join(",")}\n${lines.join("\n")}`, "text/csv");
}

onMounted(() => {
  void ensureSessionNames().catch(() => undefined);
  void load();
});
</script>

<template>
  <div class="page-body">
    <div class="card">
      <div class="card-header usage-head">
        <div class="view-toggle">
          <button
            v-for="value in RANGES"
            :key="value"
            type="button"
            class="view-btn"
            :class="{ active: range === value }"
            @click="setRange(value)"
          >
            {{ $t(`usage_range_${value}d`) }}
          </button>
        </div>
        <span class="spacer" />
        <span class="muted num usage-total">
          {{ $t("usage_total") }} {{ fmtTokens(totalTokens) }} · {{ $t("usage_calls") }} {{ fmtNum(totalCalls) }}
        </span>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button type="button" class="menu-item" @click="exportCsv">{{ $t("audit_export") }}</button>
          <button type="button" class="menu-item" @click="load">{{ $t("refresh") }}</button>
        </EpMenu>
      </div>
      <div class="usage-summary">
        <div class="usage-fact">
          <span class="usage-val num">{{ fmtTokens(today?.tokens) }}</span>
          <span class="usage-label muted">{{ $t("usage_today_tokens") }}</span>
        </div>
        <div class="usage-fact">
          <span class="usage-val num">{{ fmtNum(today?.calls) }}</span>
          <span class="usage-label muted">{{ $t("usage_today_calls") }}</span>
        </div>
        <div class="usage-fact">
          <span class="usage-val num">{{ usage.limit ? fmtTokens(usage.limit) : "—" }}</span>
          <span class="usage-label muted">{{ $t("usage_daily_limit") }}</span>
        </div>
        <div class="usage-fact">
          <span class="usage-val num">{{ costs.total ? fmtCost(costs.total) : "—" }}</span>
          <span class="usage-label muted">{{ $t("usage_cost_est") }}</span>
        </div>
      </div>
      <div v-if="usage.limit && today" class="usage-budget">
        <div class="progress" :class="{ 'is-over': today.tokens > usage.limit }">
          <span :style="{ width: limitPct }" />
        </div>
        <span class="muted num usage-budget-text">{{ limitPct }}</span>
      </div>
      <div v-if="days.length" class="usage-chart">
        <div v-for="day in days" :key="day.date" class="usage-bar-wrap" :title="`${day.date} · ${fmtTokens(day.tokens)}`">
          <div class="usage-bar" :style="{ height: barHeight(day.tokens) }" />
        </div>
      </div>
      <div v-if="days.length" class="usage-axis muted num">
        <span>{{ days[0]?.date }}</span>
        <span>{{ days[days.length - 1]?.date }}</span>
      </div>
      <div v-else class="card-body"><EpEmpty :desc="$t('usage_empty')" /></div>
    </div>

    <div class="usage-grid">
      <div class="card">
        <div class="card-header">
          <span class="card-title">{{ $t("usage_models_title") }}</span>
        </div>
        <div v-if="models.length" class="usage-list">
          <div v-for="item in models" :key="item.model" class="usage-row">
            <div class="usage-row-main">
              <span class="mono truncate">{{ item.model }}</span>
              <span class="muted num usage-row-val">
                {{ fmtTokens(item.tokens) }}
                <template v-if="costOf(item.model)"> · {{ costOf(item.model) }}</template>
              </span>
            </div>
            <div class="usage-track">
              <span :style="{ width: `${Math.round((item.tokens / modelMax) * 100)}%` }" />
            </div>
          </div>
        </div>
        <div v-else class="card-body"><EpEmpty :desc="$t('usage_empty')" /></div>
      </div>

      <div class="card">
        <div class="card-header">
          <span class="card-title">{{ $t("usage_origin_title") }}</span>
        </div>
        <div v-if="origins.length" class="usage-list">
          <div v-for="item in origins" :key="item.origin" class="usage-row">
            <div class="usage-row-main">
              <span>{{ originLabel(item.origin) }}</span>
              <span class="muted num usage-row-val">
                {{ fmtTokens(item.tokens) }} · {{ Math.round((item.tokens / originTotal) * 100) }}%
              </span>
            </div>
            <div class="usage-track">
              <span :style="{ width: `${Math.round((item.tokens / originTotal) * 100)}%` }" />
            </div>
          </div>
        </div>
        <div v-else class="card-body"><EpEmpty :desc="$t('usage_empty')" /></div>
      </div>
    </div>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("usage_records_title") }}</span>
      </div>
      <div v-if="flow.length" class="flow-rows">
        <div v-for="(row, index) in flow" :key="`${row.ts}-${index}`" class="flow-row">
          <span class="muted num flow-time">{{ fmtTs(row.ts) }}</span>
          <span class="mono truncate flow-model">{{ row.model || "—" }}</span>
          <span class="muted flow-origin">{{ originLabel(row.origin) }}</span>
          <span class="truncate flow-chat"><ChatLabel :chat-key="row.chat_key" /></span>
          <span class="num muted flow-tokens">{{ flowText(row) }}</span>
        </div>
      </div>
      <div v-else class="muted empty-hint">{{ $t("usage_records_empty") }}</div>
    </section>
  </div>
</template>

<style scoped>
.usage-head {
  flex-wrap: wrap;
}

.usage-total {
  font-size: 12px;
}

.usage-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  padding: 20px 28px 12px;
}

.usage-fact {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.usage-val {
  font-size: 22px;
  font-weight: 700;
}

.usage-label {
  font-size: 12px;
}

.usage-budget {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 28px 12px;
}

.usage-budget .progress {
  flex: 1;
}

.usage-budget-text {
  font-size: 12px;
}

.usage-chart {
  display: flex;
  align-items: flex-end;
  gap: 4px;
  height: 120px;
  padding: 8px 28px 0;
}

.usage-bar-wrap {
  display: flex;
  flex: 1;
  align-items: flex-end;
  height: 100%;
  min-width: 0;
}

.usage-bar {
  width: 100%;
  border-radius: 6px 6px 2px 2px;
  background: var(--accent-fill);
  opacity: 0.75;
  transition:
    height var(--dur-hover) var(--ease-smooth),
    opacity var(--dur-hover) var(--ease-smooth);
}

.usage-bar:hover {
  opacity: 1;
}

.usage-axis {
  display: flex;
  justify-content: space-between;
  padding: 6px 28px 20px;
  font-size: 11px;
}

.usage-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.usage-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 28px 20px;
}

.usage-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.usage-row-main {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
}

.usage-row-val {
  flex-shrink: 0;
  font-size: 12px;
}

.usage-track {
  height: 6px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--bg-s);
}

.usage-track > span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--accent-fill);
  opacity: 0.75;
}

.panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.flow-rows {
  display: flex;
  flex-direction: column;
  margin-top: 6px;
}

.flow-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 2px;
  border-bottom: 1px solid var(--bd);
  font-size: 13px;
}

.flow-row:last-child {
  border-bottom: none;
}

.flow-time {
  flex-shrink: 0;
  font-size: 12px;
}

.flow-model {
  max-width: 260px;
}

.flow-origin {
  flex-shrink: 0;
  font-size: 12px;
}

.flow-chat {
  flex: 1;
  min-width: 0;
  font-size: 12px;
}

.flow-tokens {
  flex-shrink: 0;
  font-size: 12px;
}

.empty-hint {
  margin-top: 8px;
  font-size: 12px;
}

@media (max-width: 900px) {
  .usage-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 700px) {
  .usage-summary {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .usage-summary {
    padding: 16px 16px 10px;
  }

  .usage-budget {
    padding: 0 16px 10px;
  }

  .usage-chart {
    padding: 8px 16px 0;
  }

  .usage-axis {
    padding: 6px 16px 16px;
  }

  .usage-list {
    padding: 14px 16px 16px;
  }
}
</style>
