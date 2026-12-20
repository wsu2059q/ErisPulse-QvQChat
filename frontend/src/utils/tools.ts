import { t } from "@/i18n";

const ORIGIN_KEYS: Record<string, string> = {
  builtin: "tool_origin_builtin",
  eco: "tool_origin_eco",
  mcp: "tool_origin_mcp",
  ext: "tool_origin_ext",
  module: "tool_origin_module",
};

/** 工具来源分类的界面文案；未知来源原样返回 */
export function toolOriginLabel(origin?: string | null): string {
  const key = String(origin ?? "").trim().toLowerCase();
  if (!key) return "";
  const messageKey = ORIGIN_KEYS[key];
  return messageKey ? t(messageKey) : String(origin);
}

/** 工具注入原因标签：未知原因回退原文 */
export function toolInjectReasonLabel(reason?: string | null): string {
  const raw = String(reason ?? "").trim();
  if (!raw) return "";
  return t(`run_inject_reason_${raw.replaceAll("-", "_")}`, undefined, raw);
}
