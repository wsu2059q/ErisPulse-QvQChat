import { beforeEach, expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { VueQueryPlugin } from "@tanstack/vue-query";
import { queryClient } from "@/app/query";
import { navigate } from "@/app/router";
import { setLang, t } from "@/i18n";
import RunCenter from "@/sections/ops/RunCenter.vue";
import RunTimeline from "@/sections/ops/RunTimeline.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

const mocks = vi.hoisted(() => {
  const initialRows = [
    { id: "root", root_id: "root", parent_id: "", cause_id: "", chat_key: "p:group:1", origin: "chat", state: "succeeded", text_head: "Collect project data", created_at: 10, started_at: 10, finished_at: 20, duration: 1, total_tokens: 100, tool_calls: 1 },
    { id: "child", root_id: "root", parent_id: "root", cause_id: "", chat_key: "sub:p:group:1:abcd1234", origin: "subagent", state: "waiting", text_head: "Write results", created_at: 20, started_at: 20, finished_at: 0, duration: 0, interaction: { id: "child:1", kind: "confirm", prompt: "Write public results?" } },
    { id: "prev", root_id: "prev", parent_id: "", cause_id: "", chat_key: "p:group:1", origin: "chat", state: "succeeded", text_head: "Earlier turn", created_at: 5, started_at: 5, finished_at: 6, duration: 1, total_tokens: 40 },
    { id: "other", root_id: "other", parent_id: "", cause_id: "", chat_key: "p:private:9", origin: "chat", state: "succeeded", text_head: "Other conversation", created_at: 4, started_at: 4, finished_at: 5, duration: 1, total_tokens: 20 },
  ];
  return {
    answer: vi.fn(),
    cancel: vi.fn(),
    initialRows,
    rows: initialRows.map((row) => ({ ...row })),
    events: {} as Record<string, any[]>,
  };
});
vi.mock("@/api/runs", () => ({
  getRuns: vi.fn(async () => ({ __http: 200, runs: structuredClone(mocks.rows), total: mocks.rows.length })),
  getRunDetail: vi.fn(async (id: string) => {
    const run = mocks.rows.find((row) => row.id === id);
    if (!run) return { __http: 404, error: "run not found" };
    return { __http: 200, run: structuredClone(run), events: structuredClone(mocks.events[id] ?? []) };
  }),
  cancelRecordedRun: mocks.cancel,
  answerRun: mocks.answer,
}));
vi.mock("@/app/events", () => ({ subscribeEvents: () => () => {} }));
vi.mock("@/app/confirm", () => ({ confirm: async () => true }));
beforeEach(() => {
  queryClient.clear();
  setLang("en");
  vi.clearAllMocks();
  mocks.rows = mocks.initialRows.map((row) => ({ ...row }));
  mocks.events = {};
  navigate("/observe/runs", true);
});

it("renders real graph nodes, switches views and resolves the selected confirmation", async () => {
  mocks.answer.mockImplementation(async () => {
    mocks.rows[1]!.state = "running";
    delete (mocks.rows[1] as { interaction?: unknown }).interaction;
    return { __http: 200, ok: true };
  });
  const screen = await render(RunCenter, { global: { plugins: [[VueQueryPlugin, { queryClient }]], config: { globalProperties: { $t: t } } } });
  await expect.element(screen.getByText("Run flow", { exact: true })).toBeInTheDocument();
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".flow-node").length).toBeGreaterThan(0));
  const pane = screen.container.querySelector<HTMLElement>(".flow-pane");
  expect(pane).not.toBeNull();
  expect(getComputedStyle(pane!).overflowY).not.toBe("auto");
  expect(getComputedStyle(pane!).maxHeight).toBe("none");
  const runsPane = screen.container.querySelector<HTMLElement>(".flow-runs")!;
  expect(getComputedStyle(runsPane).overflowY).not.toBe("auto");
  expect(getComputedStyle(runsPane).maxHeight).toBe("none");
  const selectedRow = screen.container.querySelector<HTMLElement>(".flow-run.selected")!;
  expect(getComputedStyle(selectedRow).boxShadow).toBe("none");
  expect(pane!.querySelector(".flow-detail")).not.toBeNull();
  expect(screen.container.querySelector(".run-detail")).toBeNull();
  await screen.getByRole("button", { name: "Graph", exact: true }).click();
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".vue-flow__node").length).toBe(2));
  expect(screen.container.querySelectorAll(".chat-badge")).toHaveLength(0);
  const controls = screen.container.querySelectorAll<HTMLButtonElement>(".vue-flow__controls-button");
  expect([...controls].map(button => button.textContent?.trim())).toEqual(["+", "−", "↔"]);
  expect(controls[0]!.getAttribute("aria-label")).toBe("Zoom in");
  expect(controls[0]!.getBoundingClientRect().width).toBe(34);
  await screen.getByRole("button", { name: "List", exact: true }).click();
  await expect.element(screen.getByText("Dispatch", { exact: true })).not.toBeInTheDocument();
  await screen.getByRole("button", { name: /Waiting for input/ }).click();
  await expect.element(screen.getByText("Write public results?")).toBeInTheDocument();
  await screen.getByRole("button", { name: "Approve", exact: true }).click();
  expect(mocks.answer).toHaveBeenCalledWith("child", "child:1", true);
  await expect.element(screen.getByRole("button", { name: "Approve", exact: true })).not.toBeInTheDocument();
  await screen.getByRole("button", { name: "Graph", exact: true }).click();
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".vue-flow__node").length).toBe(2));
});

