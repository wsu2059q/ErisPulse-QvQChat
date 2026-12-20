import { isOk } from "@/api/client";
import { reactive } from "vue";

import { getSessions } from "@/api/ops";
import { baseChatKey } from "@/utils/chatKey";

/** 后端会话列表接口的单页上限 */
const PAGE_SIZE = 200;
/** 分页读取的页数上限 */
const MAX_PAGES = 50;

const names = reactive<Record<string, string>>({});
let pending: Promise<void> | null = null;
let loaded = false;

/** 登记接口行里出现的会话名 */
export function noteSessionNames(rows: { chat_key: string; name?: string }[] | undefined): void {
  for (const row of rows ?? []) {
    const name = String(row.name ?? "").trim();
    if (name) names[row.chat_key] = name;
    else delete names[row.chat_key];
  }
}

/** 更新或移除单个会话名（重命名、删除后调用） */
export function setSessionName(chatKey: string, name: string): void {
  if (name.trim()) names[chatKey] = name.trim();
  else delete names[chatKey];
}

/** 会话显示名：先按原键取，隔离键与子运行键回落到所属会话；未知返回空串 */
export function sessionName(chatKey: string): string {
  const direct = names[chatKey];
  if (direct) return direct;
  const base = baseChatKey(chatKey);
  return base === chatKey ? "" : (names[base] ?? "");
}

async function loadAll(): Promise<void> {
  let cursor = "";
  for (let page = 0; page < MAX_PAGES; page += 1) {
    const data = await getSessions({ limit: PAGE_SIZE, cursor });
    if (!isOk(data)) {
      throw new Error(String(data?.error ?? `HTTP ${data?.__http}`));
    }
    const rows = data.sessions ?? [];
    noteSessionNames(rows);
    cursor = data.next_cursor ?? "";
    if (!rows.length || !cursor) break;
  }
  loaded = true;
}

/** 确保全量会话名已加载；并发调用共用同一次读取，失败后允许重试 */
export function ensureSessionNames(): Promise<void> {
  if (loaded) return Promise.resolve();
  if (!pending) {
    pending = loadAll().finally(() => {
      pending = null;
    });
  }
  return pending;
}

/** 仅测试使用：清空缓存 */
export function resetSessionNames(): void {
  for (const key of Object.keys(names)) delete names[key];
  loaded = false;
  pending = null;
}
