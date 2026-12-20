import { api, type ApiResultOf } from "./client";

export interface MemoryEntry {
  content: string;
  category: string;
  importance: number;
  ts: number;
  source: "user" | "auto";
}

export interface MemoryScope {
  chat_key: string;
  count: number;
  last_ts: number;
  last_text: string;
}

export interface ProfileItem {
  text: string;
  ts: number;
}

export interface UserProfile {
  traits: ProfileItem[];
  preferences: ProfileItem[];
  facts: ProfileItem[];
  updated: number;
  scope_verified?: boolean;
}

export type ProfileSection = "traits" | "preferences" | "facts";

export interface MemoryData {
  /** 不指定会话时返回全作用域清单 */
  scopes?: MemoryScope[];
  entries?: MemoryEntry[];
  total?: number;
  profile_user?: string;
  profile?: UserProfile;
}

export interface KbEntry {
  id: string;
  title: string;
  content: string;
  source: string;
  /** 可见域：空串为全局，其余为 chat:<key> 或平台名 */
  owner: string;
  created: number;
  updated?: number;
  triggers?: string[];
  priority?: number;
  cooldown_min?: number;
}

export interface KbStats {
  entries: number;
  chunks: number;
}

export interface KbHit {
  id: string;
  title: string;
  source: string;
  snippet: string;
  score: number;
}

const BASE = "/api/qvq";

// ---------- 记忆 ----------

/** 不传 chat_key 时返回作用域清单与最近活跃会话的画像 */
export function getMemory(
  chatKey?: string,
  options: { limit?: number; offset?: number } = {},
): Promise<ApiResultOf<MemoryData>> {
  const params = new URLSearchParams();
  if (chatKey) params.set("chat_key", chatKey);
  if (options.limit) params.set("limit", String(options.limit));
  if (options.offset) params.set("offset", String(options.offset));
  const query = params.toString() ? `?${params.toString()}` : "";
  return api<MemoryData>(`${BASE}/memory${query}`);
}

/** 传入 content 删除单条；传入 query 按关键词遗忘；都不传清空整个作用域 */
export function deleteMemory(
  chatKey: string,
  options: { content?: string; query?: string } = {},
): Promise<ApiResultOf<{ ok: boolean; removed: number }>> {
  return api(`${BASE}/memory/delete`, "POST", { chat_key: chatKey, ...options });
}

export function editProfile(
  userKey: string,
  section: ProfileSection,
  items: string[],
): Promise<ApiResultOf<{ ok: boolean; profile: UserProfile }>> {
  return api(`${BASE}/profile/edit`, "POST", { user_key: userKey, section, items });
}

export function clearProfile(userKey: string): Promise<ApiResultOf<{ ok: boolean; removed: number }>> {
  return api(`${BASE}/profile/clear`, "POST", { user_key: userKey });
}

// ---------- 知识库 ----------

/** 给出 q 时走后端检索，返回命中的完整条目 */
export function getKb(
  options: { limit?: number; offset?: number } = {},
): Promise<ApiResultOf<{ entries?: KbEntry[]; total?: number; stats?: KbStats }>> {
  const params = new URLSearchParams();
  if (options.limit) params.set("limit", String(options.limit));
  if (options.offset) params.set("offset", String(options.offset));
  const query = params.toString() ? `?${params.toString()}` : "";
  return api(`${BASE}/kb${query}`);
}

export function addKb(entry: Record<string, unknown>): Promise<ApiResultOf<{ ok: boolean; entry: KbEntry }>> {
  return api(`${BASE}/kb/add`, "POST", entry);
}

export function updateKb(entry: Record<string, unknown>): Promise<ApiResultOf<{ ok: boolean; entry: KbEntry }>> {
  return api(`${BASE}/kb/update`, "POST", entry);
}

export function deleteKb(id: string): Promise<ApiResultOf<{ ok: boolean; undo?: string }>> {
  return api(`${BASE}/kb/delete`, "POST", { id });
}

export function exportKb(): Promise<ApiResultOf<{ entries?: KbEntry[] }>> {
  return api(`${BASE}/kb/export`);
}

export function importKb(entries: KbEntry[]): Promise<ApiResultOf<{ ok: boolean; added: number }>> {
  return api(`${BASE}/kb/import`, "POST", { entries });
}

/** 检索测试：与对话注入同一套打分 */
export function searchKb(query: string): Promise<ApiResultOf<{ hits?: KbHit[] }>> {
  return api(`${BASE}/kb/search`, "POST", { query });
}

/** AI 整理：合并重复/补触发词/改标题，直接应用并返回报告 */
export function organizeKb(): Promise<ApiResultOf<{ ok: boolean; report: string; actions: number }>> {
  return api(`${BASE}/kb/organize`, "POST", {});
}