it("shows measured model attempts, context composition and retrieval sources", async () => {
  const run = { ...mocks.rows[0]!, model_calls: 2, observed_tokens: 200, usage_known_calls: 1, estimated_cost: 0.001, priced_calls: 1,
    context: { parts: [{ kind: "persona", tokens: 60 }, { kind: "extra", tokens: 10 }, { kind: "extra", tokens: 20 }], history_tokens: 100, user_tokens: 10, context_length: 8192, packed_budget: 6000, dropped: {}, overflow_turns: 2, sources: [{ chat_key: "p:private:1", kind: "linked" }], memories: [] },
    retrieval: { documents: [{ id: "kb-1", title: "Deployment guide", score: 0.8, triggered: false }] },
  };
  const events = [
    { type: "model.call", ts: 1, seq: 1, run_id: "root", data: { phase: "start", span_id: "a", model: "p:first", key_id: "key-a", attempt: 1 } },
    { type: "model.call", ts: 2, seq: 2, run_id: "root", data: { phase: "end", span_id: "a", model: "p:first", ok: false, http_status: 401, ms: 1000 } },
    { type: "model.call", ts: 2, seq: 3, run_id: "root", data: { phase: "start", span_id: "b", model: "p:second", key_id: "key-b", attempt: 2 } },
    { type: "model.call", ts: 3, seq: 4, run_id: "root", data: { phase: "end", span_id: "b", model: "p:second", ok: true, ms: 1000, first_token_ms: 50 } },
  ];
  const screen = await render(RunTimeline, { props: { run, events }, global: { config: { globalProperties: { $t: t } } } });
  await expect.element(screen.getByText("Model attempts and failover")).toBeInTheDocument();
  await expect.element(screen.getByText("Context composition", { exact: true })).toBeInTheDocument();
  await expect.element(screen.getByText("Deployment guide")).toBeInTheDocument();
  expect(screen.container.querySelectorAll(".context-bar > span").length).toBe(4);
  expect(screen.container.querySelectorAll(".model-attempt").length).toBe(2);
  expect(screen.container.querySelectorAll(".model-attempt .text-er").length).toBe(1);
});

