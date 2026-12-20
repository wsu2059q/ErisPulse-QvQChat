import { api, type ApiResultOf } from "./client";

export interface Task {
  id: string;
  name: string;
  prompt?: string;
  schedule?: Record<string, unknown>;
  /** 原始计划文本，如 cron:0 9 * * * / every:6h / in:30m */
  schedule_raw?: string;
  platform?: string;
  /** group 为群聊，其余按私聊处理 */
  target_type?: string;
  target_id?: string;
  chat_key?: string;
  persona?: string;
  account?: string;
  model?: string;
  /** 内置任务类型：profile_consolidate / storage_maintain；用户任务为空或 chat */
  task_kind?: string;
  /** 是否启用调度（暂停后保留定义与下次计划，但不自动触发） */
  enabled?: boolean;
  /** 随机错峰窗口（分钟） */
  jitter_minutes?: number;
  next_run?: number;
  next_formatted?: string;
  last_run?: number;
  last_formatted?: string;
  /** 最近一次运行状态（ok / error） */
  last_status?: string;
}

export interface TaskSummary {
  total: number;
  enabled: number;
  paused: number;
  failing: number;
}

export interface TaskRun {
  task_id: string;
  name: string;
  at: number;
  at_formatted?: string;
  status: string;
  error?: string;
}

const BASE = "/api/qvq";

export function getTasks(): Promise<ApiResultOf<{ tasks?: Task[]; runs?: TaskRun[]; summary?: TaskSummary }>> {
  return api(`${BASE}/tasks`);
}

/** 新建或更新任务；id 存在即更新 */
export function saveTask(task: Record<string, unknown>): Promise<ApiResultOf<{ ok: boolean; task: Task }>> {
  return api(`${BASE}/tasks/save`, "POST", task);
}

export function runTask(id: string): Promise<ApiResultOf<{ ok: boolean; name: string }>> {
  return api(`${BASE}/tasks/run`, "POST", { id });
}

export function deleteTask(id: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/tasks/delete`, "POST", { id });
}

export function toggleTask(id: string, enabled: boolean): Promise<ApiResultOf<{ ok: boolean; task: Task }>> {
  return api(`${BASE}/tasks/toggle`, "POST", { id, enabled });
}

