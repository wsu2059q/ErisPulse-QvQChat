import { expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";

import { navigate } from "@/app/router";
import ChatSection from "@/sections/chat/ChatSection.vue";
import { state } from "@/sections/chat/store";
import { setLang, t } from "@/i18n";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";
import "@/styles/md.css";

const mocks = vi.hoisted(() => ({ api: vi.fn() }));

vi.mock("@/api/client", async (original) => ({
  ...(await original<typeof import("@/api/client")>()),
  api: mocks.api,
}));
vi.mock("@/app/events", () => ({ subscribeEvents: () => () => {} }));

it("opens the remembered chat before the session list finishes loading", async () => {
  setLang("en");
  state.activeKey = "";
  state.sessions = [];
  state.messages = [];
  state.loadingSessions = false;
  state.loadingMessages = false;
  localStorage.setItem("qvq_last_chat", "p:private:slow-list");
  navigate("/chat", true);
  mocks.api.mockImplementation((url: string) => {
    if (url.startsWith("/api/qvq/sessions?")) return new Promise(() => undefined);
    if (url.startsWith("/api/qvq/session/messages?")) {
      return Promise.resolve({
        __http: 200,
        messages: [{ role: "assistant", content: "loaded without sessions", ts: 1700000000 }],
        total: 1,
        start: 0,
      });
    }
    if (url.startsWith("/api/qvq/chat/live?")) return Promise.resolve({ __http: 200, status: "idle" });
    return Promise.resolve({ __http: 200 });
  });

  const screen = await render(ChatSection, {
    global: { config: { globalProperties: { $t: t } } },
  });
  await expect.element(screen.getByText("loaded without sessions")).toBeInTheDocument();
  expect(state.activeKey).toBe("p:private:slow-list");
  expect(mocks.api.mock.calls.some(([url]) => String(url).startsWith("/api/qvq/sessions?"))).toBe(true);
});
