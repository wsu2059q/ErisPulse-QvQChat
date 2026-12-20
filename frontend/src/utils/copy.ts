/** 把文本写入剪贴板并回调是否成功；非安全上下文下降级为 execCommand */
export function copyText(text: unknown, done?: (ok: boolean) => void): void {
  const value = String(text ?? "");
  const fallback = () => done?.(copyByExec(value));
  if (navigator.clipboard?.writeText && window.isSecureContext) {
    navigator.clipboard.writeText(value).then(
      () => done?.(true),
      () => fallback(),
    );
    return;
  }
  fallback();
}

function copyByExec(value: string): boolean {
  try {
    const area = document.createElement("textarea");
    area.value = value;
    area.setAttribute("readonly", "");
    area.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0";
    document.body.appendChild(area);
    area.select();
    area.setSelectionRange(0, value.length);
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  } catch {
    return false;
  }
}
