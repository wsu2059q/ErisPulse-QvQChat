import { reactive } from "vue";

import { API_BASE, api, authHeaders, isOk, type ApiResultOf } from "@/api/client";
import { parseData, readSse } from "@/api/stream";
import { noteSessionNames, setSessionName } from "@/app/sessionNames";
import { subscribeEvents } from "@/app/events";
import { toast } from "@/app/toast";
import {
  LIVE_POLL_MS,
  LIVE_SSE_STALE_MS,
  MESSAGE_GROUP_GAP_SECS,
  MESSAGES_PAGE_SIZE,
  SESSIONS_LIMIT,
} from "@/app/constants";
import { t } from "@/i18n";
import { fmtRelTs } from "@/utils/format";
import type {
  Attachment,
  LiveSegment,
  LiveStreamState,
  Message,
  MessageHit,
  MessageSearchResponse,
  MessagesResponse,
  ModelEntry,
  PersonaEntry,
  HandoverState,
  QueueItem,
  Session,
  SessionsResponse,
  SkillEntry,
  TodoEntry,
  ToolEntry,
} from "./types";

const SEEN_KEY = "qvq_seen";
const EFFORT_KEY = "qvq_chat_effort";
const DRAFT_PREFIX = "qvq_draft_";
const LAST_CHAT_KEY = "qvq_last_chat";

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeJson(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    return;
  }
}

export interface ChatState {
  sessions: Session[];
  accounts: Record<string, { account: string; platforms?: string[]; sessions?: number; persona?: string }>;
  query: string;
  accountFilter: string;
  sortBy: "updated" | "turns" | "name";
  activeKey: string;
  messages: Message[];
  total: number;
  msgStart: number;
  loadingSessions: boolean;
  loadingMessages: boolean;
  sending: boolean;
  streamKey: string;
  live: LiveStreamState | null;
  queue: QueueItem[];
  draft: string;
  attachments: Attachment[];
  quote: { role: "user" | "assistant"; text: string } | null;
  editing: { index: number; text: string } | null;
  models: ModelEntry[];
  personas: PersonaEntry[];
  bindings: Record<string, string>;
  skills: SkillEntry[];
  tools: ToolEntry[];
  todos: TodoEntry[];
  handover: HandoverState | null;
  runningSessions: string[];
  status: Record<string, unknown>;
  effort: string;
  /** 单次发送的覆盖项：模型、人格 */
  model: string;
  persona: string;
}

export const state = reactive<ChatState>({
  sessions: [],
  accounts: {},
  query: "",
  accountFilter: "",
  sortBy: "updated",
  activeKey: "",
  messages: [],
  total: 0,
  msgStart: 0,
  loadingSessions: false,
  loadingMessages: false,
  sending: false,
  streamKey: "",
  live: null,
  queue: [],
  draft: "",
  attachments: [],
  quote: null,
  editing: null,
  models: [],
  personas: [],
  bindings: {},
  skills: [],
  tools: [],
  todos: [],
  handover: null,
  runningSessions: [],
  status: {},
  effort: readJson<string>(EFFORT_KEY, ""),
  model: "",
  persona: "",
});

/** 各会话的已读时间戳（秒），存 localStorage */
export const seen = reactive<Record<string, number>>(readJson(SEEN_KEY, {}));

export function isUnread(session: Session): boolean {
  if (session.chat_key === state.activeKey) return false;
  return (session.updated ?? 0) > (seen[session.chat_key] ?? 0);
}

export function markSeen(chatKey: string): void {
  seen[chatKey] = Math.floor(Date.now() / 1000);
  writeJson(SEEN_KEY, seen);
}

export function activeSession(): Session | undefined {
  return state.sessions.find((item) => item.chat_key === state.activeKey);
}

export function setEffort(value: string): void {
  state.effort = value;
  writeJson(EFFORT_KEY, value);
}

export function draftKey(chatKey: string): string {
  return DRAFT_PREFIX + chatKey;
}

export function saveDraft(chatKey: string, text: string): void {
  try {
    if (text) localStorage.setItem(draftKey(chatKey), text);
    else localStorage.removeItem(draftKey(chatKey));
  } catch {
    return;
  }
}

export function lastChatKey(): string {
  try {
    return localStorage.getItem(LAST_CHAT_KEY) ?? "";
  } catch {
    return "";
  }
}

