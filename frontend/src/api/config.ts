import { api, type ApiResultOf } from "./client";

/** 配置项的控件类型 */
export type Widget =
  | "text"
  | "number"
  | "slider"
  | "switch"
  | "select"
  | "checks"
  | "json"
  | "list"
  | "lines"
  | "model_map";

export interface SelectOption {
  label: string;
  value: string;
}

export interface ConfigField {
  key: string;
  value: unknown;
  /** 后端给出的说明 */
  description: string;
  /** 后端的配置分组 */
  group: string;
  order: number;
  widget: Widget;
  options?: (string | SelectOption)[] | null;
  type: string;
  min?: number | null;
  max?: number | null;
  step?: number | null;
  placeholder?: string | null;
  secret: boolean;
  dangerous: boolean;
  /** model_map 控件里每一行对应的键 */
  items?: string[] | null;
  /** 候选值 */
  choices?: string[] | null;
}

export interface ConfigGroup {
  id: string;
  order: number;
}

export interface ConfigData {
  fields?: ConfigField[];
  groups?: ConfigGroup[];
}

export interface ConfigSetResult {
  ok: boolean;
  applied?: string[];
  /** 未通过校验的配置项键名到原因 */
  errors?: Record<string, string>;
}

/** secret 字段未修改时后端回显的掩码 */
export const SECRET_MASK = "******";

export interface PluginFieldMeta {
  type?: string;
  description?: string;
  required?: boolean;
  secret?: boolean;
  default?: unknown;
  widget?: string;
  group?: string;
  order?: number;
  placeholder?: string;
  options?: (string | SelectOption)[] | null;
  min?: number | null;
  max?: number | null;
  step?: number | null;
}

export interface PluginSchema {
  /** 键为字段名 */
  fields?: Record<string, PluginFieldMeta>;
  groups?: string[];
  /** 分组显示名，缺省用分组 id */
  group_labels?: Record<string, string>;
  meta?: { group_labels?: Record<string, string> };
}

export interface PluginModuleSettings {
  module: string;
  title: string;
  config_key: string;
  schema: PluginSchema;
  values: Record<string, unknown>;
}

export interface OnboardingModule {
  module: string;
  count: number;
  preview: string;
  injected: boolean;
}

export interface OnboardingData {
  modules?: OnboardingModule[];
  excluded?: string[];
}

const CONFIG_URL = "/api/qvq/config";

/** 提供 qvq_settings 服务的生态模块配置（ConfigClass schema） */
export function getPluginSettings(): Promise<ApiResultOf<{ modules?: PluginModuleSettings[] }>> {
  return api("/api/qvq/plugin_settings");
}

export function savePluginSettings(
  module: string,
  values: Record<string, unknown>,
): Promise<ApiResultOf<{ ok: boolean; applied?: string[]; errors?: Record<string, string> }>> {
  return api("/api/qvq/plugin_settings/save", "POST", { module, values });
}

export function getOnboarding(): Promise<ApiResultOf<OnboardingData>> {
  return api<OnboardingData>("/api/qvq/onboarding");
}

/** choices: 模块名 → 是否注入「使用建议」 */
export function setOnboarding(choices: Record<string, boolean>): Promise<ApiResultOf<{ ok: boolean; excluded: string[] }>> {
  return api("/api/qvq/onboarding", "POST", { choices });
}

export function getConfig(): Promise<ApiResultOf<ConfigData>> {
  return api<ConfigData>(CONFIG_URL);
}

/** 写入若干配置项；全部通过校验才生效 */
export function setConfig(values: Record<string, unknown>): Promise<ApiResultOf<ConfigSetResult>> {
  return api<ConfigSetResult>(CONFIG_URL, "POST", values);
}


/** 把界面文本翻译到指定语言；后端按内容摘要缓存，未变化的文本不会重复翻译 */
export function translateItems(
  lang: string,
  items: { id: string; text: string }[],
): Promise<ApiResultOf<{ enabled?: boolean; translations?: Record<string, string> }>> {
  return api("/api/qvq/translate", "POST", { lang, items });
}
