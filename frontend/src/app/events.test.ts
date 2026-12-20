import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/api/client", () => ({ API_BASE: "/QvQChat", authHeaders: () => ({ Authorization: "Bearer test" }), api: vi.fn() }));
beforeEach(() => { vi.resetModules(); vi.stubGlobal("window", { setTimeout, clearTimeout }); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe("shared dashboard event stream", () => {
  it("shares one authenticated stream and cancels it after the last subscriber", async () => {
    let push!: ReadableStreamDefaultController<Uint8Array>;
    const stream = new ReadableStream<Uint8Array>({ start: (controller) => { push = controller; } });
    const fetch = vi.fn().mockResolvedValue(new Response(stream));
    vi.stubGlobal("fetch", fetch);
    const { subscribeEvents, eventConnection } = await import("./events");
    const first = vi.fn();
    const second = vi.fn();
    const stopFirst = subscribeEvents(first);
    const stopSecond = subscribeEvents(second);
    push.enqueue(new TextEncoder().encode('event: snapshot\ndata: {"runs":[],"stream_id":"one","seq":1}\n\n'));
    await vi.waitFor(() => expect(first).toHaveBeenCalledOnce());
    expect(fetch).toHaveBeenCalledOnce();
    expect(second).toHaveBeenCalledOnce();
    expect(eventConnection.streamId).toBe("one");
    const signal = fetch.mock.calls[0]?.[1].signal;
    stopFirst();
    expect(signal.aborted).toBe(false);
    stopSecond();
    expect(signal.aborted).toBe(true);
    push.close();
  });

  it("aborts a silent stream and reconnects", async () => {
    const timers: { callback: () => void; delay: number }[] = [];
    vi.stubGlobal("window", {
      setTimeout: (callback: () => void, delay: number) => { timers.push({ callback, delay }); return timers.length; },
      clearTimeout: vi.fn(),
    });
    const streamFor = (signal: AbortSignal) => new ReadableStream<Uint8Array>({
      start: (controller) => {
        signal.addEventListener("abort", () => controller.error(new DOMException("aborted", "AbortError")));
      },
    });
    const fetch = vi.fn(async (_url: string, init: { signal: AbortSignal }) => new Response(streamFor(init.signal)));
    vi.stubGlobal("fetch", fetch);
    const { subscribeEvents, eventConnection } = await import("./events");
    const stop = subscribeEvents(() => {});
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledOnce());
    expect(timers[0]?.delay).toBe(45_000);
    timers[0]!.callback();
    await vi.waitFor(() => expect(eventConnection.error).toBe("event stream stalled"));
    await vi.waitFor(() => expect(timers.some(timer => timer.delay === 1000)).toBe(true));
    timers.find(timer => timer.delay === 1000)!.callback();
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
    stop();
  });
});