export function loadDraft(chatKey: string): string {
  try {
    return localStorage.getItem(draftKey(chatKey)) ?? "";
  } catch {
    return "";
  }
}

export function clearDraft(chatKey: string): void {
  try {
    localStorage.removeItem(draftKey(chatKey));
  } catch {
    return;
  }
}

let stopTodoEvents: (() => void) | undefined;
let liveTimer: number | undefined;
let searchTimer: number | undefined;
let lastSseAt = 0;
let streamGeneration = 0;
let sessionsRequest = 0;
let messagesRequest = 0;
const finishingRuns = new Map<string, Promise<void>>();

export async function loadSessions(): Promise<void> {
  const request = ++sessionsRequest;
  state.loadingSessions = true;
  try {
    const query = state.query.trim();
    const data = (await api(
      `/api/qvq/sessions?limit=${SESSIONS_LIMIT}${query ? `&q=${encodeURIComponent(query)}` : ""}`,
    )) as ApiResultOf<SessionsResponse>;
    if (request !== sessionsRequest || !isOk(data)) return;
    state.sessions = data.sessions ?? [];
    noteSessionNames(data.sessions);
    const accounts: ChatState["accounts"] = {};
    for (const item of data.accounts?.accounts ?? []) accounts[item.account] = item;
    state.accounts = accounts;
  } catch {
    return;
  } finally {
    if (request === sessionsRequest) state.loadingSessions = false;
  }
}

let stopSessionEvents: (() => void) | undefined;
let sessionPollUsers = 0;

export function startSessionPoll(): void {
  sessionPollUsers += 1;
  if (stopSessionEvents) return;
  stopSessionEvents = subscribeEvents((event) => {
    if (event.type === "session.changed" && event.data.removed) setSessionName(String(event.data.chat_key), "");
    if (event.type === "snapshot" || event.type === "session.changed") void loadSessions();
  });
}

export function stopSessionPoll(): void {
  sessionPollUsers = Math.max(0, sessionPollUsers - 1);
  if (sessionPollUsers) return;
  stopSessionEvents?.();
  stopSessionEvents = undefined;
}

export async function loadMessages(chatKey: string, limit = MESSAGES_PAGE_SIZE): Promise<boolean> {
  const request = ++messagesRequest;
  state.loadingMessages = true;
  try {
    const data = await api<MessagesResponse>(`/api/qvq/session/messages?chat_key=${encodeURIComponent(chatKey)}&limit=${limit}`);
    if (request !== messagesRequest || chatKey !== state.activeKey) return false;
    if (!isOk(data)) {
      toast(String(data.error || `HTTP ${data.__http}`), "er");
      return false;
    }
    state.messages = data.messages ?? [];
    state.total = data.total ?? state.messages.length;
    state.msgStart = data.start ?? Math.max(0, state.total - state.messages.length);
    return true;
  } catch (error) {
    if (request === messagesRequest && chatKey === state.activeKey) toast(String(error), "er");
    return false;
  } finally {
    if (request === messagesRequest) state.loadingMessages = false;
  }
}

export async function loadOlder(): Promise<boolean> {
  const key = state.activeKey;
  if (!key || state.loadingMessages || state.messages.length >= state.total) return false;
  const start = Math.max(0, state.msgStart - MESSAGES_PAGE_SIZE);
  const limit = state.msgStart - start;
  if (limit <= 0) return false;
  const data = (await api(
    `/api/qvq/session/messages?chat_key=${encodeURIComponent(key)}&limit=${limit}&start=${start}`,
  )) as ApiResultOf<MessagesResponse>;
  if (key !== state.activeKey || !isOk(data)) return false;
  const older = data.messages ?? [];
  state.messages = [...older, ...state.messages];
  state.msgStart = data.start ?? start;
  return older.length > 0;
}

/** 跳转到指定上下文下标：取该消息附近的一页替换窗口，返回是否仍在当前会话 */
export async function jumpToContext(index: number): Promise<boolean> {
  const key = state.activeKey;
  if (!key) return false;
  const start = Math.max(0, index - Math.floor(MESSAGES_PAGE_SIZE / 2));
  const data = (await api(
    `/api/qvq/session/messages?chat_key=${encodeURIComponent(key)}&start=${start}&limit=${MESSAGES_PAGE_SIZE}`,
  )) as ApiResultOf<MessagesResponse>;
  if (key !== state.activeKey) return false;
  if (!isOk(data)) return false;
  state.messages = data.messages ?? [];
  state.total = data.total ?? state.messages.length;
  state.msgStart = data.start ?? start;
  return true;
}

