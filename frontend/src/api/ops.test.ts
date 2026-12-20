import { expect, it, vi } from "vitest";

vi.mock("./client", () => ({ api: vi.fn(), apiBlob: vi.fn(), API_BASE: "/QvQChat" }));

it("builds export download URLs relative to the API base", async () => {
  const { exportJobDownloadUrl } = await import("./ops");
  expect(exportJobDownloadUrl("job 1")).toBe("/api/qvq/export/download?job=job%201");
});
