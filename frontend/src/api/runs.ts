import { api } from "./client";

export interface RunRecord {
  id: string;
  root_id: string;
  parent_id: string;
  cause_id: string;
  chat_key: string;
  origin: string;
  kind?: string;
  state: string;
  text_head?: string;
  error?: string;
  model?: string;
  created_at: number;
  started_at: number;
  finished_at: number;
  duration: number;
  total_tokens?: number;
  prompt_tokens?: number;
  completion_tokens?: number;
  stages?: Record<string, number>;
  tool_calls?: number;
  model_calls?: number;
  observed_tokens?: number;
  usage_known_calls?: number;
  estimated_cost?: number;
  priced_calls?: number;
  context?: { parts: { kind: string; tokens: number }[]; history_tokens: number; user_tokens: number; context_length: number | null; packed_budget: number | null; dropped: Record<string, number>; overflow_turns: number; sources: { chat_key: string; kind: string }[]; memories: { id?: string; scope?: string; source_chat_key?: string }[] };
  retrieval?: { documents: { id: string; title: string; score: number | null; triggered: boolean }[] };
  delivery?: string;
  budget?: { enabled: boolean; source: string; preset: string; behaviors: string[] };
  tool_injection?: {
    mode?: string;
    reason?: string;
    model?: string;
    active_count?: number;
    catalog_count?: number;
    hidden_count?: number;
    injected_tokens?: number;
    pinned?: string[];
    selected?: string[];
    restored?: string[];
    activated?: string[];
    tool_search?: boolean;
  };
  interaction?: { id: string; prompt: string; kind: string; timeout?: number };
}
export interface RunEventRecord {
  seq: number;
  ts: number;
  type: string;
  run_id: string;
  data: Record<string, unknown>;
}

export function getRuns(rootId = "", signal?: AbortSignal) {
  const params = new URLSearchParams({ limit: "200" });
  if (rootId) params.set("root_id", rootId);
  return api<{ runs: RunRecord[]; total: number }>(`/api/qvq/runs?${params}`, "GET", undefined, { signal });
}
export function getRunDetail(id: string) {
  return api<{ run: RunRecord; events: RunEventRecord[] }>(`/api/qvq/runs/detail?id=${encodeURIComponent(id)}`);
}
export function cancelRecordedRun(id: string) { return api<{ ok: boolean }>("/api/qvq/runs/cancel", "POST", { id }); }
export function answerRun(id: string, interactionId: string, confirmed: boolean) {
  return api<{ ok: boolean }>("/api/qvq/runs/answer", "POST", { id, interaction_id: interactionId, confirmed });
}
