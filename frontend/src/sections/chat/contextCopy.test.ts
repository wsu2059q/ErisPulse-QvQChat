import { describe, expect, it } from "vitest";

import { hasMessageContext, messageContextText, type ContextCopyLabels } from "./contextCopy";
import type { Message } from "./types";

const labels: ContextCopyLabels = {
  inject: "上下文注入",
  think: "思考过程",
  tool: "工具调用",
  reply: "回复",
  failed: "失败",
  duplicate: "已去重",
  chars: "字符",
  originLabel: (origin) => (origin === "builtin" ? "内置" : String(origin ?? "")),
};

function message(overrides: Partial<Message>): Message {
  return { role: "assistant", content: "阈值改好了。", ...overrides };
}

describe("messageContextText", () => {
  it("exports inject, thinking, tool calls and the reply in display order", () => {
    const text = messageContextText(
      message({
        meta: { inject_parts: [{ kind: "persona", chars: 1204, preview: "你是小樱" }, { kind: "scene" }] },
        rounds: [
          {
            think: "先确认键名。",
            tools: [
              {
                tool: "a2ui",
                origin: "builtin",
                owner: "qvq.tools.a2ui",
                ms: 9,
                error: true,
                arguments: '{"components": []}',
                output: "ValueError: bad node",
              },
              { tool: "manage_config", origin: "builtin", ms: 6, arguments: '{"key": "x"}' },
            ],
          },
          { think: "换个结构再试。", tools: [{ tool: "a2ui", origin: "builtin", ms: 5, duplicate: true, output: "ok" }] },
        ],
      }),
      labels,
    );
    const [inject, think, tool, reply] = text.split(/\n\n(?=## )/);
    expect(inject).toBe("## 上下文注入 (2)\n- persona · 1204 字符\n你是小樱\n- scene");
    expect(think).toBe("## 思考过程\n先确认键名。\n\n换个结构再试。");
    expect(tool).toBe(
      [
        "## 工具调用 (3)",
        "- a2ui（内置 · qvq.tools.a2ui · 9ms · 失败）",
        '  → {"components": []}',
        "  ← ValueError: bad node",
        "- manage_config（内置 · 6ms）",
        '  → {"key": "x"}',
        "- a2ui（内置 · 5ms · 已去重）",
        "  ← ok",
      ].join("\n"),
    );
    expect(reply).toBe("## 回复\n阈值改好了。");
  });

  it("falls back to inject kinds and the legacy trace field", () => {
    const text = messageContextText(
      message({ meta: { inject: ["memory", "knowledge"] }, trace: [{ name: "web_search", output: "3 results" }] }),
      labels,
    );
    expect(text).toContain("## 上下文注入 (2)\n- memory\n- knowledge");
    expect(text).toContain("## 工具调用 (1)\n- web_search\n  ← 3 results");
  });

  it("returns only the reply section when nothing else exists", () => {
    expect(messageContextText(message({}), labels)).toBe("## 回复\n阈值改好了。");
  });
});

describe("hasMessageContext", () => {
  it("is false for plain replies and non-assistant messages", () => {
    expect(hasMessageContext(message({}))).toBe(false);
    expect(hasMessageContext({ role: "user", content: "hi", rounds: [{ think: "x" }] })).toBe(false);
  });

  it("is true when inject, thinking, tools or a trace are present", () => {
    expect(hasMessageContext(message({ meta: { inject: ["persona"] } }))).toBe(true);
    expect(hasMessageContext(message({ rounds: [{ think: "x" }] }))).toBe(true);
    expect(hasMessageContext(message({ rounds: [{ tools: [{ tool: "a2ui" }] }] }))).toBe(true);
    expect(hasMessageContext(message({ trace: [{ tool: "a2ui" }] }))).toBe(true);
  });
});