export async function searchMessageHits(
  query: string,
  limit = 100,
): Promise<{ hits: MessageHit[]; total: number; failed: boolean }> {
  const key = state.activeKey;
  const text = query.trim();
  if (!key || !text) return { hits: [], total: 0, failed: false };
  try {
    const data = (await api(
      `/api/qvq/session/messages/search?chat_key=${encodeURIComponent(key)}&q=${encodeURIComponent(text)}&limit=${limit}`,
    )) as ApiResultOf<MessageSearchResponse>;
    if (key !== state.activeKey) return { hits: [], total: 0, failed: false };
    if (!isOk(data)) return { hits: [], total: 0, failed: true };
    return { hits: data.hits ?? [], total: data.total ?? 0, failed: false };
  } catch {
    return { hits: [], total: 0, failed: true };
  }
}

export async function loadTodos(): Promise<void> {
  const key = state.activeKey;
  if (!key) return;
  const data = await api(`/api/qvq/todo?chat_key=${encodeURIComponent(key)}`);
  if (key !== state.activeKey) return;
  state.todos = (data.todos as TodoEntry[]) ?? [];
}

export function startTodoPoll(): void {
  if (stopTodoEvents) return;
  stopTodoEvents = subscribeEvents((event) => {
    if (event.type === "snapshot" || (event.type === "todo.changed" && event.data.chat_key === state.activeKey)) void loadTodos();
  });
}

export function stopTodoPoll(): void {
  stopTodoEvents?.();
  stopTodoEvents = undefined;
}

export async function loadHandover(): Promise<void> {
  const key = state.activeKey;
  if (!key || key.startsWith("sub:")) {
    state.handover = null;
    return;
  }
  const data = await api(`/api/qvq/handover?chat_key=${encodeURIComponent(key)}`);
  if (key !== state.activeKey) return;
  state.handover = (data.active ? (data as unknown as HandoverState) : null) ?? null;
}

export async function loadRuntime(): Promise<void> {
  const data = await api("/api/qvq/running");
  state.runningSessions = (data.sessions as string[]) ?? [];
  state.status = data;
}

export async function loadMeta(): Promise<void> {
  const [models, personas, skills, tools] = await Promise.all([
    api("/api/qvq/models"),
    api("/api/qvq/personas"),
    api("/api/qvq/skills"),
    api("/api/qvq/tools"),
  ]);
  state.models = (models.models as ModelEntry[]) ?? [];
  state.personas = (personas.personas as PersonaEntry[]) ?? [];
  state.bindings = (personas.bindings as Record<string, string>) ?? {};
  state.skills = (skills.skills as SkillEntry[]) ?? [];
  state.tools = ((tools.tools as ToolEntry[]) ?? []).filter((tool) => tool.origin === "mcp");
}

export function groupedMessages(): Array<Message & { newGroup: boolean; rel: string }> {
  const out: Array<Message & { newGroup: boolean; rel: string }> = [];
  state.messages.forEach((message, index) => {
    const prev = state.messages[index - 1];
    const gap = (message.ts ?? 0) - (prev?.ts ?? 0);
    const newGroup = !prev || prev.role !== message.role || gap > MESSAGE_GROUP_GAP_SECS;
    out.push({ ...message, newGroup, rel: !prev || gap > MESSAGE_GROUP_GAP_SECS ? fmtRelTs(message.ts, t) : "" });
  });
  return out;
}

/** 会话分组：置顶、最近、网页沙箱、已归档 */
export type SessionGroupKey = "pinned" | "recent" | "sandbox" | "archived";

