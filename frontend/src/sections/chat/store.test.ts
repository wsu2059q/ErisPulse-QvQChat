import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ api: vi.fn(), toast: vi.fn() }));
vi.mock("@/api/client", () => ({
  API_BASE: "/QvQChat",
  api: mocks.api,
  authHeaders: () => ({}),
  isOk: (value: { __http?: number } | null | undefined) =>
    Boolean(value && value.__http !== undefined && value.__http >= 200 && value.__http < 300),
}));
vi.mock("@/api/stream", () => ({ parseData: vi.fn(), readSse: vi.fn() }));
vi.mock("@/app/sessionNames", () => ({ noteSessionNames: vi.fn(), setSessionName: vi.fn() }));
vi.mock("@/app/events", () => ({ subscribeEvents: () => () => {} }));
vi.mock("@/app/toast", () => ({ toast: mocks.toast }));
vi.mock("@/i18n", () => ({ t: (key: string) => key }));
vi.mock("@/utils/format", () => ({ fmtRelTs: () => "" }));

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

function memoryStorage(): Storage {
  const data = new Map<string, string>();
  return {
    get length() { return data.size; },
    clear: () => data.clear(),
    getItem: (key) => data.get(key) ?? null,
    key: (index) => [...data.keys()][index] ?? null,
    removeItem: (key) => { data.delete(key); },
    setItem: (key, value) => { data.set(key, value); },
  };
}

beforeEach(() => {
  vi.resetModules();
  vi.clearAllMocks();
  vi.stubGlobal("localStorage", memoryStorage());
  vi.stubGlobal("window", { setTimeout, clearTimeout, setInterval, clearInterval });
});
afterEach(() => vi.unstubAllGlobals());

describe("chat store request races", () => {
  it("ignores stale message responses while rapidly switching sessions", async () => {
    const first = deferred<Record<string, unknown>>();
    const second = deferred<Record<string, unknown>>();
    mocks.api.mockImplementation((url: string) => {
      if (url.includes("chat_key=p%3Aprivate%3AA")) return first.promise;
      if (url.includes("chat_key=p%3Aprivate%3AB")) return second.promise;
      return Promise.resolve({ __http: 200 });
    });
    const { state, loadMessages } = await import("./store");
    state.activeKey = "p:private:A";
    state.messages = [];
    const pendingA = loadMessages("p:private:A");
    state.activeKey = "p:private:B";
    const pendingB = loadMessages("p:private:B");

    first.resolve({ __http: 200, messages: [{ role: "user", content: "A" }], total: 1, start: 0 });
    expect(await pendingA).toBe(false);
    expect(state.loadingMessages).toBe(true);
    expect(state.messages).toEqual([]);

    second.resolve({ __http: 200, messages: [{ role: "user", content: "B" }], total: 1, start: 0 });
    expect(await pendingB).toBe(true);
    expect(state.messages[0]?.content).toBe("B");
    expect(state.loadingMessages).toBe(false);
  });

  it("does not let an older session search overwrite newer session results", async () => {
    const old = deferred<Record<string, unknown>>();
    const next = deferred<Record<string, unknown>>();
    mocks.api.mockImplementation((url: string) =>
      url.includes("q=old") ? old.promise : next.promise,
    );
    const { state, loadSessions } = await import("./store");
    state.query = "old";
    const pendingOld = loadSessions();
    state.query = "new";
    const pendingNew = loadSessions();

    next.resolve({ __http: 200, sessions: [{ chat_key: "new" }], total: 1 });
    await pendingNew;
    old.resolve({ __http: 200, sessions: [{ chat_key: "old" }], total: 1 });
    await pendingOld;

    expect(state.sessions.map((session) => session.chat_key)).toEqual(["new"]);
    expect(state.loadingSessions).toBe(false);
  });

  it("restores the caller-visible failure when editing rewind is rejected", async () => {
    mocks.api.mockResolvedValue({ __http: 409, error: "session busy" });
    const { state, send } = await import("./store");
    state.activeKey = "p:private:A";
    state.sending = false;
    expect(await send({ text: "edited", attachments: [], editIndex: 2 })).toBe(false);
    expect(mocks.toast).toHaveBeenCalledWith("session busy", "er");
  });

  it("rolls back an unaccepted stream send so the composer can restore the draft", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    mocks.api.mockImplementation(async (url: string) =>
      url.includes("/session/messages")
        ? { __http: 200, messages: [], total: 0, start: 0 }
        : { __http: 200 },
    );
    const { state, send } = await import("./store");
    state.activeKey = "p:private:A";
    state.messages = [];
    state.total = 0;
    state.live = null;
    state.sending = false;
    state.streamKey = "";
    expect(await send({ text: "important", attachments: [] })).toBe(false);
    expect(state.messages).toEqual([]);
    expect(state.live).toBeNull();
    expect(state.sending).toBe(false);
  });

  it("reports message search failures separately from an empty result", async () => {
    mocks.api.mockResolvedValue({ __http: 500, error: "boom" });
    const { state, searchMessageHits } = await import("./store");
    state.activeKey = "p:private:A";
    expect(await searchMessageHits("needle")).toEqual({ hits: [], total: 0, failed: true });
  });
});
