import type { Session } from "@/sections/chat/types";

import { api, type ApiResultOf } from "./client";

export interface UsageToday {
  tokens: number;
  calls: number;
  limit: number;
}

export interface StatusData {
  version: string;
  models: number;
  tools: Record<string, number>;
  sessions: number;
  tasks: number;
  eco: Record<string, unknown>;
  mcp: { name: string; status: string; tools: number }[];
  security_level: string;
  trust_agent: boolean;
  takeovers: number;
  dashboard_auth: boolean;
  usage_today: UsageToday;
}

export interface RunningItem {
  session: string;
  agent: string;
  status: string;
  started: number;
  steps: number;
  text_head: string;
  error: string;
}

export interface Subjob {
  sub_key: string;
  status: string;
  task: string;
  parent_chat_key: string;
  started: number;
  finished?: number;
  ms?: number;
  error?: string;
}

export interface UsageDay {
  date: string;
  tokens: number;
  calls: number;
  by_chat: Record<string, number>;
  by_model: Record<string, { tokens: number; in?: number; out?: number }>;
  by_user: Record<string, number>;
  by_origin: Record<string, { tokens: number; calls: number }>;
}

export interface FlowRow {
  ts: number;
  chat_key: string;
  origin: string;
  model: string;
  in: number;
  out: number;
}

export interface UsageData {
  days?: UsageDay[];
  limit?: number;
  user_limit?: number;
  flow?: FlowRow[];
}

export interface UsageRecord {
  chat_key: string;
  name: string;
  ts: number;
  model: string;
  tokens: number | null;
  preview: string;
}

export interface CostData {
  daily?: { date: string; cost: number }[];
  by_model?: Record<string, number>;
  total?: number;
}

export interface AuditEntry {
  ts: number;
  tool: string;
  detail: unknown;
  user_id?: string;
  chat_key?: string;
}

export interface StorageDomain {
  id: string;
  keys: number;
  bytes: number;
}

export interface StorageFileDir {
  id: string;
  path: string;
  files: number;
  bytes: number;
}

export interface StorageOverview {
  domains?: StorageDomain[];
  files?: StorageFileDir[];
  total_bytes?: number;
}

export interface MigrationStepState {
  status: string;
  changed: number;
  at: number;
  trigger: string;
}

export interface MigrationStepResult extends MigrationStepState {
  id: string;
  detail?: Record<string, unknown>;
}

export interface MigrationReport {
  at: number;
  trigger: string;
  version: string;
  steps: MigrationStepResult[];
}

export interface MigrationsData {
  report?: MigrationReport | null;
  state?: Record<string, MigrationStepState>;
}

export interface TrashItem {
  token: string;
  kind: string;
  summary: string;
  ts: number;
  /** 剩余秒；-1 表示不按天清理 */
  expires_in: number;
}

export interface SessionsPayload {
  sessions?: Session[];
  total?: number;
  start?: number;
  limit?: number;
  next_cursor?: string;
  changed?: boolean;
}

export interface AdapterBot {
  id: string;
  status: string;
  last_active?: number | null;
  nickname?: string;
}

export interface AdapterInfo {
  platform: string;
  status: string;
  enabled: boolean;
  bots: AdapterBot[];
  /** 平台级（platform:*）绑定的人格 id */
  persona: string;
}

export interface AccountInfo {
  account: string;
  platforms: string[];
  sessions: number;
  persona: string;
}

export interface IdentitySuggestion {
  source: string;
  target: string;
  detail: string;
}

export interface AccountsData {
  accounts?: { adapters?: AdapterInfo[]; accounts?: AccountInfo[] };
  identity_map?: Record<string, string>;
  identity_suggestions?: IdentitySuggestion[];
}

const BASE = "/api/qvq";

export function getAccounts(): Promise<ApiResultOf<AccountsData>> {
  return api<AccountsData>(`${BASE}/accounts`);
}

/** mode=alias 仅映射 / merge 合并 / overwrite 覆盖 */
export function identitySet(
  source: string,
  target: string,
  mode: "alias" | "merge" | "overwrite",
): Promise<ApiResultOf<Record<string, unknown>>> {
  return api(`${BASE}/identity/set`, "POST", { source, target, mode });
}

