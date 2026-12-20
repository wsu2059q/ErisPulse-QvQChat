function pad(n: number): string {
  return (n < 10 ? "0" : "") + n;
}

function sameDay(a: Date, b: Date): boolean {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}

function clock(d: Date): string {
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function monthDay(d: Date): string {
  return `${d.getMonth() + 1}-${pad(d.getDate())}`;
}

/** 时间戳（秒）转 HH:MM；ts 为假值时返回空串 */
export function fmtClock(ts: number | null | undefined): string {
  if (!ts) return "";
  return clock(new Date(ts * 1000));
}

/** 时间戳（秒）转 M-D HH:MM；ts 为假值时返回空串 */
export function fmtTs(ts: number | null | undefined): string {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return `${monthDay(d)} ${clock(d)}`;
}

/** 时间戳（秒）转 YYYY-MM-DD HH:MM */
export function fmtDateTime(ts: number | null | undefined): string {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${clock(d)}`;
}

/** 距 ts（秒）的相对时间：90 秒内 ts_just_now，1 小时内 ts_min_ago，其余为 M-D HH:MM */
export function fmtRel(ts: number | null | undefined, t: (key: string, vars?: Record<string, string | number>) => string): string {
  if (!ts) return "";
  const diff = Date.now() / 1000 - ts;
  if (diff < 90) return t("ts_just_now");
  if (diff < 3600) return t("ts_min_ago", { n: Math.floor(diff / 60) });
  return fmtTs(ts);
}

/** 消息分组用的时间：当天为 HH:MM，昨天为 ts_yesterday 加 HH:MM，更早为 M-D HH:MM */
export function fmtRelTs(
  ts: number | null | undefined,
  t: (key: string, vars?: Record<string, string | number>) => string,
): string {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  const now = new Date();
  if (sameDay(d, now)) return clock(d);
  const yesterday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
  if (sameDay(d, yesterday)) return `${t("ts_yesterday")} ${clock(d)}`;
  return `${monthDay(d)} ${clock(d)}`;
}

/** 时长：不足一分钟按秒（至少 1 秒），不足一小时按分钟，其余按小时 */
export function fmtDuration(
  secs: number | null | undefined,
  t: (key: string, vars?: Record<string, string | number>) => string,
): string {
  if (secs == null || !Number.isFinite(secs)) return "";
  const total = Math.max(0, secs);
  if (total < 60) return t("dur_sec", { n: Math.max(1, Math.round(total)) });
  if (total < 3600) return t("dur_min", { n: Math.round(total / 60) });
  return t("dur_hour", { n: Math.round(total / 3600) });
}

/** 千分位数字 */
export function fmtNum(n: number | null | undefined): string {
  return (Number(n) || 0).toLocaleString();
}

/** 美元金额，两位小数 */
export function fmtCost(n: number | null | undefined): string {
  return `$${(Number(n) || 0).toFixed(2)}`;
}

/** token 数量：万以内原值，百万以内以 k 计，其余以 M 计 */
export function fmtTokens(n: number | null | undefined): string {
  const value = Number(n) || 0;
  if (value < 10000) return String(value);
  if (value < 1e6) return `${(value / 1e3).toFixed(value < 1e5 ? 1 : 0)}k`;
  return `${(value / 1e6).toFixed(2)}M`;
}

/** 字节数转 B / KB / MB / GB */
export function fmtSize(n: number | null | undefined): string {
  const value = Number(n) || 0;
  if (value >= 1024 ** 3) return `${(value / 1024 ** 3).toFixed(2)} GB`;
  if (value >= 1024 ** 2) return `${(value / 1024 ** 2).toFixed(1)} MB`;
  if (value >= 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${value} B`;
}

/** 毫秒时长：1 秒内为 Nms，其余保留一位小数并带 s */
export function fmtMs(ms: number | null | undefined): string {
  const value = Number(ms) || 0;
  if (value < 1000) return `${Math.round(value)}ms`;
  if (value < 60000) return `${(value / 1000).toFixed(1)}s`;
  return `${Math.floor(value / 60000)}m${Math.round((value % 60000) / 1000)}s`;
}

/** 0 到 1 之间的比例转百分比字符串；无上限（limit 为 0）时返回空串 */
export function fmtPct(used: number, limit: number): string {
  if (!limit) return "";
  return `${Math.floor((used / limit) * 100)}%`;
}

/** 百分比，保留一位小数 */
export function fmtRatio(ratio: number | null | undefined): string {
  return `${((Number(ratio) || 0) * 100).toFixed(1)}%`;
}

/** 内置定时任务 id 转文案 */
export function taskLabel(
  task: { id?: string; name?: string } | null | undefined,
  t: (key: string) => string,
): string {
  const id = String((task && (task.id || task.name)) || "");
  if (id.startsWith("qvq:profile_consolidate")) return t("task_profile");
  if (id.startsWith("qvq:storage_maintain")) return t("task_maintain");
  return (task && (task.name || task.id)) || id;
}
