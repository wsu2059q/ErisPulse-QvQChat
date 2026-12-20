import { api, type ApiResultOf } from "./client";

/** 人格的风格参数，取值自由文本 */
export interface PersonaStyle {
  emoji_density?: string;
  verbosity?: string;
  formality?: string;
}

export interface PersonaExample {
  user: string;
  assistant: string;
}

/** 人格记录；builtin 为内置人格，modified 表示内置人格已被自定义覆盖 */
export interface Persona {
  id: string;
  name: string;
  system: string;
  opening: string[];
  tools: string[] | null;
  owner_title: string;
  nickname: string;
  avatar: string;
  prefill: string;
  style: PersonaStyle;
  examples: PersonaExample[];
  banned_words: string[];
  catchphrases: string[];
  temperature: number | null;
  max_tokens: number | null;
  builtin?: boolean;
  modified?: boolean;
}

export interface PersonasData {
  personas?: Persona[];
  /** chat_key → persona id */
  bindings?: Record<string, string>;
}

export type SkillSource = "builtin" | "module" | "file" | "dashboard";

export interface Skill {
  name: string;
  description: string;
  body: string;
  source: SkillSource;
  enabled: boolean;
  path?: string;
}

export interface SkillDraft {
  name: string;
  description: string;
  body: string;
}

export interface ToolInfo {
  name: string;
  label: string;
  description: string;
  origin: string;
  origin_label: string;
  danger: boolean;
  access: string;
  parameters: Record<string, unknown>;
}

export interface ToolsData {
  tools?: ToolInfo[];
  /** 禁用名单，支持 eco_ / mcp_ / 插件名前缀通配 */
  disabled?: string[];
  risk?: string;
}

export interface McpServer {
  name: string;
  transport: "stdio" | "http" | string;
  url?: string;
  headers?: Record<string, string>;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
}

export interface McpClient {
  name: string;
  transport: string;
  status: string;
  tools: number;
  tool_names: string[];
}

export interface McpData {
  servers?: McpServer[];
  clients?: McpClient[];
}

const BASE = "/api/qvq";

// ---------- 人格 ----------

export function getPersonas(): Promise<ApiResultOf<PersonasData>> {
  return api<PersonasData>(`${BASE}/personas`);
}

/** 新建或更新人格；id 留空时由后端生成 */
export function savePersona(persona: Record<string, unknown>): Promise<ApiResultOf<{ ok: boolean; persona: Persona }>> {
  return api(`${BASE}/personas/save`, "POST", persona);
}

/** 删除人格；返回 undo 时可撤销 */
export function deletePersona(id: string): Promise<ApiResultOf<{ ok: boolean; undo?: string }>> {
  return api(`${BASE}/personas/delete`, "POST", { id });
}

/** 绑定 / 解绑人格；chat_key 支持会话键、"@账户" 与 "平台:*" 层级键 */
export function bindPersona(chatKey: string, persona: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/personas/bind`, "POST", { chat_key: chatKey, persona });
}

export function tryPersona(persona: string, text: string): Promise<ApiResultOf<{ ok: boolean; reply: string }>> {
  return api(`${BASE}/personas/try`, "POST", { persona, text });
}

// ---------- 技能 ----------

export function getSkills(): Promise<ApiResultOf<{ skills?: Skill[] }>> {
  return api(`${BASE}/skills`);
}

export function saveSkill(skill: SkillDraft): Promise<ApiResultOf<{ ok: boolean; skill: SkillDraft }>> {
  return api(`${BASE}/skills/save`, "POST", skill);
}

export function deleteSkill(name: string): Promise<ApiResultOf<{ ok: boolean; undo?: string }>> {
  return api(`${BASE}/skills/delete`, "POST", { name });
}

export function setSkillEnabled(name: string, enabled: boolean): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/skills/enabled`, "POST", { name, enabled });
}

export function exportSkills(): Promise<ApiResultOf<{ skills?: SkillDraft[] }>> {
  return api(`${BASE}/skills/export`);
}

/** AI 整理：合并近似技能/修描述/删陈旧，仅作用于面板来源的技能 */
export function organizeSkills(): Promise<ApiResultOf<{ ok: boolean; report: string; actions: number }>> {
  return api(`${BASE}/skills/organize`, "POST", {});
}

// ---------- 工具 ----------

export function getTools(): Promise<ApiResultOf<ToolsData>> {
  return api<ToolsData>(`${BASE}/tools`);
}

/** 重新扫描生态桥贡献的工具 */
export function refreshTools(): Promise<ApiResultOf<{ ok: boolean; info?: Record<string, unknown> }>> {
  return api(`${BASE}/tools/refresh`, "POST", {});
}

// ---------- MCP ----------

export function getMcp(): Promise<ApiResultOf<McpData>> {
  return api<McpData>(`${BASE}/mcp`);
}

/** 保存并立即连接；连接失败时 error 给出原因 */
export function saveMcpServer(server: Record<string, unknown>): Promise<
  ApiResultOf<{ ok: boolean; server?: McpServer; info?: Record<string, unknown>; error?: string | null }>
> {
  return api(`${BASE}/mcp/save`, "POST", server);
}

export function deleteMcpServer(name: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/mcp/delete`, "POST", { name });
}

export function connectMcpServer(name: string): Promise<ApiResultOf<{ ok: boolean; info?: Record<string, unknown> }>> {
  return api(`${BASE}/mcp/connect`, "POST", { name });
}

export function disconnectMcpServer(name: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/mcp/disconnect`, "POST", { name });
}
