<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";

import { getPersonas, type Persona } from "@/api/agent";
import {
  deleteTask,
  getTasks,
  runTask,
  saveTask,
  toggleTask,
  type Task,
  type TaskRun,
} from "@/api/automation";
import { confirm } from "@/app/confirm";
import { subscribeEvents } from "@/app/events";
import { useLoader } from "@/app/loader";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import EpDrawer from "@/ui/EpDrawer.vue";
import EpEmpty from "@/ui/EpEmpty.vue";
import EpMenu from "@/ui/EpMenu.vue";
import EpModal from "@/ui/EpModal.vue";
import EpSelect from "@/ui/EpSelect.vue";
import EpSwitch from "@/ui/EpSwitch.vue";
import Icon from "@/ui/Icon.vue";
import { fmtTs, taskLabel } from "@/utils/format";
import {
  filterTasks,
  groupRuns,
  groupTasks,
  isSystemTask,
  isTaskEnabled,
  taskFilterCount,
  type TaskFilter,
  type TaskGroup,
  type TaskGroupKey,
} from "@/utils/tasks";

const TARGET_TYPES = [
  { value: "group", label: "task_group" },
  { value: "private", label: "task_private" },
];
const FILTERS: { id: TaskFilter; label: string }[] = [
  { id: "all", label: "tasks_filter_all" },
  { id: "active", label: "tasks_filter_active" },
  { id: "paused", label: "tasks_filter_paused" },
  { id: "failing", label: "tasks_filter_failing" },
];
const GROUP_LIMIT = 5;
const COLLAPSE_KEY = "qvq_tasks_collapsed";

