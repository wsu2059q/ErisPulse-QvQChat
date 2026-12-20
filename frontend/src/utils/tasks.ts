/** 定时任务列表的筛选、分组与运行历史聚合（纯函数，便于单测） */

import type { Task, TaskRun } from "@/api/automation";

export const SYSTEM_TASK_KINDS = new Set(["profile_consolidate", "storage_maintain"]);

export type TaskFilter = "all" | "active" | "paused" | "failing";
export type TaskGroupKey = "active" | "paused" | "system";

export interface TaskGroup {
  key: TaskGroupKey;
  tasks: Task[];
}

export interface TaskRunGroup {
  task_id: string;
  name: string;
  total: number;
  errors: number;
  last: TaskRun;
  runs: TaskRun[];
}

export function isSystemTask(task: Pick<Task, "task_kind">): boolean {
  return SYSTEM_TASK_KINDS.has(String(task.task_kind ?? ""));
}

export function isTaskEnabled(task: Pick<Task, "enabled">): boolean {
  return task.enabled !== false;
}

export function isTaskFailing(task: Pick<Task, "last_status">): boolean {
  return task.last_status === "error";
}

export function taskFilterCount(tasks: Task[], filter: TaskFilter): number {
  if (filter === "active") return tasks.filter(isTaskEnabled).length;
  if (filter === "paused") return tasks.filter((task) => !isTaskEnabled(task)).length;
  if (filter === "failing") return tasks.filter(isTaskFailing).length;
  return tasks.length;
}

export function filterTasks(
  tasks: Task[],
  options: { query?: string; filter?: TaskFilter; labelOf?: (task: Task) => string } = {},
): Task[] {
  const keyword = (options.query ?? "").trim().toLowerCase();
  const filter = options.filter ?? "all";
  return tasks.filter((task) => {
    if (filter === "active" && !isTaskEnabled(task)) return false;
    if (filter === "paused" && isTaskEnabled(task)) return false;
    if (filter === "failing" && !isTaskFailing(task)) return false;
    if (!keyword) return true;
    const fields = [
      task.name,
      task.id,
      task.prompt,
      task.schedule_raw,
      task.platform,
      task.target_type,
      task.target_id,
      task.persona,
      task.account,
      task.model,
      options.labelOf ? options.labelOf(task) : "",
    ];
    return fields.some((value) => String(value ?? "").toLowerCase().includes(keyword));
  });
}

function nextSortValue(task: Task): number {
  if (!isTaskEnabled(task)) return Number.MAX_SAFE_INTEGER;
  const next = Number(task.next_run || 0);
  return next > 0 ? next : Number.MAX_SAFE_INTEGER;
}

function sortTasks(tasks: Task[]): Task[] {
  return tasks.slice().sort((a, b) => {
    const failing = Number(isTaskFailing(b)) - Number(isTaskFailing(a));
    if (failing) return failing;
    const next = nextSortValue(a) - nextSortValue(b);
    if (next) return next;
    return String(a.name || a.id).localeCompare(String(b.name || b.id));
  });
}

/** 把任务归入启用中 / 已暂停 / 系统维护三组；有失败记录的任务排在组内最前 */
export function groupTasks(tasks: Task[]): TaskGroup[] {
  const active: Task[] = [];
  const paused: Task[] = [];
  const system: Task[] = [];
  for (const task of tasks) {
    if (isSystemTask(task)) system.push(task);
    else if (isTaskEnabled(task)) active.push(task);
    else paused.push(task);
  }
  const groups: TaskGroup[] = [];
  if (active.length) groups.push({ key: "active", tasks: sortTasks(active) });
  if (paused.length) groups.push({ key: "paused", tasks: sortTasks(paused) });
  if (system.length) groups.push({ key: "system", tasks: sortTasks(system) });
  return groups;
}

/** 把流水式运行记录按任务聚合：异常任务排在前面，组内按时间倒序 */
export function groupRuns(runs: TaskRun[], errorsOnly = false): TaskRunGroup[] {
  const map = new Map<string, TaskRunGroup>();
  for (const run of runs) {
    const id = String(run.task_id || run.name || "");
    let group = map.get(id);
    if (!group) {
      group = { task_id: id, name: run.name || id, total: 0, errors: 0, last: run, runs: [] };
      map.set(id, group);
    }
    group.runs.push(run);
  }
  const groups: TaskRunGroup[] = [];
  for (const group of map.values()) {
    group.runs.sort((a, b) => Number(b.at || 0) - Number(a.at || 0));
    if (errorsOnly) group.runs = group.runs.filter((run) => run.status === "error");
    if (!group.runs.length) continue;
    group.total = group.runs.length;
    group.errors = group.runs.filter((run) => run.status === "error").length;
    group.last = group.runs[0] as TaskRun;
    groups.push(group);
  }
  return groups.sort((a, b) => {
    const failing = Number(b.last.status === "error") - Number(a.last.status === "error");
    if (failing) return failing;
    return Number(b.last.at || 0) - Number(a.last.at || 0);
  });
}