export function sessionGroups(): Array<{ key: SessionGroupKey; items: Session[] }> {
  const sort = state.sortBy;
  const filter = (items: Session[]): Session[] => {
    const filtered = items.filter((item) => {
      if (state.accountFilter) {
        const tail = item.chat_key.split(":").pop() ?? "";
        if (!tail.endsWith(`@${state.accountFilter}`)) return false;
      }
      return true;
    });
    return filtered.sort((a, b) => {
      if (Boolean(b.live) !== Boolean(a.live)) return b.live ? 1 : -1;
      if (sort === "turns") return (b.turns ?? 0) - (a.turns ?? 0);
      if (sort === "name") return (a.name || a.chat_key).localeCompare(b.name || b.chat_key);
      return (b.updated ?? 0) - (a.updated ?? 0);
    });
  };
  const isSandbox = (item: Session): boolean =>
    item.platform === "dashboard" || item.chat_key.startsWith("dashboard");
  const sessions = state.sessions;
  const groups: Array<{ key: SessionGroupKey; items: Session[] }> = [
    { key: "pinned", items: filter(sessions.filter((s) => s.pinned && !s.archived && !isSandbox(s))) },
    { key: "recent", items: filter(sessions.filter((s) => !s.pinned && !s.archived && !isSandbox(s))) },
    { key: "sandbox", items: filter(sessions.filter((s) => !s.pinned && !s.archived && isSandbox(s))) },
    { key: "archived", items: filter(sessions.filter((s) => s.archived)) },
  ];
  return groups.filter((group) => group.items.length > 0);
}

export function canSend(): boolean {
  return !state.sending && (state.draft.trim().length > 0 || state.attachments.length > 0);
}

export async function openSession(chatKey: string): Promise<void> {
  if (!chatKey) return;
  if (state.activeKey && state.activeKey !== chatKey) saveDraft(state.activeKey, state.draft);
  stopLivePoll();
  state.activeKey = chatKey;
  try {
    localStorage.setItem(LAST_CHAT_KEY, chatKey);
  } catch {
    // localStorage 不可写时仅本次会话内保持
  }
  state.messages = [];
  state.total = 0;
  state.msgStart = 0;
  state.live = null;
  state.sending = false;
  state.streamKey = "";
  state.draft = loadDraft(chatKey);
  state.attachments = [];
  state.quote = null;
  state.editing = null;
  markSeen(chatKey);
  await loadMessages(chatKey);
  if (state.activeKey !== chatKey) return;
  await Promise.all([loadTodos(), loadHandover()]);
  if (state.activeKey !== chatKey) return;
  stopTodoPoll();
  startTodoPoll();
  await reattach();
}

/** 会话正在服务端运行：接管实时流 */
export async function reattach(): Promise<void> {
  const key = state.activeKey;
  if (!key) return;
  const data = await api(`/api/qvq/chat/live?session=${encodeURIComponent(key)}`);
  if (key !== state.activeKey || data.status !== "running") return;
  state.live = {
    segments: (data.segments as LiveSegment[]) ?? [],
    reasoning: String(data.reasoning ?? ""),
    text: String(data.text ?? ""),
    status: "running",
  };
  state.sending = true;
  state.streamKey = key;
  startTodoPoll();
  void subscribeLive(key);
  startLivePoll();
}

let subscribeAbort: AbortController | null = null;

async function subscribeLive(key: string): Promise<void> {
  subscribeAbort?.abort();
  const ctrl = new AbortController();
  subscribeAbort = ctrl;
  try {
    const resp = await fetch(
      `${API_BASE}/api/qvq/chat/live/subscribe?session=${encodeURIComponent(key)}`,
      { headers: authHeaders(), signal: ctrl.signal },
    );
    if (!resp.ok) return;
    await readSse(resp, ({ event, data }) => {
      if (key !== state.activeKey) return;
      const payload = parseData(data);
      if (event === "snapshot") {
        state.live = {
          segments: (payload.segments as LiveSegment[]) ?? state.live?.segments ?? [],
          reasoning: String(payload.reasoning ?? ""),
          text: String(payload.text ?? ""),
          status: String(payload.status ?? "running"),
        };
        return;
      }
      applyEvent(event, payload);
    });
  } catch {
    if (ctrl.signal.aborted) return;
    toast(t("chat_busy"), "er");
  }
}

let liveFrame: number | null = null;
let pendingLive: LiveStreamState | null = null;
const pendingText = new Map<number, string>();
let pendingReasoning = "";

function flushLive(): void {
  if (liveFrame !== null) window.cancelAnimationFrame(liveFrame);
  liveFrame = null;
  if (pendingLive && state.live === pendingLive) {
    for (const [index, text] of pendingText) applyImmediate("delta", { i: index, t: text });
    if (pendingReasoning) applyImmediate("reasoning", { t: pendingReasoning });
  }
  pendingText.clear();
  pendingReasoning = "";
  pendingLive = null;
}

