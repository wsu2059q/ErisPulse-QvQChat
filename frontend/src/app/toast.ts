import { reactive } from "vue";

import { TOAST_MS } from "./constants";

export type ToastKind = "" | "ok" | "wr" | "er";

export interface Toast {
  id: number;
  text: string;
  kind: ToastKind;
}

export const toasts = reactive<Toast[]>([]);

let seq = 0;

/** 显示一条轻提示；ms 毫秒后消失 */
export function toast(text: unknown, kind: ToastKind = "", ms: number = TOAST_MS): void {
  const id = ++seq;
  toasts.push({ id, text: String(text ?? ""), kind });
  window.setTimeout(() => dismiss(id), ms);
}

export function dismiss(id: number): void {
  const index = toasts.findIndex((item) => item.id === id);
  if (index >= 0) toasts.splice(index, 1);
}
