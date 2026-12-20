import { describe, expect, it } from "vitest";

import { mapHostLang } from "./hostLang";

describe("hostLang", () => {
  it("maps Dashboard language codes to QvQChat languages", () => {
    expect(mapHostLang("zh")).toBe("zh-CN");
    expect(mapHostLang("zh-CN")).toBe("zh-CN");
    expect(mapHostLang("zh-TW")).toBe("zh-TW");
    expect(mapHostLang("zh-HK")).toBe("zh-TW");
    expect(mapHostLang("en")).toBe("en");
    expect(mapHostLang("ja-JP")).toBe("ja");
    expect(mapHostLang("ru")).toBe("ru");
    expect(mapHostLang("fr")).toBeNull();
    expect(mapHostLang(null)).toBeNull();
    expect(mapHostLang("  ")).toBeNull();
  });
});
