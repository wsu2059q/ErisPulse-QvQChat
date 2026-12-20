import { describe, expect, it } from "vitest";

import type { Task, TaskRun } from "@/api/automation";
import { filterTasks, groupRuns, groupTasks, taskFilterCount } from "./tasks";

function task(overrides: Partial<Task>): Task {
  return { id: "t1", name: "task", ...overrides };
}

function run(overrides: Partial<TaskRun>): TaskRun {
  return { task_id: "t1", name: "task", at: 100, status: "ok", ...overrides };
}

describe("tasks helpers", () => {
  it("filters by state and keyword", () => {
    const tasks = [
      task({ id: "a", name: "日报", enabled: true, next_run: 200, prompt: "每天播报" }),
      task({ id: "b", name: "周报", enabled: false, prompt: "每周汇总" }),
      task({ id: "c", name: "失败任务", enabled: true, last_status: "error" }),
    ];
    expect(filterTasks(tasks, { filter: "active" }).map((item) => item.id)).toEqual(["a", "c"]);
    expect(filterTasks(tasks, { filter: "paused" }).map((item) => item.id)).toEqual(["b"]);
    expect(filterTasks(tasks, { filter: "failing" }).map((item) => item.id)).toEqual(["c"]);
    expect(filterTasks(tasks, { query: "周" }).map((item) => item.id)).toEqual(["b"]);
    expect(filterTasks(tasks, { filter: "active", query: "每天" }).map((item) => item.id)).toEqual(["a"]);
    expect(taskFilterCount(tasks, "all")).toBe(3);
    expect(taskFilterCount(tasks, "paused")).toBe(1);
  });

  it("groups by state, keeps system last and sorts failing first", () => {
    const tasks = [
      task({ id: "s1", name: "sys", task_kind: "profile_consolidate", next_run: 10 }),
      task({ id: "p1", name: "paused", enabled: false, next_run: 10 }),
      task({ id: "a2", name: "later", enabled: true, next_run: 300 }),
      task({ id: "a1", name: "soon", enabled: true, next_run: 200 }),
      task({ id: "a0", name: "failing", enabled: true, next_run: 900, last_status: "error" }),
    ];
    const groups = groupTasks(tasks);
    expect(groups.map((group) => group.key)).toEqual(["active", "paused", "system"]);
    expect(groups[0]?.tasks.map((item) => item.id)).toEqual(["a0", "a1", "a2"]);
    expect(groups[1]?.tasks.map((item) => item.id)).toEqual(["p1"]);
    expect(groups[2]?.tasks.map((item) => item.id)).toEqual(["s1"]);
  });

  it("aggregates runs by task and surfaces failures", () => {
    const runs = [
      run({ task_id: "a", name: "A", at: 500, status: "ok" }),
      run({ task_id: "b", name: "B", at: 400, status: "error", error: "boom" }),
      run({ task_id: "a", name: "A", at: 300, status: "error", error: "oof" }),
      run({ task_id: "a", name: "A", at: 200, status: "ok" }),
    ];
    const groups = groupRuns(runs);
    expect(groups.map((group) => group.task_id)).toEqual(["b", "a"]);
    const groupA = groups[1];
    expect(groupA?.total).toBe(3);
    expect(groupA?.errors).toBe(1);
    expect(groupA?.last.at).toBe(500);
    expect(groupA?.runs.map((item) => item.at)).toEqual([500, 300, 200]);
    const errors = groupRuns(runs, true);
    expect(errors.map((group) => group.task_id)).toEqual(["b", "a"]);
    expect(errors[1]?.total).toBe(1);
    expect(errors[1]?.last.status).toBe("error");
  });
});
