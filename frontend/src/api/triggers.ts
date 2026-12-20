import { api, type ApiResultOf } from "@/api/client";

export interface TriggerMatch {
  keywords?: string[];
  regex?: string;
  chat_keys?: string[];
}

export interface Trigger {
  id: string;
  name: string;
  kind: "command" | "message";
  enabled: boolean;
  command?: string;
  aliases?: string[];
  match?: TriggerMatch;
  prompt?: string;
  context?: string;
  persona?: string;
  model?: string;
  persist?: boolean;
  cooldown?: number;
  permission?: "all" | "admin";
  source?: string;
  last_run?: number;
  last_formatted?: string;
  runs_count?: number;
  last_error?: string;
}

export interface TriggerRun {
  trigger_id: string;
  name: string;
  kind: string;
  chat_key: string;
  text: string;
  status: string;
  error?: string;
  at: number;
  at_formatted?: string;
}

const BASE = "/api/qvq";

export function getTriggers(): Promise<ApiResultOf<{ triggers?: Trigger[]; runs?: TriggerRun[] }>> {
  return api(`${BASE}/triggers`);
}

export function saveTrigger(trigger: Record<string, unknown>): Promise<ApiResultOf<{ ok: boolean; trigger: Trigger }>> {
  return api(`${BASE}/triggers/save`, "POST", trigger);
}

export function deleteTrigger(id: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/triggers/delete`, "POST", { id });
}

export function toggleTrigger(id: string, enabled: boolean): Promise<ApiResultOf<{ ok: boolean; trigger: Trigger }>> {
  return api(`${BASE}/triggers/toggle`, "POST", { id, enabled });
}

export function previewTrigger(payload: Record<string, unknown>): Promise<ApiResultOf<{ prompt?: string; context?: string }>> {
  return api(`${BASE}/triggers/preview`, "POST", payload);
}
