import { expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { setLang, t } from "@/i18n";
import RunFlow from "@/sections/ops/RunFlow.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

it("shows input, compaction, context, tool/model calls and delivery on a node canvas", async () => {
  setLang("en");
  const run = {
    id: "r1", root_id: "r1", parent_id: "", cause_id: "", chat_key: "p:group:1", origin: "chat", state: "succeeded",
    text_head: "summarize release notes", created_at: 1, started_at: 1, finished_at: 3, duration: 2, total_tokens: 300,
    model: "p:m", delivery: "sent",
    context: { parts: [{ kind: "persona", tokens: 20 }, { kind: "memory", tokens: 10 }], history_tokens: 50, user_tokens: 10, context_length: 8192, packed_budget: 6000, dropped: {}, overflow_turns: 0, sources: [], memories: [] },
  };
  const events = [
    { seq: 1, ts: 1, type: "run.note", run_id: "r1", data: { kind: "compaction", actions: ["summarize:-6"], reason: "auto" } },
    { seq: 2, ts: 1.1, type: "run.tool", run_id: "r1", data: { phase: "start", span_id: "t1", name: "eco_search", origin: "eco", owner: "qvq.eco", arguments: "{\"q\":\"release\"}" } },
    { seq: 3, ts: 1.4, type: "run.tool", run_id: "r1", data: { phase: "end", span_id: "t1", name: "eco_search", origin: "eco", owner: "qvq.eco", arguments: "{\"q\":\"release\"}", output: "release notes", ok: true, ms: 300 } },
    { seq: 4, ts: 1.5, type: "model.call", run_id: "r1", data: { phase: "end", span_id: "m1", model: "p:m", key_id: "primary", attempt: 1, ok: true, ms: 500, first_token_ms: 50 } },
  ];
  const screen = await render(RunFlow, { props: { run, events }, global: { config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".vue-flow__node").length).toBe(6));
  const nodes = [...screen.container.querySelectorAll<HTMLElement>(".flow-node")];
  const texts = nodes.map((node) => node.textContent?.replace(/\s+/g, " ").trim() ?? "");
  expect(texts.some((text) => text.includes("History compaction") && text.includes("summarize:-6"))).toBe(true);
  expect(texts.some((text) => text.includes("Context injection") && text.includes("persona"))).toBe(true);
  const toolNode = nodes.find((node) => node.textContent?.includes("eco_search"))!;
  expect(toolNode.classList.contains("is-tool")).toBe(true);
  expect(toolNode.textContent).toContain("Ecosystem");
  expect(toolNode.textContent).toContain("qvq.eco");
  expect(toolNode.textContent).toContain("release");
  expect(texts.some((text) => text.includes("Model call") && text.includes("p:m"))).toBe(true);
  expect(texts.some((text) => text.includes("Delivery") && text.includes("Sent"))).toBe(true);
  expect(screen.container.querySelectorAll(".vue-flow__edge").length).toBeGreaterThan(0);
  expect(screen.container.querySelectorAll(".flow-rail").length).toBe(0);
  expect(screen.container.querySelectorAll(".flow-line").length).toBe(0);
  expect(getComputedStyle(nodes[0]!, "::before").content === "none" || getComputedStyle(nodes[0]!, "::before").content === "normal").toBe(true);
  const controls = screen.container.querySelectorAll<HTMLButtonElement>(".vue-flow__controls-button");
  expect([...controls].map((button) => button.textContent?.trim())).toEqual(["+", "−", "↔"]);
});

it("renders parallel subagent and handover branches on the canvas and selects a branch", async () => {
  setLang("en");
  const root = {
    id: "root", root_id: "root", parent_id: "", cause_id: "", chat_key: "p:group:1", origin: "chat", kind: "chat", state: "succeeded",
    text_head: "answer with delegated work", created_at: 1, started_at: 1, finished_at: 4, duration: 3, total_tokens: 100, delivery: "sent",
  };
  const subagent = {
    id: "sub1", root_id: "root", parent_id: "root", cause_id: "", chat_key: "sub:p:group:1:abcd1234", origin: "subagent", kind: "subagent",
    state: "succeeded", text_head: "collect details", created_at: 1.5, started_at: 1.5, finished_at: 2.5, duration: 1, total_tokens: 40,
    model: "sub:m", delivery: "sent",
  };
  const handover = {
    id: "ho1", root_id: "root", parent_id: "root", cause_id: "", chat_key: "sub:handover:p:group:1:ef01ab", origin: "handover", kind: "handover",
    state: "succeeded", text_head: "roleplay reply", created_at: 2, started_at: 2, finished_at: 3, duration: 1, total_tokens: 30,
    model: "role:m", delivery: "sent",
  };
  const events = [
    { seq: 1, ts: 1.2, type: "model.call", run_id: "root", data: { phase: "end", span_id: "m0", model: "main:m", ok: true, ms: 200 } },
  ];
  const branchEvents = {
    sub1: [{ seq: 1, ts: 2, type: "model.call", run_id: "sub1", data: { phase: "end", span_id: "m1", model: "sub:m", ok: true, ms: 100 } }],
    ho1: [{ seq: 1, ts: 2.5, type: "model.call", run_id: "ho1", data: { phase: "end", span_id: "m2", model: "role:m", ok: true, ms: 100 } }],
  };
  const onSelect = vi.fn();
  const screen = await render(RunFlow, {
    props: { run: root, events, runs: [root, subagent, handover], branchEvents, selected: "root", onSelect },
    global: { config: { globalProperties: { $t: t } } },
  });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".vue-flow__node").length).toBe(9));
  const texts = [...screen.container.querySelectorAll<HTMLElement>(".flow-node")]
    .map((node) => node.textContent?.replace(/\s+/g, " ").trim() ?? "");
  expect(texts.some((text) => text.includes("Subagent") && text.includes("collect details"))).toBe(true);
  expect(texts.some((text) => text.includes("Chat handover") && text.includes("roleplay reply"))).toBe(true);
  const clickable = screen.container.querySelectorAll<HTMLElement>(".flow-node.is-clickable");
  expect(clickable.length).toBe(2);
  clickable[0]!.click();
  await vi.waitFor(() => expect(onSelect).toHaveBeenCalledWith("sub1"));
});
