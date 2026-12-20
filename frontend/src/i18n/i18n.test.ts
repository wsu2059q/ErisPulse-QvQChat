import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import en from "./locales/en";
import ja from "./locales/ja";
import ru from "./locales/ru";
import zhCN from "./locales/zh-CN";
import zhTW from "./locales/zh-TW";

const LANGS: Record<string, Record<string, string>> = { "zh-CN": zhCN, "zh-TW": zhTW, en, ja, ru };
const here = dirname(fileURLToPath(import.meta.url));
const src = resolve(here, "../..");

function sourceFiles(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) out.push(...sourceFiles(path));
    else if (/\.(ts|vue)$/.test(name) && !name.endsWith(".test.ts")) out.push(path);
  }
  return out;
}

/** 源码里的字面量文案键：t("key")、$t("key")、t("key", …)，不含模板字符串拼出的动态键 */
function literalKeys(code: string): string[] {
  const keys = new Set<string>();
  for (const match of code.matchAll(/(?<![\w$])\$?t\(\s*["']([^"']+)["']/g)) {
    const key = match[1];
    if (key) keys.add(key);
  }
  for (const match of code.matchAll(/navKey:\s*["']([^"']+)["']/g)) {
    const key = match[1];
    if (key) keys.add(key);
  }
  for (const match of code.matchAll(/descKey:\s*["']([^"']+)["']/g)) {
    const key = match[1];
    if (key) keys.add(key);
  }
  return [...keys];
}

describe("i18n", () => {
  const base = Object.keys(zhCN).sort();

  it("五种语言的键集一致", () => {
    for (const [lang, dict] of Object.entries(LANGS)) {
      expect(Object.keys(dict).sort(), lang).toEqual(base);
    }
  });

  it("没有空文案", () => {
    for (const [lang, dict] of Object.entries(LANGS)) {
      for (const [key, value] of Object.entries(dict)) {
        expect(value.trim(), `${lang} ${key}`).not.toBe("");
      }
    }
  });

  it("源码里引用的文案键都已注册", () => {
    const missing: Record<string, string[]> = {};
    for (const file of sourceFiles(src)) {
      const rel = file.slice(src.length + 1).replace(/\\/g, "/");
      for (const key of literalKeys(readFileSync(file, "utf-8"))) {
        if (!(key in zhCN)) (missing[rel] ??= []).push(key);
      }
    }
    expect(missing).toEqual({});
  });
});
