import { beforeEach, expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { setLang, t } from "@/i18n";
import PagePersonas from "@/sections/agent/PagePersonas.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

const mocks = vi.hoisted(() => ({
  save: vi.fn(async (_payload: Record<string, unknown>) => ({ __http: 200, ok: true })),
  api: vi.fn(async (_url: string): Promise<Record<string, unknown>> => ({ __http: 200, sessions: [] })),
  bindings: {} as Record<string, string>,
}));

vi.mock("@/api/client", async (original) => ({
  ...await original<typeof import("@/api/client")>(),
  api: mocks.api,
}));
vi.mock("@/api/agent", async (original) => ({
  ...await original<typeof import("@/api/agent")>(),
  getPersonas: vi.fn(async () => ({ __http: 200, personas: [], bindings: { ...mocks.bindings } })),
  getTools: vi.fn(async () => ({
    __http: 200,
    tools: [{ name: "eco_search", label: "Search", description: "", origin: "eco", origin_label: "Eco", danger: false, access: "safe", parameters: {} }],
  })),
  savePersona: mocks.save,
  bindPersona: vi.fn(),
  deletePersona: vi.fn(),
  tryPersona: vi.fn(),
}));
vi.mock("@/app/toast", () => ({ toast: vi.fn() }));

beforeEach(() => {
  setLang("en");
  vi.clearAllMocks();
  mocks.bindings = {};
  mocks.api.mockImplementation(async () => ({ __http: 200, sessions: [] }));
});

it("offers tool choices and saves custom wildcard patterns", async () => {
  const screen = await render(PagePersonas, { global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: t("personas_new"), exact: true }).click();
  await screen.getByRole("button", { name: "eco_search", exact: true }).click();
  const input = screen.getByRole("textbox", { name: t("personas_tools"), exact: true });
  await input.fill("eco_*");
  await screen.getByRole("button", { name: t("tag_add"), exact: true }).click();
  await screen.getByRole("button", { name: t("save"), exact: true }).click();
  await vi.waitFor(() => expect(mocks.save).toHaveBeenCalledOnce());
  expect(mocks.save.mock.calls[0]![0]).toMatchObject({ tools: ["eco_search", "eco_*"] });
});

it("offers sessions, accounts, platforms and existing binding keys as quick targets", async () => {
  mocks.bindings = { "@legacy": "p1" };
  mocks.api.mockImplementation(async () => ({
    __http: 200,
    sessions: [{ chat_key: "yunhu:group:635", name: "ErisPulse developers" }],
    accounts: {
      adapters: [{ platform: "yunhu" }, { platform: "onebot11" }],
      accounts: [{ account: "bot-a", platforms: ["yunhu"] }],
    },
  }));
  const screen = await render(PagePersonas, { global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: t("persona_add_bind"), exact: true }).click();
  await screen.getByRole("button", { name: t("bind_key_col"), exact: true }).click();
  await expect.element(screen.getByRole("option", { name: `Session · ErisPulse developers · yunhu:group:635` })).toBeInTheDocument();
  await expect.element(screen.getByRole("option", { name: "Account · @bot-a · yunhu" })).toBeInTheDocument();
  await expect.element(screen.getByRole("option", { name: "Platform · yunhu:*" })).toBeInTheDocument();
  await expect.element(screen.getByRole("option", { name: "Platform · onebot11:*" })).toBeInTheDocument();
  await expect.element(screen.getByRole("option", { name: "@legacy · p1" })).toBeInTheDocument();
  await screen.getByRole("option", { name: "Account · @bot-a · yunhu" }).click();
  await expect.element(screen.getByPlaceholder(t("bind_hint"))).toHaveValue("@bot-a");
});