export function identityRemove(source: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/identity/remove`, "POST", { source });
}

export function getSessions(
  params: { limit?: number; start?: number; cursor?: string; changed_since?: number; archived?: boolean; q?: string } = {},
): Promise<ApiResultOf<SessionsPayload>> {
  const query = new URLSearchParams();
  if (params.limit) query.set("limit", String(params.limit));
  if (params.start) query.set("start", String(params.start));
  if (params.cursor) query.set("cursor", params.cursor);
  if (params.changed_since) query.set("changed_since", String(params.changed_since));
  if (params.archived) query.set("archived", "1");
  if (params.q) query.set("q", params.q);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api(`/api/qvq/sessions${suffix}`);
}

export function setSessionFlags(
  chatKey: string,
  flags: { pinned?: boolean; archived?: boolean },
): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/session/flags`, "POST", { chat_key: chatKey, ...flags });
}

export function renameSession(chatKey: string, name: string): Promise<ApiResultOf<{ ok: boolean; name: string }>> {
  return api(`${BASE}/session/rename`, "POST", { chat_key: chatKey, name });
}

export function resetSession(chatKey: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/sessions/reset`, "POST", { chat_key: chatKey });
}

export function deleteSession(chatKey: string): Promise<ApiResultOf<{ ok: boolean; undo?: string }>> {
  return api(`${BASE}/sessions/delete`, "POST", { chat_key: chatKey });
}

export function deleteArchivedSessions(): Promise<ApiResultOf<{ ok: boolean; removed: number }>> {
  return api(`${BASE}/sessions/delete-archived`, "POST", {});
}

export function batchDeleteSessions(chatKeys: string[]): Promise<ApiResultOf<{ ok: boolean; removed: number }>> {
  return api(`${BASE}/sessions/batch-delete`, "POST", { chat_keys: chatKeys });
}

export function mergeAccounts(
  platform: string,
  fromAccount: string,
  toAccount: string,
  mode: "merge" | "overwrite" = "merge",
): Promise<ApiResultOf<{ ok: boolean; migrated: number; failed?: unknown[] }>> {
  return api(`${BASE}/identity/merge_account`, "POST", {
    platform,
    from: fromAccount,
    to: toAccount,
    mode,
  });
}

export function batchDeleteKb(ids: string[]): Promise<ApiResultOf<{ ok: boolean; removed: number; undo?: string }>> {
  return api(`${BASE}/kb/batch-delete`, "POST", { ids });
}

export function batchDeleteSkills(names: string[]): Promise<ApiResultOf<{ ok: boolean; removed: number; undo?: string }>> {
  return api(`${BASE}/skills/batch-delete`, "POST", { names });
}

export function getStatus(): Promise<ApiResultOf<StatusData>> {
  return api<StatusData>(`${BASE}/status`);
}

export function getRunning(): Promise<ApiResultOf<{ running?: RunningItem[] }>> {
  return api(`${BASE}/running`);
}

/** 取消运行中的对话流 */
export function cancelChat(session: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/chat/cancel`, "POST", { session });
}

export function getSubjobs(): Promise<ApiResultOf<{ jobs?: Subjob[]; total?: number }>> {
  return api(`${BASE}/subjobs`);
}

