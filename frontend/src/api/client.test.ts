import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

beforeEach(() => {
  vi.resetModules();
  vi.stubGlobal("location", { search: "?token=url" });
  vi.stubGlobal("window", { history: { replaceState: vi.fn() }, location: { search: "?token=url", pathname: "/", hash: "" } });
  vi.stubGlobal("localStorage", { getItem: (key: string) => key === "__ep_tk__" ? "host" : "own", setItem: vi.fn() });
});
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe("authentication probes", () => {
  it("does not consider a transport timeout successful", async () => {
    const { isOk } = await import("./client");
    expect(isOk({ __http: 0 })).toBe(false);
    expect(isOk({ __http: 200 })).toBe(true);
    expect(isOk({ __http: 401 })).toBe(false);
  });
  it("starts probes together and preserves token priority", async () => {
    const pending = new Map<string, (value: Response) => void>();
    vi.stubGlobal("fetch", vi.fn((_url: string, init: RequestInit) => new Promise<Response>((resolve) => {
      pending.set(String((init.headers as Record<string, string>).Authorization), resolve);
      expect(init.signal).toBeInstanceOf(AbortSignal);
    })));
    const { resolveToken } = await import("./client");
    const result = resolveToken();
    expect(pending.size).toBe(3);
    pending.get("Bearer own")!(new Response(null, { status: 200 }));
    pending.get("Bearer url")!(new Response(null, { status: 401 }));
    pending.get("Bearer host")!(new Response(null, { status: 200 }));
    expect(await result).toBe("host");
  });

  it("deduplicates identical tokens", async () => {
    vi.stubGlobal("localStorage", { getItem: () => "url", setItem: vi.fn() });
    const fetch = vi.fn().mockResolvedValue(new Response(null, { status: 200 }));
    vi.stubGlobal("fetch", fetch);
    const { resolveToken } = await import("./client");
    expect(await resolveToken()).toBe("url");
    expect(fetch).toHaveBeenCalledOnce();
  });

  it("returns false for timed out probes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new DOMException("timeout", "TimeoutError")));
    const { authWith } = await import("./client");
    expect(await authWith("host")).toBe(false);
  });
});
