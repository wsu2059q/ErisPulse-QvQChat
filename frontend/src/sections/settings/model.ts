import { isOk } from "@/api/client";
import { reactive } from "vue";

import { swr } from "@/api/client";
import { type ConfigField } from "@/api/config";
import { RULE_TITLE_MAX_CHARS } from "@/app/constants";
import { toast } from "@/app/toast";

const CONFIG_URL = "/api/qvq/config";
const CONFIG_CACHE_KEY = "config";

/** 标题在说明中的截断位置：取前 20 字内最早出现的分隔符 */
const TITLE_CUT = /[:：。；;，,（(]/;

/** 配置项定义：设置页与各页面的相关设置抽屉共用同一份 */
export const configState = reactive<{ fields: ConfigField[]; loading: boolean }>({
  fields: [],
  loading: false,
});

let pending: Promise<ConfigField[]> | null = null;

/** 加载配置项定义：先用缓存，请求完成后覆盖；进行中的请求共用 */
export function loadConfig(): Promise<ConfigField[]> {
  if (pending) return pending;
  configState.loading = true;
  pending = swr(CONFIG_CACHE_KEY, CONFIG_URL, (data) => {
    if (Array.isArray(data.fields)) configState.fields = data.fields;
  }).then(
    (data) => {
      pending = null;
      configState.loading = false;
      if (!isOk(data)) toast(String(data.error ?? `HTTP ${data.__http}`), "er");
      return configState.fields;
    },
    () => {
      pending = null;
      configState.loading = false;
      return configState.fields;
    },
  );
  return pending;
}

/** 保存成功后把新取值写回缓存；secret 字段回到掩码 */
export function applySaved(values: Record<string, unknown>): void {
  for (const field of configState.fields) {
    if (!(field.key in values) || field.secret) continue;
    field.value = values[field.key];
  }
}

/** 取若干后端分组下的配置项，按 order 再按键名排序 */
export function fieldsOf(groups: string[]): ConfigField[] {
  const wanted = new Set(groups);
  return configState.fields
    .filter((field) => wanted.has(field.group))
    .sort((a, b) => a.order - b.order || a.key.localeCompare(b.key));
}

/** 标题：说明在前 RULE_TITLE_MAX_CHARS 个字内最早出现的分隔符之前的部分 */
export function titleOf(field: ConfigField): string {
  const raw = field.description.trim();
  if (!raw) return field.key;
  const at = raw.search(TITLE_CUT);
  if (at > 0 && at <= RULE_TITLE_MAX_CHARS) return raw.slice(0, at).trim();
  return raw.length <= RULE_TITLE_MAX_CHARS ? raw : `${raw.slice(0, RULE_TITLE_MAX_CHARS)}…`;
}

/** 说明去掉标题后的剩余部分 */
export function descOf(field: ConfigField): string {
  const raw = field.description.trim();
  const title = titleOf(field);
  if (title === raw) return "";
  const at = raw.indexOf(title);
  return at < 0 ? raw : raw.slice(at + title.length).replace(/^[，,。；;：:（(\s]+/, "");
}

/** 把剩余说明拆成首句提示与其后的补充说明 */
export function splitHint(text: string): { hint: string; detail: string } {
  const at = text.indexOf("。");
  if (at < 0 || at === text.length - 1) return { hint: text, detail: "" };
  return { hint: text.slice(0, at + 1), detail: text.slice(at + 1).trim() };
}
