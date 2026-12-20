/**
 * 请求 /QvQChat 下的接口。
 * 返回值附带 __http（状态码）；超时返回 {__http: 0, __timeout: true}；状态码 401 时调用已注册的回调。
 */

import { AUTH_PROBE_TIMEOUT_MS } from "@/app/constants";

export const API_BASE = "/QvQChat";
export const API_TIMEOUT_MS = 25_000;

export type ApiResult = Record<string, any> & { __http?: number; __timeout?: boolean; __aborted?: boolean };

/** 接口返回的对象：T 描述业务字段，另附 __http（状态码）、__timeout 与后端的 error */
export type ApiResultOf<T> = T & ApiResult;

export function isOk<T extends { __http?: number }>(value: T | null | undefined): value is T & { __http: number } {
  return Boolean(value && value.__http !== undefined && value.__http >= 200 && value.__http < 300);
}

let activeToken = "";
const urlToken = new URLSearchParams(location.search).get("token") || "";

function readStored(key: string): string {
  try {
    return localStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
}

export function getToken(): string {
  if (activeToken) return activeToken;
  return readStored("__ep_tk__") || urlToken || readStored("qvq_token");
}

export function setToken(token: string): void {
  activeToken = token;
}

/** 鉴权请求头；没有令牌时为空对象 */
export function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

/** 请求接口；T 为响应的业务字段类型 */
export async function api<T = unknown>(
  path: string,
  method = "GET",
  body?: unknown,
  options: { signal?: AbortSignal; timeoutMs?: number } = {},
): Promise<ApiResultOf<T>> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), options.timeoutMs ?? API_TIMEOUT_MS);
  const onAbort = (): void => ctrl.abort();
  if (options.signal) {
    if (options.signal.aborted) ctrl.abort();
    else options.signal.addEventListener("abort", onAbort, { once: true });
  }
  const headers: Record<string, string> = { "Content-Type": "application/json", ...authHeaders() };
  try {
    const resp = await fetch(API_BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: ctrl.signal,
    });
    const data = await resp.json().catch(() => ({}));
    const result: ApiResult = data && typeof data === "object" ? data : {};
    result.__http = resp.status;
    if (resp.status === 401) onUnauthorized?.();
    return result as ApiResultOf<T>;
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      return {
        __http: 0,
        __timeout: true,
        __aborted: Boolean(options.signal?.aborted),
      } as ApiResultOf<T>;
    }
    throw err;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", onAbort);
  }
}

let onUnauthorized: (() => void) | undefined;

/** 注册状态码 401 时的回调 */
export function setUnauthorizedHandler(handler: (() => void) | undefined): void {
  onUnauthorized = handler;
}

export function apiBlob(path: string, init?: RequestInit): Promise<Response> {
  return fetch(API_BASE + path, { ...init, headers: { ...authHeaders(), ...(init?.headers ?? {}) } });
}

export async function authWith(token: string): Promise<boolean> {
  try {
    const resp = await fetch(`${API_BASE}/api/qvq/auth`, {
      headers: { Authorization: `Bearer ${token}` },
      signal: AbortSignal.timeout(AUTH_PROBE_TIMEOUT_MS),
    });
    return resp.status === 200;
  } catch {
    return false;
  }
}

export function stripUrlToken(): void {
  if (!window.history?.replaceState) return;
  try {
    const clean = window.location.search
      .replace(/([?&])token=[^&]*&?/i, "$1")
      .replace(/[?&]$/, "");
    window.history.replaceState(null, "", window.location.pathname + clean + window.location.hash);
  } catch {
    return;
  }
}

/** 依次验证宿主令牌、地址栏令牌、自有令牌，返回第一个通过验证的；都没有通过时返回空串 */
export async function resolveToken(): Promise<string> {
  const candidates: string[] = [];
  const host = readStored("__ep_tk__");
  if (host) candidates.push(host);
  if (urlToken) candidates.push(urlToken);
  const own = readStored("qvq_token");
  if (own) candidates.push(own);
  const unique = [...new Set(candidates)];
  const valid = await Promise.all(unique.map(authWith));
  for (const [index, token] of unique.entries()) {
    if (valid[index]) {
      try {
        localStorage.setItem("qvq_token", token);
      } catch {
        // localStorage 不可写时令牌仅在本次会话内有效
      }
      stripUrlToken();
      return token;
    }
  }
  return "";
}

/** 清除自有令牌 */
export function forgetToken(): void {
  activeToken = "";
  try {
    localStorage.removeItem("qvq_token");
  } catch {
    return;
  }
}

const pageCache = new Map<string, ApiResult>();

/**
 * 请求接口。缓存命中时先用缓存调用 apply(data, true)，请求完成后再用返回值调用 apply(data, false)；
 * 状态码小于 400 时写入缓存。
 */
export async function swr(key: string, url: string, apply: (data: ApiResult, fromCache: boolean) => void): Promise<ApiResult> {
  const cached = pageCache.get(key);
  if (cached) apply(cached, true);
  const data = await api(url);
  if (isOk(data)) {
    pageCache.set(key, data);
    apply(data, false);
  } else if (!cached) {
    apply(data, false);
  }
  return data;
}

export function clearPageCache(prefix = ""): void {
  for (const key of [...pageCache.keys()]) {
    if (key.startsWith(prefix)) pageCache.delete(key);
  }
}
