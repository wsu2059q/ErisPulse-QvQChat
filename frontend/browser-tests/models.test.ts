import { beforeEach, expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { setLang, t } from "@/i18n";
import PageModels from "@/sections/agent/PageModels.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

vi.mock("@/api/models", async (original) => ({
  ...await original<typeof import("@/api/models")>(),
  getModels: vi.fn(async () => ({
    __http: 200,
    providers: [{
      id: "p", name: "Provider", base_url: "https://example.invalid/v1", api_key_masked: "********cret",
      enabled: true, models: [{ id: "m1", enabled: true }, { id: "m2", enabled: true }],
    }],
    chain: [], models: [], presets: [], default: "",
  })),
  getBreakers: vi.fn(async () => ({ __http: 200, breakers: [] })),
}));

beforeEach(() => { setLang("en"); vi.clearAllMocks(); });

it("keeps breathing room between the provider header and the first model row", async () => {
  const screen = await render(PageModels, { global: { config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".models-list .row-card").length).toBe(2));
  const list = screen.container.querySelector<HTMLElement>(".models-list")!;
  const header = screen.container.querySelector<HTMLElement>(".models-main > .card-header")!;
  const first = list.querySelector<HTMLElement>(".row-card")!;
  expect(getComputedStyle(list).paddingTop).toBe("16px");
  expect(first.getBoundingClientRect().top - header.getBoundingClientRect().bottom).toBeGreaterThanOrEqual(15);
});
