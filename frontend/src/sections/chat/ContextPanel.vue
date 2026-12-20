<script setup lang="ts">
import { isOk } from "@/api/client";
import { computed, ref, watch } from "vue";

import { api } from "@/api/client";
import { toast } from "@/app/toast";
import { t } from "@/i18n";
import { fmtTs } from "@/utils/format";
import Icon from "@/ui/Icon.vue";
import EpSelect, { type SelectOption } from "@/ui/EpSelect.vue";
import { loadTodos, setEffort, state } from "./store";
import type { TodoEntry } from "./types";

const props = defineProps<{ open: boolean }>();
const emit = defineEmits<{ close: [] }>();

type PanelTab = "context" | "todo" | "inject";

const tab = ref<PanelTab>("context");
const draft = ref("");

interface PromptPart {
  kind: string;
  chars: number;
  required: boolean;
  preview: string;
}

interface PromptPreview {
  system_chars?: number;
  history_turns?: number;
  debug?: { parts?: PromptPart[]; low_token?: boolean };
  system?: string;
}

const preview = ref<PromptPreview | null>(null);
const previewBusy = ref(false);

async function loadPreview(): Promise<void> {
  if (!state.activeKey) return;
  previewBusy.value = true;
  try {
    const data = await api<PromptPreview>(
      `/api/qvq/prompt/preview?chat_key=${encodeURIComponent(state.activeKey)}`,
    );
    preview.value = isOk(data) ? data : null;
  } finally {
    previewBusy.value = false;
  }
}

const session = computed(() => state.sessions.find((item) => item.chat_key === state.activeKey));
const todoLeft = computed(() => state.todos.filter((item) => item.status !== "completed").length);

const boundPersona = computed(() => {
  const key = state.activeKey;
  return state.personas.find((item) => item.id === state.bindings[key]);
});

const modelOptions = computed<SelectOption[]>(() => [
  { value: "", label: t("model_auto") },
  ...state.models.map((item) => ({ value: item.id, label: item.label || item.id })),
]);

const personaOptions = computed<SelectOption[]>(() => [
  { value: "", label: t("model_s_auto") },
  ...state.personas.map((item) => ({ value: item.id, label: item.name })),
]);

const effortOptions: SelectOption[] = [
  { value: "", label: t("effort_auto") },
  { value: "0.3", label: t("effort_s_low") },
  { value: "0.7", label: t("effort_s_mid") },
  { value: "1.0", label: t("effort_s_high") },
];

watch(
  () => props.open,
  (open) => {
    if (open) draft.value = "";
  },
);

watch(
  () => [props.open, tab.value, state.activeKey] as const,
  ([open, current]) => {
    if (open && current === "inject") void loadPreview();
  },
);

const editingTodo = ref("");
const editContent = ref("");
const editDue = ref("");
const editAssignee = ref("");

function pad(value: number): string {
  return (value < 10 ? "0" : "") + value;
}