function loadCollapsed(): Record<string, boolean> {
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(COLLAPSE_KEY) || "{}");
    return raw && typeof raw === "object" ? (raw as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

const { loading, busy, read, write } = useLoader();

const tasks = ref<Task[]>([]);
const runs = ref<TaskRun[]>([]);
const personas = ref<Persona[]>([]);
const query = ref("");
const filter = ref<TaskFilter>("all");
const runsErrorsOnly = ref(false);
const showAllGroups = reactive<Record<string, boolean>>({});
const openRuns = reactive<Record<string, boolean>>({});
const collapsed = reactive<Record<string, boolean>>({
  active: false,
  paused: false,
  system: true,
  ...loadCollapsed(),
});
const editorOpen = ref(false);
const editingId = ref("");
const cronOpen = ref(false);
const cronMinute = ref("0");
const cronHour = ref("9");
const cronDay = ref("*");
const cronMonth = ref("*");
const cronWeek = ref("*");
const form = reactive({
  name: "",
  schedule: "",
  platform: "",
  target_type: "group",
  target_id: "",
  account: "",
  persona: "",
  model: "",
  prompt: "",
  enabled: true,
  jitter_minutes: 0,
});

const personaOptions = computed(() =>
  personas.value.map((persona) => ({ value: persona.id, label: persona.name })),
);

const keyword = computed(() => query.value.trim().toLowerCase());
const narrowed = computed(() => Boolean(keyword.value) || filter.value !== "all");

function labelOf(task: Task): string {
  return taskLabel(task, t);
}

const filtered = computed(() =>
  filterTasks(tasks.value, { query: query.value, filter: filter.value, labelOf }),
);
const groups = computed(() => groupTasks(filtered.value));
const runGroupsAll = computed(() => groupRuns(runs.value));
const runGroups = computed(() => groupRuns(runs.value, runsErrorsOnly.value));

function targetText(task: Task): string {
  const parts = [task.platform, task.target_type || "private", task.target_id].filter(Boolean);
  const base = parts.join(":");
  return task.account ? `${base}@${task.account}` : base;
}

function lastRun(task: Task): TaskRun | undefined {
  return runs.value.find((run) => run.task_id === task.id);
}

function scheduleText(task: Task): string {
  return task.schedule_raw || "";
}

function isCollapsed(key: TaskGroupKey): boolean {
  if (narrowed.value) return false;
  return Boolean(collapsed[key]);
}

function toggleGroup(key: TaskGroupKey): void {
  collapsed[key] = !collapsed[key];
  try {
    localStorage.setItem(COLLAPSE_KEY, JSON.stringify(collapsed));
  } catch {
    // 存储不可用时仅保留当前会话内的折叠状态
  }
}

function groupTitle(group: TaskGroup): string {
  if (group.key === "system") return t("tasks_sys_group").replace("{n}", String(group.tasks.length));
  return t(`tasks_group_${group.key}`);
}

function visibleTasks(group: TaskGroup): Task[] {
  return narrowed.value || showAllGroups[group.key] ? group.tasks : group.tasks.slice(0, GROUP_LIMIT);
}

function toggleShowAll(key: TaskGroupKey): void {
  showAllGroups[key] = !showAllGroups[key];
}

function toggleRunGroup(taskId: string): void {
  openRuns[taskId] = !openRuns[taskId];
}

const upcoming = computed(() =>
  tasks.value
    .filter((task) => !isSystemTask(task) && isTaskEnabled(task) && Number(task.next_run || 0) > 0)
    .slice()
    .sort((a, b) => Number(a.next_run) - Number(b.next_run))
    .slice(0, 5),
);

const cronExpr = computed(() => [cronMinute.value, cronHour.value, cronDay.value, cronMonth.value, cronWeek.value].join(" "));

function openCronBuilder(): void {
  const raw = form.schedule.trim().replace(/^cron:/i, "");
  const parts = raw.split(/\s+/).filter(Boolean);
  const base = parts.length === 5 ? parts : ["0", "9", "*", "*", "*"];
  cronMinute.value = base[0] ?? "0";
  cronHour.value = base[1] ?? "9";
  cronDay.value = base[2] ?? "*";
  cronMonth.value = base[3] ?? "*";
  cronWeek.value = base[4] ?? "*";
  cronOpen.value = true;
}

function applyCron(): void {
  form.schedule = `cron:${cronExpr.value}`;
  cronOpen.value = false;
}

function openEditor(task?: Task): void {
  editingId.value = task?.id ?? "";
  form.name = task?.name ?? "";
  form.schedule = task?.schedule_raw ?? "";
  form.platform = task?.platform ?? "";
  form.target_type = task?.target_type === "group" ? "group" : "private";
  form.target_id = task?.target_id ?? "";
  form.account = task?.account ?? "";
  form.persona = task?.persona ?? "";
  form.model = task?.model ?? "";
  form.prompt = task?.prompt ?? "";
  form.enabled = task ? isTaskEnabled(task) : true;
  form.jitter_minutes = Number(task?.jitter_minutes || 0);
  editorOpen.value = true;
}

async function save(): Promise<void> {
  const payload: Record<string, unknown> = {
    id: editingId.value,
    name: form.name.trim(),
    schedule: form.schedule.trim(),
    platform: form.platform.trim(),
    target_type: form.target_type,
    target_id: form.target_id.trim(),
    account: form.account.trim(),
    persona: form.persona,
    model: form.model.trim(),
    prompt: form.prompt,
    enabled: form.enabled,
    jitter_minutes: Number.isFinite(Number(form.jitter_minutes)) ? Math.max(0, Number(form.jitter_minutes)) : 0,
  };
  const data = await write(() => saveTask(payload));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("saved"), "ok");
  editorOpen.value = false;
  await load();
}

async function fire(task: Task): Promise<void> {
  const data = await write(() => runTask(task.id));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(`${t("tasks_run_now")} · ${data.name}`, "ok");
}

async function toggle(task: Task, enabled: boolean): Promise<void> {
  const data = await write(() => toggleTask(task.id, enabled));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  await load();
}

async function remove(task: Task): Promise<void> {
  if (!(await confirm(t("confirm_del")))) return;
  const data = await write(() => deleteTask(task.id));
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  toast(t("deleted"), "ok");
  await load();
}

async function load(): Promise<void> {
  const data = await read(() => getTasks());
  if (!isOk(data)) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return;
  }
  tasks.value = data.tasks ?? [];
  runs.value = data.runs ?? [];
}

async function loadPersonas(): Promise<void> {
  const data = await getPersonas();
  if (isOk(data)) personas.value = data.personas ?? [];
}

