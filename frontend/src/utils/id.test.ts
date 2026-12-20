import { afterEach, expect, it, vi } from "vitest";
import { newId } from "./id";

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

it("uses crypto.randomUUID when available", () => {
  vi.stubGlobal("crypto", { randomUUID: () => "uuid-from-crypto" });
  expect(newId()).toBe("uuid-from-crypto");
});

it("falls back on insecure origins without randomUUID", () => {
  vi.stubGlobal("crypto", { getRandomValues: (bytes: Uint8Array) => { bytes.fill(7); return bytes; } });
  const first = newId();
  expect(first).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  expect(newId()).toBe(first);
});

it("still generates an id when crypto is unavailable", () => {
  vi.stubGlobal("crypto", undefined);
  const ids = new Set(Array.from({ length: 10 }, () => newId()));
  expect(ids.size).toBe(10);
  expect([...ids].every(id => /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(id))).toBe(true);
});
