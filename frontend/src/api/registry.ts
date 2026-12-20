import { api, type ApiResultOf } from "./client";

/** 扩展在注册表中的状态 */
export type ExtensionState =
  | "registered"
  | "waiting_dependencies"
  | "pending_approval"
  | "active"
  | "failed"
  | "disabled";

/** 扩展来源：内置、进程内、ErisPulse 模块 */
export type ExtensionKind = "builtin" | "process" | "module";

export interface ExtensionStatus {
  id: string;
  name: string;
  version: string;
  api_version: number;
  description: string;
  author?: string;
  homepage?: string;
  /** 清单声明的权限名 */
  permissions: string[];
  /** 清单声明依赖的模块名 */
  requires_modules?: string[];
  first_party: boolean;
  state: ExtensionState;
  kind: ExtensionKind;
  /** 承载该扩展的模块名，非模块来源为空串 */
  module: string;
  /** 实际授予的权限名 */
  granted: string[];
  /** 被拒绝的权限名 */
  denied: string[];
  /** 状态说明：等待依赖时为缺失的模块名，等待审批时为触发审批的权限名 */
  detail: string;
  error: string;
  failures: number;
  /** 各类贡献的数量 */
  counts: Record<string, number>;
  /** 被扣留的工具名到原因 */
  withheld_tools: Record<string, string>;
  /** 因权限未授予而未登记的贡献类别到数量 */
  dropped: Record<string, number>;
  activated_at: number;
  /** 在工具目录中的工具数，含被扣留的；仅总览接口下发 */
  tools?: number;
}

export interface RegistryPolicy {
  approval: "installed" | "approved";
  approved: string[];
  /** 扩展 id 到被拒绝的权限名列表 */
  denied: Record<string, string[]>;
  disabled: string[];
}

export interface RegistryData {
  extensions?: ExtensionStatus[];
  api_major?: number;
  policy?: RegistryPolicy;
}

export interface PermissionState {
  name: string;
  granted: boolean;
}

export interface RegistryTool {
  name: string;
  description: string;
  parameters: Record<string, unknown>;
  module: string;
  service: string;
  access: string;
  permissions: string[];
  withheld: string;
}

/** 一条贡献的通用形状：各类贡献的字段不完全相同 */
export type Contribution = Record<string, unknown>;

export interface Contributions {
  hooks?: Contribution[];
  prompts?: Contribution[];
  skills?: Contribution[];
  knowledge?: Contribution[];
  memories?: Contribution[];
  personas?: Contribution[];
  media?: Contribution[];
  providers?: Contribution[];
  panel?: Contribution;
  rejected?: string[];
}

export interface ExtensionDetail {
  extension: ExtensionStatus;
  permissions?: PermissionState[];
  tools?: RegistryTool[];
  contributions?: Contributions;
}

export interface RegistryChange {
  ok: boolean;
  state?: ExtensionState;
  /** 状态发生变化的扩展 id 到新状态名 */
  changes?: Record<string, string>;
}

const BASE = "/api/qvq/registry";

export function getRegistry(): Promise<ApiResultOf<RegistryData>> {
  return api<RegistryData>(BASE);
}

export function getExtension(id: string): Promise<ApiResultOf<ExtensionDetail>> {
  return api<ExtensionDetail>(`${BASE}/detail?id=${encodeURIComponent(id)}`);
}

export function approveExtension(id: string): Promise<ApiResultOf<RegistryChange>> {
  return api<RegistryChange>(`${BASE}/approve`, "POST", { id });
}

export function enableExtension(id: string): Promise<ApiResultOf<RegistryChange>> {
  return api<RegistryChange>(`${BASE}/enable`, "POST", { id });
}

export function disableExtension(id: string): Promise<ApiResultOf<RegistryChange>> {
  return api<RegistryChange>(`${BASE}/disable`, "POST", { id });
}
