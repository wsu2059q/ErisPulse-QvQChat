/** 消息上下文的纯文本导出：上下文注入、思考过程、工具调用与回复。 */

import type { Message, Round, ToolStep } from "./types";

export interface ContextCopyLabels {
  inject: string;
  think: string;
  tool: string;
  reply: string;
  failed: string;
  duplicate: string;
  chars: string;
  originLabel: (origin?: string | null) => string;
}

/** 本条消息除正文外是否还有可复制的上下文 */
export function hasMessageContext(message: Message): boolean {
  if (message.role !== "assistant") return false;
  const meta = message.meta ?? {};
  const rounds: Round[] = Array.isArray(message.rounds) ? message.rounds : [];
  return (
    (Array.isArray(meta.inject_parts) && meta.inject_parts.length > 0)
    || (Array.isArray(meta.inject) && meta.inject.length > 0)
    || rounds.some((round) => Boolean(round.think) || Boolean(round.tools?.length))
    || (Array.isArray(message.trace) && message.trace.length > 0)
  );
}

function injectLines(message: Message, labels: ContextCopyLabels): string[] {
  const meta = message.meta ?? {};
  const parts = Array.isArray(meta.inject_parts) ? (meta.inject_parts as Record<string, unknown>[]) : [];
  if (parts.length) {
    return parts.map((part) => {
      const kind = String(part.kind ?? "");
      const chars = Number(part.chars ?? 0) || 0;
      const preview = String(part.preview ?? "").trim();
      const head = `- ${kind}${chars ? ` · ${chars} ${labels.chars}` : ""}`;
      return preview ? `${head}\n${preview}` : head;
    });
  }
  return (Array.isArray(meta.inject) ? meta.inject : []).map((kind) => `- ${String(kind)}`);
}

function toolLines(steps: ToolStep[], labels: ContextCopyLabels): string[] {
  return steps.map((step) => {
    const name = step.tool || step.name || "-";
    const facts = [
      labels.originLabel(step.origin),
      step.owner || "",
      step.ms != null ? `${step.ms}ms` : "",
      step.duplicate ? labels.duplicate : "",
      step.error ? labels.failed : "",
    ].filter(Boolean);
    const head = `- ${name}${facts.length ? `（${facts.join(" · ")}）` : ""}`;
    return [head, step.arguments ? `  → ${step.arguments}` : "", step.output ? `  ← ${step.output}` : ""]
      .filter(Boolean)
      .join("\n");
  });
}

/** 把一条消息的上下文导出为分节纯文本 */
export function messageContextText(message: Message, labels: ContextCopyLabels): string {
  const blocks: string[] = [];
  const inject = injectLines(message, labels);
  if (inject.length) blocks.push(`## ${labels.inject} (${inject.length})\n${inject.join("\n")}`);

  const rounds: Round[] = Array.isArray(message.rounds) ? message.rounds : [];
  const thinks = rounds.map((round) => String(round.think ?? "").trim()).filter(Boolean);
  if (thinks.length) blocks.push(`## ${labels.think}\n${thinks.join("\n\n")}`);

  const steps = rounds.flatMap((round) => round.tools ?? []);
  const trace = steps.length ? steps : Array.isArray(message.trace) ? message.trace : [];
  if (trace.length) blocks.push(`## ${labels.tool} (${trace.length})\n${toolLines(trace, labels).join("\n")}`);

  const reply = String(message.content ?? "").trim();
  if (reply) blocks.push(`## ${labels.reply}\n${reply}`);
  return blocks.join("\n\n");
}
