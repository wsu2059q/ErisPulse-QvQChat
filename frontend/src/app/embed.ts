/** 内嵌于 ErisPulse Dashboard 时的宿主同步：语言、壳层标记与布局 */

import { lang, setLang } from "@/i18n";

import { HOST_LANG_KEY, mapHostLang } from "./hostLang";
import { embedded } from "./theme";

export { HOST_LANG_KEY, mapHostLang };

const HOST_LANG_SYNC_MS = 2000;

export function hostLang(): ReturnType<typeof mapHostLang> {
  if (!embedded) return null;
  try {
    return mapHostLang(localStorage.getItem(HOST_LANG_KEY));
  } catch {
    return null;
  }
}

/** 宿主切换语言后同步本页语言（不改写宿主存储） */
export function syncHostLanguage(): void {
  const target = hostLang();
  if (!target || target === lang.value) return;
  setLang(target);
}

/** 启动内嵌宿主同步；独立打开时不生效 */
export function initEmbed(): void {
  if (!embedded) return;
  syncHostLanguage();
  window.addEventListener("storage", (event) => {
    if (event.key === HOST_LANG_KEY) syncHostLanguage();
  });
  window.setInterval(syncHostLanguage, HOST_LANG_SYNC_MS);
}
