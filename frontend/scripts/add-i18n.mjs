// 向五种语言的词典追加文案：node scripts/add-i18n.mjs <json 文件>
// json 文件形如 { "键": { "zh-CN": "...", "zh-TW": "...", "en": "...", "ja": "...", "ru": "..." } }；已存在的键报错。
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const dir = resolve(here, "../src/i18n/locales");
const langs = ["zh-CN", "zh-TW", "en", "ja", "ru"];
const file = process.argv[2];
if (!file || !existsSync(file)) {
  console.error("用法：node scripts/add-i18n.mjs <json 文件>");
  process.exit(1);
}
const entries = JSON.parse(readFileSync(file, "utf-8"));
for (const [key, values] of Object.entries(entries)) {
  for (const lang of langs) {
    if (typeof values[lang] !== "string") throw new Error(`${key} 缺少 ${lang}`);
    const path = resolve(dir, `${lang}.ts`);
    const text = readFileSync(path, "utf-8");
    if (text.includes(`\n    ${JSON.stringify(key)}: `) || text.includes(`\n    ${key}: `)) throw new Error(`${lang} 已存在键 ${key}`);
  }
}
for (const lang of langs) {
  const path = resolve(dir, `${lang}.ts`);
  const text = readFileSync(path, "utf-8");
  const lines = Object.entries(entries).map(([key, values]) => `    ${JSON.stringify(key)}: ${JSON.stringify(values[lang])},`);
  writeFileSync(path, text.replace(/\n};\n\nexport default messages;\n$/, `\n${lines.join("\n")}\n};\n\nexport default messages;\n`));
}
console.log(`已追加 ${Object.keys(entries).length} 条文案 × ${langs.length} 种语言`);