function applyEvent(event: string, payload: Record<string, unknown>): void {
  lastSseAt = Date.now();
  if ((event === "delta" || event === "reasoning") && state.live) {
    if (pendingLive && pendingLive !== state.live) flushLive();
    pendingLive = state.live;
    if (event === "delta") {
      const index = Number(payload.i ?? 0);
      pendingText.set(index, (pendingText.get(index) ?? "") + String(payload.t ?? ""));
    } else pendingReasoning += String(payload.t ?? "");
    if (liveFrame === null) liveFrame = window.requestAnimationFrame(flushLive);
    return;
  }
  flushLive();
  applyImmediate(event, payload);
}

function applyImmediate(event: string, payload: Record<string, unknown>): void {
  const live = state.live;
  if (!live) return;
  if (event === "delta") {
    const index = Number(payload.i ?? 0);
    const text = String(payload.t ?? "");
    while (live.segments.length <= index) live.segments.push({ type: "text", text: "" });
    const segment = live.segments[index];
    if (segment && segment.type === "text") segment.text += text;
    live.text += text;
  } else if (event === "reasoning") {
    live.reasoning += String(payload.t ?? "");
  } else if (event === "tool") {
    if (payload.phase === "start") {
      live.segments.push({ type: "tool", start: payload as never });
    } else {
      for (let i = live.segments.length - 1; i >= 0; i--) {
        const segment = live.segments[i];
        if (segment && segment.type === "tool" && !segment.end &&
          (!payload.span_id && !payload.step_id || (segment.start?.span_id || segment.start?.step_id) === (payload.span_id || payload.step_id))) {
          segment.end = payload as never;
          break;
        }
      }
    }
  } else if (event === "ui") {
    if (payload && Array.isArray(payload.components)) {
      live.segments.push({ type: "ui", surface: payload as never });
    }
  } else if (event === "reset") {
    live.segments = [];
    live.text = "";
    live.reasoning = "";
  } else if (event === "done") {
    live.text = String(payload.reply ?? live.text);
  } else if (event === "error") {
    toast(String(payload.error ?? "error"), "er");
  }
}

function startLivePoll(): void {
  if (liveTimer) return;
  lastSseAt = Date.now();
  liveTimer = window.setInterval(() => {
    if (!state.streamKey || Date.now() - lastSseAt < LIVE_SSE_STALE_MS) return;
    void pollLive();
  }, LIVE_POLL_MS);
}

export function stopLivePoll(): void {
  if (liveTimer) window.clearInterval(liveTimer);
  liveTimer = undefined;
}

async function pollLive(): Promise<void> {
  const key = state.streamKey;
  if (!key) return;
  const data = await api(`/api/qvq/chat/live?session=${encodeURIComponent(key)}`);
  if (key !== state.streamKey || data.status !== "running" || !state.live) return;
  if (Array.isArray(data.segments)) state.live.segments = data.segments as LiveSegment[];
  if (data.reasoning) state.live.reasoning = String(data.reasoning);
  if (data.text) state.live.text = String(data.text);
}

export interface SendPayload {
  text: string;
  attachments: Attachment[];
  quote?: { role: "user" | "assistant"; text: string } | null;
  model?: string;
  persona?: string;
  skills?: string[];
  mcpTools?: string[];
  temperature?: number;
  editIndex?: number;
}

/** 发送一条消息；队列在发送中时追加 */
export async function send(payload: SendPayload): Promise<boolean> {
  const key = state.activeKey;
  if (!key) return false;
  if (state.sending) {
    state.queue.push({ key, text: payload.text, atts: payload.attachments });
    toast(t("queue_added"));
    return true;
  }
  if (payload.editIndex !== undefined) {
    const data = await api("/api/qvq/session/rewind", "POST", {
      chat_key: key,
      index: payload.editIndex,
    });
    if (data.__http !== 200) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return false;
    }
  }
  const session = activeSession();
  if (session?.manual) {
    const data = await api("/api/qvq/takeover/say", "POST", { chat_key: key, text: payload.text });
    if (data.__http !== 200) {
      toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return false;
    }
    await loadMessages(key);
    return true;
  }
  return await streamSend(key, payload);
}

