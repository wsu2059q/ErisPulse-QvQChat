import { expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  api: vi.fn(),
  navigate: vi.fn(),
  saveDraft: vi.fn(),
}));

vi.mock("@/api/client", () => ({
  api: mocks.api,
  isOk: (value: { __http?: number } | null | undefined) => Boolean(value && value.__http !== undefined && value.__http >= 200 && value.__http < 300),
}));
vi.mock("@/app/toast", () => ({ toast: vi.fn() }));
vi.mock("@/sections/chat/store", () => ({ saveDraft: mocks.saveDraft }));
vi.mock("./router", () => ({ chatPath: (key: string) => `/chat/${encodeURIComponent(key)}`, navigate: mocks.navigate }));

it("creates a dashboard session and prefills its draft", async () => {
  mocks.api.mockResolvedValue({ __http: 200, chat_key: "dashboard:private:new" });
  const { startAssistantChat } = await import("./newChat");
  expect(await startAssistantChat("我需要一个新技能")).toBe(true);
  expect(mocks.api).toHaveBeenCalledWith("/api/qvq/sessions/create", "POST", {});
  expect(mocks.saveDraft).toHaveBeenCalledWith("dashboard:private:new", "我需要一个新技能");
  expect(mocks.navigate).toHaveBeenCalledWith("/chat/dashboard%3Aprivate%3Anew");
});
