import { describe, expect, it } from "vitest";

import { baseChatKey, parseChatKey, platformBadge } from "./chatKey";

describe("parseChatKey", () => {
  const plain = {
    platform: "onebot11",
    detailType: "private",
    targetId: "3476237168",
    account: "",
    member: "",
    subId: "",
  };

  it("拆出平台、类型与目标", () => {
    expect(parseChatKey("onebot11:private:3476237168")).toEqual(plain);
  });

  it("账户隔离后缀落在 account", () => {
    expect(parseChatKey("snowluma:group:1013637348@13f")).toMatchObject({
      targetId: "1013637348",
      account: "13f",
      member: "",
    });
  });

  it("群成员隔离键拆出 member 且保留账户", () => {
    expect(parseChatKey("onebot11:group:1049@bot:u77")).toEqual({
      platform: "onebot11",
      detailType: "group",
      targetId: "1049",
      account: "bot",
      member: "77",
      subId: "",
    });
  });

  it("子运行键拆出编号并保留父会话各段", () => {
    expect(parseChatKey("sub:onebot11:group:1049:9f8e7d6c")).toEqual({
      platform: "onebot11",
      detailType: "group",
      targetId: "1049",
      account: "",
      member: "",
      subId: "9f8e7d6c",
    });
  });

  it("让渡子运行键指向父会话并保留子编号", () => {
    expect(parseChatKey("sub:handover:onebot11:group:1049:9f8e7d6c")).toEqual({
      platform: "onebot11",
      detailType: "group",
      targetId: "1049",
      account: "",
      member: "",
      subId: "9f8e7d6c",
    });
  });

  it("非群类型的 :u 段属于目标 id", () => {
    expect(parseChatKey("onebot11:private:12:u34")?.targetId).toBe("12:u34");
  });

  it("不是会话键返回 null", () => {
    expect(parseChatKey("global")).toBeNull();
    expect(parseChatKey("")).toBeNull();
    expect(parseChatKey("sub:only")).toBeNull();
  });
});

describe("baseChatKey", () => {
  it("隔离键回落到所属群", () => {
    expect(baseChatKey("onebot11:group:1049@bot:u77")).toBe("onebot11:group:1049@bot");
  });

  it("子运行键回落到父会话", () => {
    expect(baseChatKey("sub:dashboard:private:web:abc")).toBe("dashboard:private:web");
  });

  it("普通键原样返回", () => {
    expect(baseChatKey("onebot11:group:1049")).toBe("onebot11:group:1049");
    expect(baseChatKey("global")).toBe("global");
  });
});

describe("platformBadge", () => {
  it("已知平台取品牌标识", () => {
    expect(platformBadge("onebot11")).toEqual({ text: "QQ", color: "#12b7f5" });
  });

  it("未知平台取前两位与稳定颜色", () => {
    const badge = platformBadge("oopz");
    expect(badge.text).toBe("OO");
    expect(badge.color).toBe(platformBadge("oopz").color);
  });

  it("空平台给出占位", () => {
    expect(platformBadge("").text).toBe("?");
  });
});