async function streamSend(key: string, payload: SendPayload): Promise<boolean> {
  const generation = ++streamGeneration;
  state.sending = true;
  state.streamKey = key;
  state.live = { segments: [], reasoning: "", text: "", status: "running" };
  const optimistic: Message = {
    role: "user",
    content: payload.text,
    atts: payload.attachments.map((att) => ({ name: att.name, data: att.data })),
  };
  state.messages.push(optimistic);
  startTodoPoll();
  startLivePoll();
  lastSseAt = Date.now();
  let accepted = false;
  const rollback = (): void => {
    const index = state.messages.indexOf(optimistic);
    if (index >= 0) state.messages.splice(index, 1);
    if (state.streamKey === key) {
      state.live = null;
      state.sending = false;
      state.streamKey = "";
    }
  };
  try {
    const resp = await fetch(`${API_BASE}/api/qvq/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify({
        session: key,
        text: payload.text,
        attachments: payload.attachments.map((att) => ({ name: att.name, mime: att.mime, data: att.data })),
        model: payload.model ?? state.model,
        persona: payload.persona ?? state.persona,
        skills: payload.skills ?? [],
        mcp_tools: payload.mcpTools ?? [],
        ...(payload.temperature ?? (state.effort ? Number(state.effort) : undefined)) !== undefined
          ? { temperature: Number(payload.temperature ?? state.effort) }
          : {},
      }),
    });
    if (resp.status === 409) {
      toast(t("chat_busy"), "wr");
      rollback();
      return false;
    }
    if (!resp.ok) {
      toast(`HTTP ${resp.status}`, "er");
      rollback();
      return false;
    }
    accepted = true;
    await readSse(resp, ({ event, data }) => {
      if (key !== state.activeKey || generation !== streamGeneration) return;
      applyEvent(event, parseData(data));
      if (event === "done" || event === "error" || event === "end") {
        void finishRun(key, generation);
      }
    });
    return true;
  } catch (error) {
    toast(String((error as Error).message ?? error), "er");
    if (!accepted) rollback();
    return accepted;
  } finally {
    await finishRun(key, generation);
  }
}

/** 结束一次运行：先取新一页消息再替换列表，然后清实时状态 */
export function finishRun(key: string, generation = streamGeneration): Promise<void> {
  if (generation !== streamGeneration) return Promise.resolve();
  const id = `${key}:${generation}`;
  const pending = finishingRuns.get(id);
  if (pending) return pending;
  const completed = completeRun(key, generation).then(synced => {
    finishingRuns.delete(id);
    if (!synced || generation !== streamGeneration || key !== state.activeKey || state.sending) return;
    const next = state.queue.findIndex(item => item.key === key);
    if (next >= 0) {
      const [item] = state.queue.splice(next, 1);
      if (item) void streamSend(key, { text: item.text, attachments: item.atts });
    }
  }).catch(error => { toast(String(error), "er"); }).finally(() => { finishingRuns.delete(id); });
  finishingRuns.set(id, completed);
  return completed;
}

async function completeRun(key: string, generation: number): Promise<boolean> {
  flushLive();
  let synced = true;
  try {
    if (key === state.activeKey) {
      synced = await loadMessages(key);
      if (generation === streamGeneration && key === state.activeKey) state.live = null;
    }
  } finally {
    if (generation === streamGeneration && state.streamKey === key) {
      state.sending = false;
      state.streamKey = "";
      stopLivePoll();
    }
  }
  void Promise.allSettled([loadSessions(), loadTodos(), loadHandover()]);
  return synced;
}

export async function cancelRun(): Promise<void> {
  const key = state.streamKey || state.activeKey;
  if (!key) return;
  const data = await api("/api/qvq/chat/cancel", "POST", { session: key });
  if (data.__http === 200 && data.ok) toast(t("chat_cancelled"));
  else toast(String(data.error ?? t("operation_failed")), "er");
}

export function scheduleSearch(): void {
  if (searchTimer) window.clearTimeout(searchTimer);
  if (!state.query.trim()) {
    void loadSessions();
    return;
  }
  searchTimer = window.setTimeout(() => void loadSessions(), 300);
}

export function effectiveModel(session: Session | undefined, model: string): string {
  return model || session?.ui?.model || "";
}