function toLocalInput(ts?: number): string {
  if (!ts) return "";
  const date = new Date(ts * 1000);
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function fromLocalInput(value: string): number {
  if (!value) return 0;
  const ms = new Date(value).getTime();
  return Number.isFinite(ms) ? Math.floor(ms / 1000) : 0;
}

function isOverdue(todo: TodoEntry): boolean {
  return Boolean(todo.due_at && todo.status !== "completed" && todo.due_at < Date.now() / 1000);
}

function startEdit(todo: TodoEntry): void {
  editingTodo.value = todo.id;
  editContent.value = todo.content;
  editDue.value = toLocalInput(todo.due_at);
  editAssignee.value = todo.assignee ?? "";
}

function cancelEdit(): void {
  editingTodo.value = "";
}

async function saveEdit(todo: TodoEntry): Promise<void> {
  const content = editContent.value.trim();
  if (!content) return;
  const data = await api("/api/qvq/todo/update", "POST", {
    chat_key: state.activeKey,
    id: todo.id,
    content,
    due_at: fromLocalInput(editDue.value),
    assignee: editAssignee.value.trim(),
  });
  if (data.__http !== 200) {
    toast(String(data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  editingTodo.value = "";
  await loadTodos();
}

async function setTodoStatus(todo: TodoEntry, status: string): Promise<void> {
  const data = await api("/api/qvq/todo/update", "POST", {
    chat_key: state.activeKey,
    id: todo.id,
    status,
  });
  if (data.__http !== 200) toast(String(data.error ?? `HTTP ${data.__http}`), "er");
  else await loadTodos();
}

function cycle(todo: TodoEntry): void {
  const order = ["pending", "in_progress", "completed"];
  const index = order.indexOf(todo.status);
  void setTodoStatus(todo, order[(index + 1) % order.length] ?? "pending");
}

async function addTodo(): Promise<void> {
  const content = draft.value.trim();
  if (!content) return;
  const data = await api("/api/qvq/todo/add", "POST", { chat_key: state.activeKey, content });
  if (data.__http !== 200) {
    toast(String(data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  draft.value = "";
}

async function deleteTodo(todo: TodoEntry): Promise<void> {
  const data = await api("/api/qvq/todo/delete", "POST", { chat_key: state.activeKey, id: todo.id });
  if (data.__http !== 200) toast(String(data.error ?? `HTTP ${data.__http}`), "er");
}

async function stopHandover(): Promise<void> {
  const data = await api("/api/qvq/handover/stop", "POST", { chat_key: state.activeKey });
  if (data.__http !== 200) {
    toast(String(data.error ?? `HTTP ${data.__http}`), "er");
    return;
  }
  toast(t("hv_exit"), "ok");
}
</script>

<template>
  <aside v-if="open" class="ctx">
    <div class="ctx-head">
      <div class="view-toggle">
        <button
          type="button"
          class="view-btn"
          :class="{ active: tab === 'context' }"
          @click="tab = 'context'"
        >
          {{ $t("chat_settings") }}
        </button>
        <button
          type="button"
          class="view-btn"
          :class="{ active: tab === 'todo' }"
          @click="tab = 'todo'"
        >
          {{ $t("todo_title") }}
          <span v-if="todoLeft" class="chip num">{{ todoLeft }}</span>
        </button>
        <button
          type="button"
          class="view-btn"
          :class="{ active: tab === 'inject' }"
          @click="tab = 'inject'"
        >
          {{ $t("ctx_inject") }}
        </button>
      </div>
      <button
        type="button"
        class="btn btn-icon btn-ghost"
        :aria-label="$t('qvq.action.close')"
        @click="emit('close')"
      >
        <Icon name="x" :size="16" />
      </button>
    </div>

    <div class="ctx-body">
      <template v-if="tab === 'context'">
        <section class="ctx-section">
          <div class="ctx-title">{{ $t("chat_persona_binding") }}</div>
          <p class="secondary ctx-line">
            {{ boundPersona ? boundPersona.name : $t("model_s_auto") }}
          </p>
          <label class="field">
            <span class="field-label">{{ $t("chat_model") }}</span>
            <EpSelect v-model="state.model" :options="modelOptions" searchable clearable />
          </label>
          <label class="field">
            <span class="field-label">{{ $t("chat_persona_binding") }}</span>
            <EpSelect v-model="state.persona" :options="personaOptions" searchable clearable />
          </label>
          <label class="field">
            <span class="field-label">{{ $t("chat_effort") }}</span>
            <EpSelect
              :model-value="state.effort"
              :options="effortOptions"
              @update:model-value="setEffort"
            />
          </label>
        </section>

        <section class="ctx-section">
          <div class="ctx-title">{{ $t("sess_policy_priority") }}</div>
          <div class="ctx-facts">
            <span class="chip" :class="session?.policy?.muted ? 'chip-wr' : ''">
              {{ $t("sess_policy_muted") }}
            </span>
            <span class="chip" :class="session?.policy?.low_token ? 'chip-pr' : ''">
              {{ $t("sess_policy_low_token") }}
            </span>
            <span class="chip" :class="session?.policy?.full_access ? 'chip-sc' : ''">
              {{ $t("sess_policy_full") }}
            </span>
          </div>
        </section>

        <section v-if="state.handover" class="ctx-section">
          <div class="ctx-title">{{ $t("hv_active") }}</div>
          <p class="secondary ctx-line truncate">
            {{ state.handover.setup || state.handover.model }}
          </p>
          <p class="secondary ctx-line num">
            {{ state.handover.turns ?? 0 }} / {{ state.handover.max_turns ?? 0 }}
          </p>
          <button type="button" class="btn btn-danger btn-sm" @click="stopHandover">
            {{ $t("hv_exit") }}
          </button>
        </section>

        <section v-if="session?.manual" class="ctx-section">
          <div class="ctx-title">{{ $t("manual_on") }}</div>
          <p class="secondary ctx-line">{{ $t("manual_flag_hint") }}</p>
        </section>
      </template>

      <template v-else-if="tab === 'todo'">
        <div class="todo-add">
          <input
            v-model="draft"
            class="ep-input"
            :placeholder="$t('todo_new_ph')"
            @keydown.enter.prevent="addTodo"
          />
          <button type="button" class="btn btn-icon btn-secondary" :disabled="!draft.trim()" @click="addTodo">
            <Icon name="plus" :size="15" />
          </button>
        </div>
        <div v-if="!state.todos.length" class="muted ctx-line">{{ $t("todo_empty") }}</div>
        <template v-for="todo in state.todos" :key="todo.id">
          <div v-if="editingTodo === todo.id" class="todo-edit">
            <input
              v-model="editContent"
              class="ep-input"
              :placeholder="$t('todo_new_ph')"
              @keydown.enter.prevent="saveEdit(todo)"
              @keydown.esc="cancelEdit"
            />
            <div class="todo-edit-meta">
              <label class="todo-field">
                <span>{{ $t("todo_due") }}</span>
                <input v-model="editDue" type="datetime-local" class="ep-input" />
              </label>
              <label class="todo-field">
                <span>{{ $t("todo_assignee") }}</span>
                <input v-model="editAssignee" class="ep-input" :placeholder="$t('todo_assignee_ph')" />
              </label>
            </div>
            <div class="todo-edit-actions">
              <button type="button" class="btn btn-sm btn-secondary" @click="saveEdit(todo)">
                <Icon name="check" :size="14" />
                {{ $t("save") }}
              </button>
              <button type="button" class="btn btn-sm btn-secondary" @click="cancelEdit">
                {{ $t("cancel") }}
              </button>
            </div>
          </div>
          <div
            v-else
            class="todo-row"
            :class="{ done: todo.status === 'completed' }"
          >
            <button type="button" class="todo-status" :title="$t('todo_s_pending')" @click="cycle(todo)">
              <Icon :name="todo.status === 'completed' ? 'check' : 'square'" :size="14" />
            </button>
            <div class="todo-body">
              <span class="truncate">{{ todo.content }}</span>
              <div v-if="todo.due_at || todo.assignee" class="todo-meta">
                <span v-if="todo.due_at" class="chip num" :class="{ 'chip-wr': isOverdue(todo) }">
                  {{ fmtTs(todo.due_at) }}
                </span>
                <span v-if="todo.assignee" class="chip">@{{ todo.assignee }}</span>
              </div>
            </div>
            <button type="button" class="btn btn-icon btn-ghost btn-xs" :title="$t('todo_edit')" @click="startEdit(todo)">
              <Icon name="edit" :size="13" />
            </button>
            <button type="button" class="btn btn-icon btn-ghost btn-xs" @click="deleteTodo(todo)">
              <Icon name="trash" :size="13" />
            </button>
          </div>
        </template>
      </template>

      <template v-else>
        <div v-if="previewBusy" class="skeleton skeleton-block" />
        <template v-else-if="preview">
          <div class="ctx-line muted num">
            <span v-if="preview.debug?.low_token" class="chip">{{ $t("sess_policy_low_token") }}</span>
            {{ (preview.debug?.parts ?? []).length }} · {{ preview.system_chars }} {{ $t("prompt_chars") }}
            <template v-if="preview.history_turns"> · {{ preview.history_turns }} {{ $t("prompt_turns") }}</template>
          </div>
          <details v-for="part in preview.debug?.parts ?? []" :key="part.kind" class="inject-part">
            <summary>
              <span class="mono">{{ part.kind }}</span>
              <span class="muted num">{{ part.chars }}</span>
              <span v-if="part.required" class="chip">{{ $t("prompt_required") }}</span>
            </summary>
            <pre>{{ part.preview }}</pre>
          </details>
          <details class="inject-full">
            <summary>{{ $t("prompt_preview") }}</summary>
            <pre>{{ preview.system }}</pre>
          </details>
        </template>
        <div v-else class="muted ctx-line">—</div>
      </template>
    </div>
  </aside>
</template>

<style scoped>
.ctx {
  display: flex;
  flex-direction: column;
  width: 300px;
  flex-shrink: 0;
  min-height: 0;
  border-left: 1px solid var(--bd);
  background: var(--bg-t);
}

.ctx-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 10px 10px 12px;
  border-bottom: 1px solid var(--bd);
}

.ctx-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px;
}

.ctx-section + .ctx-section {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid var(--bd);
}

.ctx-title {
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
}

.ctx-line {
  font-size: 13px;
  line-height: 1.6;
}

.ctx-line + .ctx-line {
  margin-top: 4px;
}

.ctx-section > .field {
  margin-top: 10px;
}

.ctx-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.todo-add {
  display: flex;
  align-items: center;
  gap: 6px;
}

.todo-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  font-size: 13px;
}

.todo-row:hover {
  background: var(--bg-s);
}

.todo-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.todo-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.todo-edit {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
  padding: 8px;
  border-radius: var(--radius-sm);
  background: var(--bg-s);
}

.todo-edit-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.todo-field {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  min-width: 120px;
  color: var(--tx-t);
  font-size: 11px;
}

.todo-field .ep-input {
  width: 100%;
  padding: 6px 8px;
  font-size: 12px;
}

.todo-edit-actions {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
}

.todo-row.done {
  color: var(--tx-t);
  text-decoration: line-through;
}

.todo-status {
  display: inline-flex;
  padding: 2px;
  border: none;
  background: transparent;
  color: var(--tx-t);
  cursor: pointer;
}

.todo-row.done .todo-status {
  color: var(--ok-c);
}

.inject-part {
  margin-top: 6px;
  padding: 6px 8px;
  border-radius: var(--radius-sm);
  background: var(--bg-s);
  font-size: 12px;
}

.inject-part summary,
.inject-full summary {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  list-style: none;
}

.inject-part pre,
.inject-full pre {
  max-height: 220px;
  margin: 6px 0 0;
  overflow: auto;
  font-family: var(--font-mono);
  font-size: 11px;
  line-height: 1.55;
  color: var(--tx-s);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.inject-full {
  margin-top: 10px;
  font-size: 12px;
}

.inject-full summary {
  color: var(--tx-s);
}

@media (max-width: 1100px) {
  .ctx {
    position: fixed;
    top: calc(56px + 2 * var(--gap-shell));
    right: 12px;
    bottom: 12px;
    z-index: 60;
    width: min(340px, calc(100vw - 24px));
    border: 1px solid var(--glass-border);
    border-radius: var(--radius-lg);
    background: var(--glass-strong);
    -webkit-backdrop-filter: var(--glass-blur);
    backdrop-filter: var(--glass-blur);
    box-shadow: var(--shadow-float);
  }
}
</style>
