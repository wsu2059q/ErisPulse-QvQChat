import { reactive } from "vue";

export interface ConfirmState {
  open: boolean;
  title: string;
  text: string;
  confirmText: string;
  danger: boolean;
}

export const confirmState = reactive<ConfirmState>({
  open: false,
  title: "",
  text: "",
  confirmText: "",
  danger: true,
});

let resolver: ((ok: boolean) => void) | null = null;

/** 打开确认框，等待用户选择后返回结果 */
export function confirm(
  text: string,
  options: { title?: string; confirmText?: string; danger?: boolean } = {},
): Promise<boolean> {
  resolver?.(false);
  confirmState.open = true;
  confirmState.title = options.title ?? "";
  confirmState.text = text;
  confirmState.confirmText = options.confirmText ?? "";
  confirmState.danger = options.danger ?? true;
  return new Promise((resolve) => {
    resolver = resolve;
  });
}

/** 了结当前确认框 */
export function settleConfirm(ok: boolean): void {
  confirmState.open = false;
  const finish = resolver;
  resolver = null;
  finish?.(ok);
}
