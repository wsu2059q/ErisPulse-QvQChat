import { beforeEach, expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { setLang, t } from "@/i18n";
import PageInbox from "@/sections/ops/PageInbox.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

const mocks = vi.hoisted(() => ({
  api: vi.fn(async (_url: string, _method = "GET", _body?: unknown): Promise<Record<string, unknown>> => ({ __http: 200 })),
  toast: vi.fn(),
  handleResult: { __http: 200 } as Record<string, unknown>,
}));

vi.mock("@/api/client", async (original) => ({
  ...await original<typeof import("@/api/client")>(),
  api: mocks.api,
}));
vi.mock("@/app/toast", () => ({ toast: mocks.toast }));
vi.mock("@/app/confirm", () => ({ confirm: async () => true }));

beforeEach(() => {
  setLang("en");
  vi.clearAllMocks();
  mocks.handleResult = { __http: 200 };
  mocks.api.mockImplementation(async (url: string, method?: string) => {
    if (url.startsWith("/api/qvq/inbox?")) {
      return {
        __http: 200,
        events: [{ id: "req-1", kind: "request", request_id: "r1", summary: "Friend request", account: "bot", ts: 1, read: false }],
        total: 1,
        unread: 1,
      };
    }
    if (url === "/api/qvq/inbox/handle" && method === "POST") return mocks.handleResult;
    return { __http: 200, ok: true };
  });
});

it("shows a failure toast and does not claim the request was handled", async () => {
  mocks.handleResult = { __http: 200, ok: false, error: "Request handling failed: no permission" };
  const screen = await render(PageInbox, { global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: t("inbox_accept"), exact: true }).click();
  await vi.waitFor(() => expect(mocks.toast).toHaveBeenCalledWith("Request handling failed: no permission", "er"));
  expect(mocks.toast).not.toHaveBeenCalledWith(t("inbox_handled"), "ok");
});

it("does not echo raw platform results in the handled toast", async () => {
  mocks.handleResult = { __http: 200, ok: true, result: { status: "failed", retcode: 100, message: "raw" } };
  const screen = await render(PageInbox, { global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: t("inbox_accept"), exact: true }).click();
  await vi.waitFor(() => expect(mocks.toast).toHaveBeenCalledWith(t("inbox_handled"), "ok"));
  expect(mocks.toast.mock.calls.flat().join(" ")).not.toContain("retcode");
});
