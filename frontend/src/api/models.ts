import { api, type ApiResultOf } from "./client";

/** 思考强度档位；空串表示跟随全局与提供商 */
export type Effort = "" | "off" | "low" | "medium" | "high";

export const EFFORTS: Effort[] = ["", "off", "low", "medium", "high"];

/** 能力位的三态取值：自动表示未声明 */
export type TriState = "auto" | "yes" | "no";

export const CAPABILITIES = ["tool_call", "reasoning", "vision", "files", "video"] as const;
export type Capability = (typeof CAPABILITIES)[number];

export interface ModelCost {
  input?: number | null;
  output?: number | null;
}

/** 提供商下的一个模型配置 */
export interface PoolModel {
  id: string;
  enabled?: boolean;
  context_length?: number | null;
  max_output_tokens?: number | null;
  max_concurrency?: number;
  temperature?: number | null;
  reasoning_effort?: string;
  prefill_ok?: boolean | null;
  notes?: string;
  cost?: ModelCost;
  capabilities?: Record<string, boolean | null>;
  [key: string]: unknown;
}

export interface ProviderKey {
  id: string;
  label: string;
  api_key_masked: string;
  enabled: boolean;
  status: "ready" | "disabled" | "invalid" | "cooling";
  cooldown_left: number;
}

export interface Provider {
  id: string;
  name: string;
  base_url: string;
  /** 脱敏后的密钥；真实密钥不下发 */
  api_key_masked: string;
  api_keys?: ProviderKey[];
  enabled: boolean;
  reasoning_effort?: string;
  models: PoolModel[];
}

export interface ChainEntry {
  provider: string;
  name: string;
  base_url: string;
  model: PoolModel;
}

/** 模型池里的可用模型，id 形如 provider:model */
export interface PoolEntry {
  id: string;
  provider: string;
  provider_name: string;
  model: string;
  capabilities: Record<string, boolean | null>;
  context_length?: number | null;
}

export interface ProviderPreset {
  id: string;
  name: string;
  base_url: string;
  domain: string;
}

export interface ModelsData {
  providers?: Provider[];
  chain?: ChainEntry[];
  models?: PoolEntry[];
  presets?: ProviderPreset[];
  default?: string;
}

export interface Breaker {
  model: string;
  fails: number;
  cooldown_left: number;
}

export interface ProbeResult {
  ok: boolean;
  model?: string;
  max_concurrency?: number;
  levels?: Array<{
    concurrency: number;
    succeeded: number;
    failed: number;
    avg_ms: number;
  }>;
  error?: string;
}

export interface TestResult {
  ok: boolean;
  ms: number;
  reply?: string;
  error?: string;
  requested?: string;
  model?: string;
  transferred?: boolean;
  concurrency?: number;
  succeeded?: number;
  failed?: number;
  avg_ms?: number;
  max_ms?: number;
  models?: Record<string, number>;
  errors?: string[];
  results?: Array<{
    ok?: boolean;
    model?: string;
    transferred?: boolean;
    ms?: number;
    error?: string;
  }>;
}

const BASE = "/api/qvq";

export function getModels(): Promise<ApiResultOf<ModelsData>> {
  return api<ModelsData>(`${BASE}/models`);
}

/** 保存故障转移顺序；每一项为 provider 与 model id */
export function saveChain(
  chain: { provider: string; model: string }[],
): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/chain/save`, "POST", { chain });
}

/** 新建或更新提供商；api_key 留空时沿用已保存的密钥 */
export function saveProvider(
  provider: Record<string, unknown>,
): Promise<ApiResultOf<{ ok: boolean; provider?: Provider }>> {
  return api(`${BASE}/providers/save`, "POST", provider);
}

export function toggleProvider(id: string, enabled: boolean): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/providers/toggle`, "POST", { id, enabled });
}

export function deleteProvider(id: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/providers/delete`, "POST", { id });
}

/** 拉取提供商的 /models 列表；给出 id 且不带 api_key 时使用已保存的密钥 */
export function fetchRemoteModels(provider: {
  id?: string;
  base_url?: string;
  api_key?: string;
}): Promise<ApiResultOf<{ ok: boolean; models?: { id: string }[] }>> {
  return api(`${BASE}/providers/remote-models`, "POST", provider);
}

/** 按 models.dev 目录补全模型元数据 */
export function detectModel(
  model: string,
  provider: Record<string, unknown>,
): Promise<ApiResultOf<{ ok: boolean; meta: Record<string, unknown> }>> {
  return api(`${BASE}/models/detect`, "POST", { model, provider });
}

export function enrichModels(): Promise<ApiResultOf<{ ok: boolean; updated: number }>> {
  return api(`${BASE}/models/enrich`, "POST", {});
}

/** 发 ping 测连通性；concurrency>1 时并发多次并统计实际应答模型；响应可能超过默认超时 */
export function testModel(
  id: string,
  signal?: AbortSignal,
  concurrency = 1,
): Promise<ApiResultOf<TestResult>> {
  return api<TestResult>(
    `${BASE}/models/test`,
    "POST",
    { id, concurrency },
    { signal, timeoutMs: 60_000 },
  );
}

/** 新增模型前探测该模型的可用最大并发；返回结果用于自动转移阈值 */
export function probeModel(
  id: string,
  providerId: string,
): Promise<ApiResultOf<ProbeResult>> {
  return api<ProbeResult>(
    `${BASE}/models/probe`,
    "POST",
    { id, provider_id: providerId },
    { timeoutMs: 240_000 },
  );
}

export function getBreakers(): Promise<ApiResultOf<{ breakers?: Breaker[] }>> {
  return api(`${BASE}/breakers`);
}

/** 清除熔断状态；model 为空串时清除全部 */
export function resetBreaker(model: string): Promise<ApiResultOf<{ ok: boolean }>> {
  return api(`${BASE}/breakers/reset`, "POST", { model });
}
