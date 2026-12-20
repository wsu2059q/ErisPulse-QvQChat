import { beforeEach, expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { defineComponent, h, nextTick } from "vue";
import AppShell from "@/app/AppShell.vue";
import { navigate } from "@/app/router";
import { shellState } from "@/app/shell";
import { setLang, t } from "@/i18n";
import PageAudit from "@/sections/ops/PageAudit.vue";
import PageOverview from "@/sections/ops/PageOverview.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

vi.mock("@/app/PageSection.vue", () => ({ default: { name: "PageSection", render: () => null } }));
vi.mock("@/sections/chat/ChatSection.vue", () => ({ default: { name: "ChatSection", render: () => null } }));
vi.mock("@/sections/settings/SettingsDrawer.vue", () => ({ default: { name: "SettingsDrawer", render: () => null } }));

vi.mock("@/app/page-size", async () => {
  const { ref } = await import("vue");
  return { ensurePageSize: async () => {}, uiPageSize: ref(100) };
});
vi.mock("@/app/sessionNames", () => ({ ensureSessionNames: async () => {}, noteSessionNames: () => {}, sessionName: () => "" }));
vi.mock("@/app/events", () => ({ subscribeEvents: () => () => {} }));
vi.mock("@/api/ops", () => ({
  deleteAudit: vi.fn(async () => ({ __http: 200, ok: true })),
  getAudit: vi.fn(async () => ({
    __http: 200,
    total: 2,
    entries: [
      { ts: 1797605460, tool: "run_python_sdk", user_id: "3476237168", chat_key: "snowluma:private:3476237168", detail: { bytes: 346 } },
      { ts: 1797605400, tool: "run_command", user_id: "5197892", chat_key: "yunhu:group:635409929", detail: { command: "echo hello" } },
    ],
  })),
  getStatus: vi.fn(async () => ({
    __http: 200, version: "5.0.0", models: 6, tools: { a: 3 }, sessions: 885, tasks: 6, eco: {}, mcp: [],
    security_level: "standard", trust_agent: false, takeovers: 0, dashboard_auth: true,
    usage_today: { tokens: 3220000, calls: 10, limit: 10000000 },
  })),
  getRunning: vi.fn(async () => ({ __http: 200, running: [] })),
  getSessions: vi.fn(async () => ({ __http: 200, sessions: [], total: 0 })),
}));
vi.mock("@/api/automation", () => ({
  getTasks: vi.fn(async () => ({ __http: 200, tasks: [], runs: [] })),
}));

beforeEach(() => { setLang("en"); vi.clearAllMocks(); });

it("aligns audit columns across the header and rows", async () => {
  const screen = await render(PageAudit, { global: { config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".audit-row").length).toBe(2));
  const head = screen.container.querySelector<HTMLElement>(".audit-head")!;
  const rows = [...screen.container.querySelectorAll<HTMLElement>(".audit-row")];
  const timeLefts = rows.map(row => row.querySelector<HTMLElement>(".audit-time")!.getBoundingClientRect().left);
  const headTime = head.querySelector<HTMLElement>(".audit-time")!.getBoundingClientRect().left;
  expect(Math.abs(timeLefts[0]! - timeLefts[1]!)).toBeLessThan(1);
  expect(Math.abs(timeLefts[0]! - headTime)).toBeLessThan(1);
  expect(getComputedStyle(rows[0]!).display).toBe("grid");
});

it("keeps all six overview stat cards on one row at desktop width", async () => {
  const container = document.createElement("div");
  container.style.cssText = "width:1080px";
  document.body.append(container);
  const screen = await render(PageOverview, { container, global: { config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".stat-card").length).toBe(6));
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".stat-val").length).toBe(6));
  const cards = [...screen.container.querySelectorAll<HTMLElement>(".stat-card")];
  const tops = cards.map(card => Math.round(card.getBoundingClientRect().top));
  expect(new Set(tops).size).toBe(1);
  container.remove();
});

it("renders top-level row lists as one glass panel with flat rows", async () => {
  const Harness = defineComponent(() => () => h("div", { class: "page-body" }, [
    h("div", { class: "row-list" }, [
      h("div", { class: "row-card is-clickable" }, [h("div", { class: "row-main" }, "One")]),
      h("div", { class: "row-card" }, [h("div", { class: "row-main" }, "Two")]),
    ]),
  ]));
  const screen = await render(Harness, { global: { config: { globalProperties: { $t: t } } } });
  const list = screen.container.querySelector<HTMLElement>(".row-list")!;
  const card = screen.container.querySelector<HTMLElement>(".row-card")!;
  expect(getComputedStyle(list).borderTopWidth).toBe("1px");
  expect(getComputedStyle(list).borderRadius).not.toBe("0px");
  expect(getComputedStyle(card).borderRadius).toBe("0px");
  expect(getComputedStyle(card).boxShadow).toBe("none");
});

it("shows a branded header and close button in the mobile navigation drawer", async () => {
  navigate("/observe/overview", true);
  const screen = await render(AppShell, { global: { config: { globalProperties: { $t: t } } } });
  shellState.narrow = true;
  shellState.navOpen = true;
  await nextTick();
  await vi.waitFor(() => expect(screen.container.querySelector(".shell-drawer")).not.toBeNull());
  const drawer = screen.container.querySelector<HTMLElement>(".shell-drawer")!;
  expect(drawer.querySelector(".drawer-head .drawer-brand")?.textContent).toBe("QvQChat");
  expect(drawer.querySelector(".drawer-head button")).not.toBeNull();
  expect(drawer.textContent).toContain(t("qvq.section.observe"));
  shellState.navOpen = false;
  shellState.narrow = false;
  navigate("/observe/runs", true);
});
