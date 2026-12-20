/** 宿主（ErisPulse Dashboard）语言码到 QvQChat 语言码的映射（纯函数） */

import type { Lang } from "@/i18n";

export const HOST_LANG_KEY = "ep_lang";

export function mapHostLang(raw: string | null | undefined): Lang | null {
  const value = String(raw ?? "").trim().toLowerCase();
  if (!value) return null;
  if (value.startsWith("zh")) {
    return value.includes("tw") || value.includes("hk") || value.includes("hant") ? "zh-TW" : "zh-CN";
  }
  if (value.startsWith("ja")) return "ja";
  if (value.startsWith("ru")) return "ru";
  if (value.startsWith("en")) return "en";
  return null;
}
