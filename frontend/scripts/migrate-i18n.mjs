// 把 QvQChat/dashboard/templates/web/i18n.js 的词典转为 src/i18n/locales/<语言>.ts。
// 用法：node scripts/migrate-i18n.mjs
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const legacy = resolve(here, "../../QvQChat/dashboard/templates/web/i18n.js");
const outDir = resolve(here, "../src/i18n/locales");
if (!existsSync(legacy)) {
  console.error(`未找到旧词典：${legacy}`);
  process.exit(1);
}

const source = readFileSync(legacy, "utf-8");
const i18n = new Function(`${source}\nreturn I18N;`)();
const langs = Object.keys(i18n);
const ident = /^[A-Za-z_$][\w$]*$/;

for (const lang of langs) {
  const dict = i18n[lang];
  const keys = Object.keys(dict).sort();
  const lines = keys.map((key) => `    ${ident.test(key) ? key : JSON.stringify(key)}: ${JSON.stringify(dict[key])},`);
  const body = [
    "// 各语言文件的键集一致",
    "const messages: Record<string, string> = {",
    ...lines,
    "};",
    "",
    "export default messages;",
    "",
  ].join("\n");
  writeFileSync(resolve(outDir, `${lang}.ts`), body);
  console.log(`${lang}: ${keys.length} 条`);
}

const missing = langs.map((lang) => [lang, Object.keys(i18n["zh-CN"]).filter((k) => !(k in i18n[lang]))]).filter(([, m]) => m.length);
for (const [lang, keys] of missing) console.warn(`${lang} 缺少 zh-CN 的 ${keys.length} 条：${keys.slice(0, 12).join(", ")}${keys.length > 12 ? " …" : ""}`);
