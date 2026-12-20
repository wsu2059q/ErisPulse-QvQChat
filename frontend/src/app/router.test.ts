import { describe, expect, it } from "vitest";

import { encodeKey, parsePath } from "./router";

describe("parsePath", () => {
  it("空路径与未知分区落到对话", () => {
    expect(parsePath("")).toEqual({ path: "chat", section: "chat", page: "", param: "" });
    expect(parsePath("#/nope/x")).toEqual({ path: "chat", section: "chat", page: "", param: "" });
  });

  it("分区、页面与参数", () => {
    expect(parsePath("#/agent/models")).toEqual({ path: "agent/models", section: "agent", page: "models", param: "" });
    expect(parsePath("#/agent")).toEqual({ path: "agent", section: "agent", page: "", param: "" });
  });

  it("会话键放在参数里，解码后还原", () => {
    const key = "onebot11:group:1049@bot";
    const route = parsePath(`#/chat/${encodeKey(key)}`);
    expect(route.section).toBe("chat");
    expect(decodeURIComponent(route.param)).toBe(key);
  });
});
