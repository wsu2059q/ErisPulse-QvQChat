import { reactive } from "vue";

import { SECTIONS } from "./sections";

export type SectionId = (typeof SECTIONS)[number]["id"];

export interface Route {
  /** 地址栏 # 之后的路径 */
  path: string;
  section: SectionId;
  /** 分区内的页面 id；空串表示分区的第一个页面 */
  page: string;
  /** 页面参数，例如会话键 */
  param: string;
}

export const DEFAULT_SECTION: SectionId = "chat";

function isSection(value: string): value is SectionId {
  return SECTIONS.some((section) => section.id === value);
}

/** 解析 # 之后的路径 */
export function parsePath(raw: string): Route {
  const path = String(raw ?? "").replace(/^#\/?/, "");
  const [section = "", second = "", ...rest] = path.split("/");
  if (!isSection(section)) return { path: DEFAULT_SECTION, section: DEFAULT_SECTION, page: "", param: "" };
  if (section === "chat") {
    return { path, section, page: "", param: [second, ...rest].filter(Boolean).join("/") };
  }
  return {
    path: [section, second, ...rest].filter(Boolean).join("/"),
    section,
    page: second,
    param: rest.join("/"),
  };
}

/** 会话键放进路径的编码 */
export function encodeKey(key: string): string {
  return encodeURIComponent(key);
}

export function chatPath(key?: string | null): string {
  return key ? `/chat/${encodeKey(key)}` : "/chat";
}

export function pagePath(section: SectionId, page = ""): string {
  return page ? `/${section}/${page}` : `/${section}`;
}

const state = reactive<Route>({ path: DEFAULT_SECTION, section: DEFAULT_SECTION, page: "", param: "" });

function apply(): void {
  Object.assign(state, parsePath(location.hash));
}

/** 开始监听地址栏变化并同步一次 */
export function startRouter(): void {
  window.addEventListener("hashchange", apply);
  apply();
}

/** 跳转到路径；replace 为 true 时不留下历史记录 */
export function navigate(path: string, replace = false): void {
  const target = `#${path.startsWith("/") ? path : `/${path}`}`;
  if (replace) window.history.replaceState(null, "", target);
  else window.location.hash = target;
  apply();
}

/** 当前路由 */
export function useRoute(): Route {
  return state;
}