it("lists every turn of the conversation and shows built-in, ecosystem and MCP tool calls", async () => {
  mocks.events.root = [
    { seq: 1, ts: 10.1, type: "run.tool", run_id: "root", data: { phase: "start", call_id: "t1", name: "web_fetch", origin: "builtin", access: "safe", arguments: "{\"url\":\"https://example.com\"}" } },
    { seq: 2, ts: 11, type: "run.tool", run_id: "root", data: { phase: "end", call_id: "t1", name: "web_fetch", origin: "builtin", access: "safe", arguments: "{\"url\":\"https://example.com\"}", output: "ok", ms: 1000, ok: true } },
    { seq: 3, ts: 11.1, type: "run.tool", run_id: "root", data: { phase: "start", call_id: "t2", name: "eco_QvQMemes_send_sticker", origin: "eco", owner: "qvq.eco", arguments: "{\"name\":\"happy\"}" } },
    { seq: 4, ts: 11.3, type: "run.tool", run_id: "root", data: { phase: "end", call_id: "t2", name: "eco_QvQMemes_send_sticker", origin: "eco", owner: "qvq.eco", arguments: "{\"name\":\"happy\"}", output: "sent", ms: 200, ok: true } },
    { seq: 5, ts: 11.4, type: "run.tool", run_id: "root", data: { phase: "start", call_id: "t3", name: "mcp_docs_search", origin: "mcp", owner: "qvq.mcp", arguments: "{\"q\":\"api\"}" } },
    { seq: 6, ts: 11.7, type: "run.tool", run_id: "root", data: { phase: "end", call_id: "t3", name: "mcp_docs_search", origin: "mcp", owner: "qvq.mcp", arguments: "{\"q\":\"api\"}", output: "docs", ms: 300, ok: true } },
  ];
  const screen = await render(RunCenter, { global: { plugins: [[VueQueryPlugin, { queryClient }]], config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".chain-row").length).toBe(3));
  const chainRows = [...screen.container.querySelectorAll<HTMLButtonElement>(".chain-row")];
  expect(chainRows[0]!.textContent).toContain("Earlier turn");
  expect(chainRows[1]!.textContent).toContain("Collect project data");
  chainRows[0]!.click();
  await vi.waitFor(() => expect(screen.container.querySelector(".flow-pane-meta")?.textContent).toContain("prev"));
  const rootRow = [...screen.container.querySelectorAll<HTMLButtonElement>(".chain-row")].find((row) => row.textContent?.includes("Collect project data"))!;
  rootRow.click();
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".flow-node.is-tool").length).toBe(3));
  const tools = [...screen.container.querySelectorAll<HTMLElement>(".flow-node.is-tool")];
  expect(tools[0]!.textContent).toContain("web_fetch");
  expect(tools[0]!.textContent).toContain("Built-in");
  expect(tools[0]!.textContent).toContain("→ {\"url\":\"https://example.com\"}");
  expect(tools[0]!.textContent).toContain("← ok");
  expect(tools[1]!.textContent).toContain("eco_QvQMemes_send_sticker");
  expect(tools[1]!.textContent).toContain("Ecosystem");
  expect(tools[1]!.textContent).toContain("qvq.eco");
  expect(tools[1]!.textContent).toContain("← sent");
  expect(tools[2]!.textContent).toContain("mcp_docs_search");
  expect(tools[2]!.textContent).toContain("MCP");
  expect(tools[2]!.textContent).toContain("qvq.mcp");
});

it("opens a conversation chain from the route and hides other conversations", async () => {
  navigate("/observe/runs/session/" + encodeURIComponent("p:group:1"), true);
  const screen = await render(RunCenter, { global: { plugins: [[VueQueryPlugin, { queryClient }]], config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".flow-run").length).toBe(3));
  expect(screen.container.textContent).toContain("Earlier turn");
  expect(screen.container.textContent).not.toContain("Other conversation");
});

it("pages long run lists and conversation chains instead of rendering every row", async () => {
  mocks.rows = Array.from({ length: 25 }, (_, index) => ({
    id: `row-${index}`, root_id: `row-${index}`, parent_id: "", cause_id: "",
    chat_key: "p:group:9", origin: "chat", state: "succeeded", text_head: `Turn ${index}`,
    created_at: index + 1, started_at: index + 1, finished_at: index + 2, duration: 1, total_tokens: 10,
  })) as typeof mocks.rows;
  const screen = await render(RunCenter, { global: { plugins: [[VueQueryPlugin, { queryClient }]], config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".flow-run").length).toBe(15));
  expect(screen.container.querySelectorAll(".chain-row").length).toBe(8);
  const moreRuns = screen.container.querySelector<HTMLButtonElement>(".flow-more")!;
  expect(moreRuns).not.toBeNull();
  moreRuns.click();
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".flow-run").length).toBe(25));
  const moreChain = screen.container.querySelector<HTMLButtonElement>(".chain-more")!;
  expect(moreChain).not.toBeNull();
  moreChain.click();
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".chain-row").length).toBe(16));
});