let stopEvents: (() => void) | undefined;
onMounted(() => {
  void load();
  void loadPersonas();
  stopEvents = subscribeEvents((event) => {
    if (event.type === "task.changed") void load();
  });
});
onBeforeUnmount(() => stopEvents?.());
</script>

<template>
  <div class="page-body">
    <div class="page-toolbar">
      <div class="view-toggle">
        <button
          v-for="item in FILTERS"
          :key="item.id"
          type="button"
          class="view-btn"
          :class="{ active: filter === item.id }"
          @click="filter = item.id"
        >
          {{ $t(item.label) }} <span class="num filter-count">{{ taskFilterCount(tasks, item.id) }}</span>
        </button>
      </div>
      <div class="ep-search">
        <Icon name="search" :size="14" class="muted" />
        <input v-model="query" class="ep-input" :placeholder="$t('tasks_search_ph')" />
      </div>
      <div class="toolbar-end">
        <button type="button" class="btn btn-sm btn-primary" @click="openEditor()">
          <Icon name="plus" :size="14" />
          {{ $t("tasks_add") }}
        </button>
        <EpMenu>
          <template #trigger="{ toggle }">
            <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
              <Icon name="more" :size="16" />
            </button>
          </template>
          <button type="button" class="menu-item" :disabled="loading" @click="load">{{ $t("refresh") }}</button>
        </EpMenu>
      </div>
    </div>

    <div v-if="loading && !tasks.length" class="row-list">
      <div v-for="n in 3" :key="n" class="row-card">
        <div class="row-main"><div class="skeleton skeleton-text" /></div>
      </div>
    </div>
    <template v-else-if="tasks.length">
      <section v-if="upcoming.length && !narrowed" class="list-panel upcoming-panel">
        <div class="panel-head">
          <span class="panel-title">{{ $t("tasks_upcoming") }}</span>
          <span class="muted">{{ $t("tasks_upcoming_hint") }}</span>
        </div>
        <button v-for="task in upcoming" :key="task.id" type="button" class="upcoming-row" @click="openEditor(task)">
          <span class="muted num">{{ task.next_formatted || fmtTs(task.next_run || 0) }}</span>
          <span class="truncate">{{ taskLabel(task, $t) }}</span>
          <span class="muted truncate">{{ scheduleText(task) }}</span>
        </button>
      </section>

      <template v-if="groups.length">
        <section v-for="group in groups" :key="group.key" class="list-panel task-group">
          <button
            type="button"
            class="group-head"
            :aria-expanded="!isCollapsed(group.key)"
            @click="toggleGroup(group.key)"
          >
            <Icon :name="isCollapsed(group.key) ? 'chevron-right' : 'chevron-down'" :size="14" class="muted" />
            <span class="panel-title">{{ groupTitle(group) }}</span>
            <span class="chip num">{{ group.tasks.length }}</span>
          </button>
          <div v-if="!isCollapsed(group.key)" class="group-list">
            <div v-for="task in visibleTasks(group)" :key="task.id" class="row-card">
              <div class="row-main">
                <div class="row-title truncate">
                  {{ taskLabel(task, $t) }}
                  <span v-if="isSystemTask(task)" class="chip task-chip">{{ $t("tasks_sys") }}</span>
                </div>
                <div class="row-sub truncate">{{ task.prompt }}</div>
                <div class="row-sub num">
                  <code class="mono">{{ scheduleText(task) }}</code>
                  <template v-if="isTaskEnabled(task)"> · {{ $t("task_next") }} {{ task.next_formatted || "—" }}</template>
                  <template v-else> · {{ $t("tasks_paused_hint") }}</template>
                  <template v-if="!isSystemTask(task)"> · {{ targetText(task) }}</template>
                </div>
                <div v-if="task.last_formatted || Number(task.jitter_minutes || 0) > 0" class="row-sub num">
                  <template v-if="task.last_formatted">{{ $t("task_last") }} {{ task.last_formatted }}</template>
                  <span v-if="task.last_status === 'error' || lastRun(task)?.status === 'error'" class="text-er">
                    · {{ $t("task_status_error") }}
                  </span>
                  <template v-if="Number(task.jitter_minutes || 0) > 0">
                    · {{ $t("task_jitter_short").replace("{n}", String(task.jitter_minutes)) }}
                  </template>
                </div>
              </div>
              <div class="row-actions">
                <EpSwitch
                  v-if="!isSystemTask(task)"
                  :model-value="isTaskEnabled(task)"
                  :label="taskLabel(task, $t)"
                  :disabled="busy"
                  @update:model-value="(value) => toggle(task, value)"
                />
                <button
                  type="button"
                  class="btn btn-xs btn-secondary"
                  :disabled="busy || isSystemTask(task)"
                  @click="fire(task)"
                >
                  {{ $t("tasks_run_now") }}
                </button>
                <EpMenu>
                  <template #trigger="{ toggle }">
                    <button type="button" class="btn btn-icon btn-ghost" :aria-label="$t('chat_more')" @click="toggle">
                      <Icon name="more" :size="16" />
                    </button>
                  </template>
                  <button type="button" class="menu-item" :disabled="isSystemTask(task)" @click="openEditor(task)">
                    {{ $t("edit") }}
                  </button>
                  <button type="button" class="menu-item is-danger" :disabled="busy || isSystemTask(task)" @click="remove(task)">
                    {{ $t("del") }}
                  </button>
                </EpMenu>
              </div>
            </div>
            <button
              v-if="!narrowed && !showAllGroups[group.key] && group.tasks.length > GROUP_LIMIT"
              type="button"
              class="btn btn-xs btn-secondary show-more"
              @click="toggleShowAll(group.key)"
            >
              {{ $t("tasks_show_all").replace("{n}", String(group.tasks.length)) }}
            </button>
          </div>
        </section>
      </template>
      <div v-else class="row-empty"><EpEmpty :desc="$t('tasks_no_match')" /></div>
    </template>
    <div v-else class="row-empty"><EpEmpty :desc="$t('tasks_empty')" /></div>

    <section class="list-panel">
      <div class="panel-head">
        <span class="panel-title">{{ $t("tasks_recent_runs") }}</span>
        <div class="view-toggle runs-toggle">
          <button type="button" class="view-btn" :class="{ active: !runsErrorsOnly }" @click="runsErrorsOnly = false">
            {{ $t("tasks_runs_all") }} <span class="num filter-count">{{ runGroupsAll.length }}</span>
          </button>
          <button type="button" class="view-btn" :class="{ active: runsErrorsOnly }" @click="runsErrorsOnly = true">
            {{ $t("tasks_runs_errors") }}
          </button>
        </div>
      </div>
      <div v-if="runGroups.length" class="run-rows">
        <div v-for="group in runGroups" :key="group.task_id" class="run-group">
          <button
            type="button"
            class="run-row run-summary"
            :aria-expanded="Boolean(openRuns[group.task_id])"
            @click="toggleRunGroup(group.task_id)"
          >
            <Icon :name="openRuns[group.task_id] ? 'chevron-down' : 'chevron-right'" :size="13" class="muted" />
            <span class="run-name truncate">{{ group.name }}</span>
            <span class="run-status" :class="group.last.status === 'error' ? 'text-er' : 'muted'">
              {{ group.last.status === "error" ? $t("task_status_error") : $t("task_status_ok") }}
            </span>
            <span v-if="group.errors" class="chip chip-er num">{{ group.errors }}</span>
            <span class="muted num run-meta">{{ $t("tasks_runs_count").replace("{n}", String(group.total)) }}</span>
            <span class="muted num run-time">{{ group.last.at_formatted || fmtTs(group.last.at) }}</span>
          </button>
          <div v-if="openRuns[group.task_id]" class="run-history">
            <div
              v-for="(run, index) in group.runs"
              :key="`${group.task_id}-${run.at}-${index}`"
              class="run-row run-detail"
            >
              <span class="run-status" :class="run.status === 'error' ? 'text-er' : 'muted'">
                {{ run.status === "error" ? $t("task_status_error") : $t("task_status_ok") }}
              </span>
              <span class="muted num run-time">{{ run.at_formatted || fmtTs(run.at) }}</span>
              <span class="muted truncate run-error">{{ run.error || "" }}</span>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="muted run-empty">
        {{ runsErrorsOnly ? $t("tasks_runs_none_errors") : $t("tasks_recent_runs") }}
      </div>
    </section>

    <EpModal :open="cronOpen" :title="$t('sched_builder')" @close="cronOpen = false">
      <div class="cron-grid">
        <label class="field">
          <span class="field-label">{{ $t("sched_cron_minute") }}</span>
          <input v-model="cronMinute" class="ep-input mono" placeholder="0-59 / *" />
        </label>
        <label class="field">
          <span class="field-label">{{ $t("sched_cron_hour") }}</span>
          <input v-model="cronHour" class="ep-input mono" placeholder="0-23 / *" />
        </label>
        <label class="field">
          <span class="field-label">{{ $t("sched_cron_day") }}</span>
          <input v-model="cronDay" class="ep-input mono" placeholder="1-31 / *" />
        </label>
        <label class="field">
          <span class="field-label">{{ $t("sched_cron_month") }}</span>
          <input v-model="cronMonth" class="ep-input mono" placeholder="1-12 / *" />
        </label>
        <label class="field">
          <span class="field-label">{{ $t("sched_cron_weekday") }}</span>
          <input v-model="cronWeek" class="ep-input mono" placeholder="0-6 / *" />
        </label>
      </div>
      <div class="cron-presets">
        <button type="button" class="btn btn-xs btn-secondary" @click="() => { cronMinute='0'; cronHour='9'; cronDay='*'; cronMonth='*'; cronWeek='*'; }">
          {{ $t("sched_preset_daily") }}
        </button>
        <button type="button" class="btn btn-xs btn-secondary" @click="() => { cronMinute='0'; cronHour='9'; cronDay='*'; cronMonth='*'; cronWeek='1'; }">
          {{ $t("sched_preset_weekly") }}
        </button>
        <button type="button" class="btn btn-xs btn-secondary" @click="() => { cronMinute='0'; cronHour='9'; cronDay='1'; cronMonth='*'; cronWeek='*'; }">
          {{ $t("sched_preset_monthly") }}
        </button>
      </div>
      <div class="cron-preview mono">cron:{{ cronExpr }}</div>
      <template #footer>
        <button type="button" class="btn btn-secondary" @click="cronOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" @click="applyCron">{{ $t("sched_builder_apply") }}</button>
      </template>
    </EpModal>

    <EpDrawer
      :open="editorOpen"
      :title="editingId ? $t('tasks_edit_btn') : $t('tasks_add')"
      width="560px"
      @close="editorOpen = false"
    >
      <div class="task-form">
        <div class="switch-row">
          <span class="switch-row-title">{{ $t("enabled") }}</span>
          <EpSwitch v-model="form.enabled" :label="$t('enabled')" />
        </div>
        <div class="field">
          <label class="field-label">{{ $t("skills_name") }}</label>
          <input v-model="form.name" class="ep-input" />
        </div>
        <div class="field">
          <div class="field-label-row">
            <label class="field-label">{{ $t("sched_label") }}</label>
            <button type="button" class="btn btn-xs btn-secondary" @click="openCronBuilder">
              {{ $t("sched_builder") }}
            </button>
          </div>
          <input v-model="form.schedule" class="ep-input mono" placeholder="cron:0 9 * * *" />
          <div class="schedule-presets">
            <button type="button" class="btn btn-xs btn-secondary" @click="form.schedule = 'cron:0 9 * * *'">
              {{ $t("sched_preset_daily") }}
            </button>
            <button type="button" class="btn btn-xs btn-secondary" @click="form.schedule = 'every:6h'">
              {{ $t("sched_preset_six_hours") }}
            </button>
            <button type="button" class="btn btn-xs btn-secondary" @click="form.schedule = 'in:30m'">
              {{ $t("sched_preset_30m") }}
            </button>
          </div>
          <div class="field-desc">{{ $t("task_schedule_hint") }}</div>
        </div>
        <div class="form-grid cols-2">
          <div class="field">
            <label class="field-label">{{ $t("task_platform") }}</label>
            <input v-model="form.platform" class="ep-input mono" placeholder="onebot11" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("task_target_type") }}</label>
            <EpSelect v-model="form.target_type" :options="TARGET_TYPES.map((item) => ({ value: item.value, label: t(item.label) }))" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("col_target") }}</label>
            <input v-model="form.target_id" class="ep-input mono" placeholder="643319481" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("task_account") }}</label>
            <input v-model="form.account" class="ep-input mono" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("col_persona") }}</label>
            <EpSelect v-model="form.persona" :options="personaOptions" :placeholder="$t('col_persona')" clearable />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("task_model") }}</label>
            <input v-model="form.model" class="ep-input mono" placeholder="deepseek:deepseek-chat" />
          </div>
          <div class="field">
            <label class="field-label">{{ $t("task_jitter") }}</label>
            <input v-model.number="form.jitter_minutes" class="ep-input" type="number" min="0" step="1" />
            <div class="field-desc">{{ $t("task_jitter_hint") }}</div>
          </div>
        </div>
        <div class="field">
          <label class="field-label">{{ $t("task_prompt") }}</label>
          <textarea v-model="form.prompt" class="ep-input task-prompt-editor" />
        </div>
      </div>

      <template #footer>
        <button type="button" class="btn btn-secondary" @click="editorOpen = false">{{ $t("cancel") }}</button>
        <button type="button" class="btn btn-primary" :disabled="busy" @click="save">
          <span v-if="busy" class="spinner" />
          {{ $t("save") }}
        </button>
      </template>
    </EpDrawer>
  </div>
