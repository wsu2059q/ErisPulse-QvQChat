import { describe, expect, it } from "vitest";

import { fmtDuration } from "./format";

const t = (key: string, vars?: Record<string, string | number>): string =>
  `${key}:${vars?.n ?? ""}`;

describe("fmtDuration", () => {
  it("不足一分钟按秒，且至少显示 1 秒", () => {
    expect(fmtDuration(8.4, t)).toBe("dur_sec:8");
    expect(fmtDuration(0.2, t)).toBe("dur_sec:1");
  });

  it("不足一小时按分钟", () => {
    expect(fmtDuration(125, t)).toBe("dur_min:2");
  });

  it("一小时及以上按小时", () => {
    expect(fmtDuration(5400, t)).toBe("dur_hour:2");
  });

  it("空值返回空串", () => {
    expect(fmtDuration(null, t)).toBe("");
    expect(fmtDuration(Number.NaN, t)).toBe("");
  });
});
