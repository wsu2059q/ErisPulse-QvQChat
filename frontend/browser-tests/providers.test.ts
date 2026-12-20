import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import ProviderDrawer from "@/sections/agent/ProviderDrawer.vue";
import { setLang, t } from "@/i18n";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

const mocks = vi.hoisted(() => ({ save: vi.fn(), toast: vi.fn() }));
vi.mock("@/api/models", async (original) => ({ ...await original<typeof import("@/api/models")>(), saveProvider: mocks.save }));
vi.mock("@/app/toast", () => ({ toast: mocks.toast }));
beforeEach(() => { setLang("en"); vi.clearAllMocks(); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const provider = { id: "p", name: "Provider", base_url: "https://example.invalid/v1", api_key_masked: "********cret", enabled: true, models: [], api_keys: [{ id: "saved", label: "Saved", api_key_masked: "********cret", enabled: true, status: "invalid" as const, cooldown_left: 0 }] };

it("keeps a saved secret blank, adds a credential and changes its enabled state", async () => {
  mocks.save.mockResolvedValue({ __http: 200, ok: true });
  const screen = await render(ProviderDrawer, { props: { open: true, provider, presets: [] }, global: { config: { globalProperties: { $t: t } } } });
  await expect.element(screen.getByText("Authentication failed; replace credential")).toBeInTheDocument();
  await screen.getByRole("button", { name: "Add credential", exact: true }).click();
  await screen.getByRole("textbox", { name: "Credential label", exact: true }).nth(1).fill("Backup");
  await screen.getByLabelText("API Key", { exact: true }).nth(1).fill("new-secret");
  await screen.getByRole("checkbox", { name: "Enabled", exact: true }).nth(0).click();
  await screen.getByRole("button", { name: "Save", exact: true }).click();
  await vi.waitFor(() => expect(mocks.save).toHaveBeenCalledOnce());
  const body = mocks.save.mock.calls[0]![0];
  expect(body.api_keys[0]).toEqual({ id: "saved", label: "Saved", api_key: "", enabled: false });
  expect(body.api_keys[1]).toMatchObject({ label: "Backup", api_key: "new-secret", enabled: true });
  expect(mocks.toast).toHaveBeenCalledWith("Saved", "ok");
});

it("adds a credential when crypto.randomUUID is unavailable", async () => {
  vi.stubGlobal("crypto", { getRandomValues: (bytes: Uint8Array) => { bytes.fill(7); return bytes; } });
  const screen = await render(ProviderDrawer, { props: { open: true, provider: null, presets: [{ id: "p", name: "Preset", base_url: "https://example.invalid/v1", domain: "example.invalid" }] }, global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: "Add credential", exact: true }).click();
  await expect.element(screen.getByLabelText("API Key", { exact: true }).nth(1)).toBeInTheDocument();
});

it("does not report success when the credential save loses its connection", async () => {
  mocks.save.mockResolvedValue({ __http: 0, error: "offline" });
  const screen = await render(ProviderDrawer, { props: { open: true, provider, presets: [] }, global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: "Save", exact: true }).click();
  await vi.waitFor(() => expect(mocks.toast).toHaveBeenCalledWith("offline", "er"));
  expect(mocks.toast).not.toHaveBeenCalledWith("Saved", "ok");
});
