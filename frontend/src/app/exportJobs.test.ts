import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ blob: vi.fn(), list: vi.fn(), create: vi.fn(), cancel: vi.fn() }));
vi.mock("@/api/client", () => ({ apiBlob: mocks.blob, isOk: (value?: { __http?: number }) => Boolean(value && value.__http !== undefined && value.__http >= 200 && value.__http < 300) }));
vi.mock("@/api/ops", () => ({
  getExportJobs: mocks.list, createExportJob: mocks.create, cancelExportJob: mocks.cancel,
  exportJobDownloadUrl: (id: string) => `/export/${id}`,
}));

const job = { id: "one", name: "backup.zip", media_type: "application/zip", status: "done" as const,
  stage: "done", progress: 1, eta_secs: null, files: 1, bytes: 4, size: 4, created_at: 1, expires_at: 100, error: "" };

beforeEach(() => {
  vi.resetModules();
  vi.clearAllMocks();
  vi.useFakeTimers();
  vi.stubGlobal("window", { setTimeout, setInterval, clearInterval });
  mocks.list.mockResolvedValue({ __http: 200, jobs: [] });
});
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe("export jobs", () => {
  it("attaches the download link and keeps its URL alive until the download starts", async () => {
    const anchor = { href: "", download: "", click: vi.fn(), remove: vi.fn() };
    const append = vi.fn();
    vi.stubGlobal("document", { createElement: () => anchor, body: { append } });
    const create = vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:backup");
    const revoke = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
    mocks.blob.mockResolvedValue(new Response(new Blob(["data"])));
    const mod = await import("./exportJobs");
    expect(await mod.downloadExport(job)).toBe(true);
    expect(create).toHaveBeenCalledOnce();
    expect(append).toHaveBeenCalledWith(anchor);
    expect(anchor.click).toHaveBeenCalledOnce();
    expect(anchor.download).toBe(job.name);
    expect(revoke).not.toHaveBeenCalled();
    await vi.runAllTimersAsync();
    expect(revoke).toHaveBeenCalledWith("blob:backup");
    expect(mod.exportJobs.downloading).toBe("");
  });

  it("refreshes expired downloads and exposes the failure", async () => {
    mocks.blob.mockResolvedValue(new Response(null, { status: 404 }));
    const mod = await import("./exportJobs");
    await expect(mod.downloadExport(job)).rejects.toThrow("404");
    expect(mocks.list).toHaveBeenCalledOnce();
    expect(mod.exportJobs.downloading).toBe("");
  });

  it("does not silently accept a failed cancellation", async () => {
    mocks.cancel.mockResolvedValue({ __http: 200, ok: false });
    const mod = await import("./exportJobs");
    await expect(mod.cancelExport(job)).rejects.toThrow();
  });

  it("removes terminal jobs after successful cancellation", async () => {
    mocks.cancel.mockResolvedValue({ __http: 200, ok: true });
    const mod = await import("./exportJobs");
    await mod.cancelExport(job);
    expect(mocks.list).toHaveBeenCalledOnce();
    expect(mod.exportJobs.jobs).toEqual([]);
  });

  it("stops polling instead of throwing when the job list request fails", async () => {
    mocks.list.mockRejectedValueOnce(new Error("offline"));
    const mod = await import("./exportJobs");
    await expect(mod.refreshExportJobs()).resolves.toBeUndefined();
    expect(mod.exportJobs.jobs).toEqual([]);
  });
});
