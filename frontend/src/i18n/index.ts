import { computed, reactive } from "vue";

import en from "./locales/en";
import ja from "./locales/ja";
import ru from "./locales/ru";
import zhCN from "./locales/zh-CN";
import zhTW from "./locales/zh-TW";

export type Lang = "zh-CN" | "zh-TW" | "en" | "ja" | "ru";

export const LANGS: ReadonlyArray<{ id: Lang; label: string }> = [
  { id: "zh-CN", label: "简体中文" },
  { id: "zh-TW", label: "繁體中文" },
  { id: "en", label: "English" },
  { id: "ja", label: "日本語" },
  { id: "ru", label: "Русский" },
];

const MESSAGES: Record<Lang, Record<string, string>> = { "zh-CN": zhCN, "zh-TW": zhTW, en, ja, ru };
const STORAGE_KEY = "qvq_lang";

function readStored(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStored(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    return;
  }
}

function isLang(value: string | null): value is Lang {
  return value !== null && Object.hasOwn(MESSAGES, value);
}

function detectLang(): Lang {
  const stored = readStored(STORAGE_KEY);
  if (isLang(stored)) return stored;
  const nav = (navigator.language || "zh-CN").toLowerCase();
  if (nav.startsWith("zh")) return nav.includes("tw") || nav.includes("hk") ? "zh-TW" : "zh-CN";
  for (const { id } of LANGS) {
    if (id !== "zh-CN" && id !== "zh-TW" && nav.startsWith(id)) return id;
  }
  return "zh-CN";
}

const state = reactive({ lang: detectLang() });

/** 当前语言的文案。键缺失时依次取 zh-CN、en、fallback，都没有时返回键名 */
export function t(key: string, vars?: Record<string, string | number>, fallback = ""): string {
  const text = MESSAGES[state.lang][key] ?? MESSAGES["zh-CN"][key] ?? MESSAGES.en[key] ?? fallback;
  if (!text) return key;
  if (!vars) return text;
  return text.replace(/\{(\w+)\}/g, (match, name: string) => (Object.hasOwn(vars, name) ? String(vars[name]) : match));
}

export function setLang(lang: Lang): void {
  state.lang = lang;
  document.documentElement.lang = lang;
  writeStored(STORAGE_KEY, lang);
}

export const lang = computed(() => state.lang);