</template>

<style scoped>
.upcoming-panel { margin-bottom: 12px; }
.upcoming-row { display: grid; grid-template-columns: 180px minmax(0, 1fr) minmax(0, 1fr); gap: 12px; width: 100%; padding: 10px 0; border: 0; border-bottom: 1px solid var(--bd); background: none; color: inherit; font-size: 12px; text-align: left; cursor: pointer; }
.upcoming-row:hover { color: var(--accent); }
@media (max-width: 720px) { .upcoming-row { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); } .upcoming-row > :last-child { display: none; } }

.filter-count { margin-left: 3px; font-size: 11px; color: var(--tx-t); }

.task-group { margin-bottom: 12px; }
.group-head { display: flex; align-items: center; gap: 8px; width: 100%; padding: 0; border: 0; background: none; color: inherit; text-align: left; cursor: pointer; }
.group-head:hover .panel-title { color: var(--accent); }
.group-list { display: flex; flex-direction: column; margin-top: 6px; }
.group-list .row-card { padding: 12px 2px; border-radius: 0; border-bottom: 1px solid var(--bd); background: transparent; box-shadow: none; }
.group-list .row-card:last-of-type { border-bottom: none; }
.show-more { align-self: center; margin-top: 8px; }

.task-chip { margin-left: 6px; }
.switch-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.switch-row-title { font-size: 13px; font-weight: 500; }

.field-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.cron-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
}

.cron-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.cron-preview {
  margin-top: 10px;
  padding: 8px 10px;
  border-radius: var(--radius-md);
  background: var(--bg-s);
  font-size: 12px;
}

.schedule-presets {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
}

.runs-toggle { margin-left: auto; }

.run-rows {
  display: flex;
  flex-direction: column;
  margin-top: 8px;
}

.run-group { border-bottom: 1px solid var(--bd); }
.run-group:last-child { border-bottom: none; }

.run-summary {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 2px;
  border: 0;
  background: none;
  color: inherit;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.run-summary:hover .run-name { color: var(--accent); }

.run-detail {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 2px 8px 22px;
  font-size: 12px;
}

.run-history { border-top: 1px dashed var(--bd); }

.run-name {
  min-width: 120px;
}

.run-status {
  flex-shrink: 0;
}

.run-time {
  flex-shrink: 0;
  font-size: 12px;
}

.run-meta {
  flex-shrink: 0;
  font-size: 12px;
}

.run-error {
  flex: 1;
  min-width: 0;
  font-size: 12px;
}

.run-empty {
  margin-top: 10px;
  font-size: 12px;
}

.task-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.task-prompt-editor {
  min-height: 160px;
}
</style>
