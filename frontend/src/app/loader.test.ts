import { describe, expect, it } from "vitest";
import { useLoader } from "./loader";

describe("useLoader", () => {
  it("keeps loading until all concurrent reads settle", async () => {
    const loader = useLoader();
    let release!: () => void;
    const blocked = loader.read(() => new Promise<void>((resolve) => { release = resolve; }));
    await loader.read(async () => "ready");
    expect(loader.loading.value).toBe(true);
    release();
    await blocked;
    expect(loader.loading.value).toBe(false);
  });

  it("exposes errors and does not affect concurrent writes", async () => {
    const loader = useLoader();
    let release!: () => void;
    const write = loader.write(() => new Promise<void>((resolve) => { release = resolve; }));
    expect(await loader.read(async () => { throw new Error("failed"); })).toBeUndefined();
    expect(loader.error.value).toContain("failed");
    expect(loader.loading.value).toBe(false);
    expect(loader.busy.value).toBe(true);
    release();
    await write;
    expect(loader.busy.value).toBe(false);
  });
});
