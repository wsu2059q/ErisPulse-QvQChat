import { describe, expect, it } from "vitest";

import { parseData, readSse } from "./stream";

function response(chunks: string[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  return new Response(body, { status: 200 });
}

describe("readSse", () => {
  it("按空行切块，解析 event 与 data", async () => {
    const events: Array<{ event: string; data: string }> = [];
    await readSse(response(['event: delta\ndata: {"t":"a"}\n\n', 'event: done\ndata: {"reply":"a"}\n\n']), (event) => events.push(event));
    expect(events).toEqual([
      { event: "delta", data: '{"t":"a"}' },
      { event: "done", data: '{"reply":"a"}' },
    ]);
  });

  it("跨块的半截事件不丢失", async () => {
    const events: string[] = [];
    await readSse(response(["event: delta\ndata: {\"t\":\"ab", 'c\"}\n\nevent: end\ndata: {}\n\n']), (event) => events.push(event.data));
    expect(events).toEqual(['{"t":"abc"}', "{}"]);
  });

  it("忽略保活注释行，未写 event 时为 message", async () => {
    const events: Array<{ event: string; data: string }> = [];
    await readSse(response([": ping\n\n", "data: x\n\n"]), (event) => events.push(event));
    expect(events).toEqual([{ event: "message", data: "x" }]);
  });

  it("多行 data 以换行拼接", async () => {
    const events: string[] = [];
    await readSse(response(["data: a\ndata: b\n\n"]), (event) => events.push(event.data));
    expect(events).toEqual(["a\nb"]);
  });

  it("CRLF 分隔与结尾无空行的块都能解析", async () => {
    const events: string[] = [];
    await readSse(response(["data: a\r\n\r\ndata: b\r\n\r\n", "data: c\r\n\r\n"]), (event) => events.push(event.data));
    expect(events).toEqual(["a", "b", "c"]);
  });

  it("非 2xx 响应抛出状态码", async () => {
    await expect(readSse(new Response("", { status: 409 }), () => {})).rejects.toThrow("HTTP 409");
  });
});

describe("parseData", () => {
  it("JSON 对象原样返回，其余为空对象", () => {
    expect(parseData('{"a":1}')).toEqual({ a: 1 });
    expect(parseData("[1]")).toEqual({});
    expect(parseData("null")).toEqual({});
    expect(parseData("not json")).toEqual({});
  });
});