export function cancelSubjob(subKey: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/subjobs/cancel`, "POST", { sub_key: subKey });
}

export function getUsage(days = 14, flow = 2): Promise<ApiResultOf<UsageData>> {
  return api<UsageData>(`${BASE}/usage?days=${days}&flow=${flow}`);
}

export function getUsageRecords(limit = 60): Promise<ApiResultOf<{ items?: UsageRecord[] }>> {
  return api(`${BASE}/usage/records?limit=${limit}`);
}

export function getCosts(): Promise<ApiResultOf<CostData>> {
  return api(`${BASE}/costs`);
}

export function getAudit(params: {
  limit?: number;
  offset?: number;
  tool?: string;
  keyword?: string;
  since?: number;
  until?: number;
} = {}): Promise<ApiResultOf<{ entries?: AuditEntry[]; total?: number }>> {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "" && value !== 0) query.set(key, String(value));
  }
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return api(`/api/qvq/audit${suffix}`);
}

/** 按「最新在前」序号批删；clear=true 清空全部 */
export function deleteAudit(body: { indexes?: number[]; clear?: boolean }): Promise<ApiResultOf<{ ok: boolean; removed: number }>> {
  return api(`${BASE}/audit/delete`, "POST", body);
}

export function getMigrations(): Promise<ApiResultOf<MigrationsData>> {
  return api(`${BASE}/migrations`);
}

/** 手动执行一次遗留数据迁移（幂等） */
export function runMigrations(): Promise<ApiResultOf<{ ok: boolean; report: MigrationReport }>> {
  return api(`${BASE}/migrations/run`, "POST", {});
}

export function getStorage(): Promise<ApiResultOf<StorageOverview>> {
  return api<StorageOverview>(`${BASE}/storage`);
}

export function getStorageKeys(domain: string): Promise<ApiResultOf<{ keys?: { key: string; bytes: number }[]; total?: number }>> {
  return api(`${BASE}/storage/keys?domain=${encodeURIComponent(domain)}`);
}

export interface ExportJob {
  id: string;
  name: string;
  media_type: string;
  status: "queued" | "running" | "done" | "failed" | "cancelled";
  stage: string;
  progress: number;
  eta_secs: number | null;
  files: number;
  bytes: number;
  size: number;
  error: string;
  created_at: number;
  expires_at: number;
}

/** 创建导出任务；成品经 exportJobDownloadUrl 领取 */
export function createExportJob(body: {
  format: "json" | "zip";
  sanitize?: boolean;
  domains?: string[];
}): Promise<ApiResultOf<{ job: ExportJob }>> {
  return api(`${BASE}/export/jobs`, "POST", body);
}

export function getExportJobs(): Promise<ApiResultOf<{ jobs?: ExportJob[] }>> {
  return api(`${BASE}/export/jobs`);
}

export function cancelExportJob(job: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/export/cancel`, "POST", { job });
}

export function exportJobDownloadUrl(job: string): string {
  return `${BASE}/export/download?job=${encodeURIComponent(job)}`;
}

export function getStorageEntry(key: string): Promise<ApiResultOf<{ key: string; value: string; truncated: boolean; bytes: number }>> {
  return api(`${BASE}/storage/entry?key=${encodeURIComponent(key)}`);
}

export function deleteStorageKeys(keys: string[]): Promise<ApiResultOf<{ ok: boolean; removed: number; freed: number }>> {
  return api(`${BASE}/storage/delete`, "POST", { keys });
}

export function cleanupStorage(domains: string[]): Promise<ApiResultOf<{ ok: boolean; removed: number; freed: number }>> {
  return api(`${BASE}/storage/cleanup`, "POST", { domains });
}

export function slimStorage(): Promise<ApiResultOf<{ ok: boolean; slimmed?: number; freed?: number }>> {
  return api(`${BASE}/storage/slim`, "POST", {});
}

/** 分域重置；config=true 时把 QvQChat 设置写回默认（view_token / admins 保留） */
export function resetAll(
  scopes: string[],
  config = false,
): Promise<ApiResultOf<{ ok: boolean; scopes: string[]; removed: number; freed: number; config_keys: string[] }>> {
  return api(`${BASE}/reset`, "POST", { scopes, config });
}

export function getTrash(): Promise<ApiResultOf<{ items?: TrashItem[]; retention_days?: number }>> {
  return api(`${BASE}/trash/list`);
}

export function restoreTrash(token: string): Promise<ApiResultOf<{ ok: boolean; kind?: string }>> {
  return api(`${BASE}/trash/restore`, "POST", { token });
}

export function deleteTrash(token: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/trash/delete`, "POST", { token });
}

export interface ImportOptions {
  sections?: string[];
  strategies?: Record<string, string>;
}

export interface ImportPeek {
  sections?: string[];
  files?: string[];
  version?: number;
  sanitize?: boolean;
}

export function importData(
  data: Record<string, unknown>,
  options: ImportOptions = {},
): Promise<ApiResultOf<{ ok: boolean; applied?: string[]; errors?: Record<string, string> }>> {
  return api(`${BASE}/import`, "POST", { data, ...options });
}

export function importZip(
  dataB64: string,
  options: ImportOptions & { peek?: boolean } = {},
): Promise<ApiResultOf<{ ok: boolean; applied?: string[]; errors?: Record<string, string> } & ImportPeek>> {
  return api(`${BASE}/import/zip`, "POST", { data_b64: dataB64, ...options });
}

export { apiBlob } from "./client";
