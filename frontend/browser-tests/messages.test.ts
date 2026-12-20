import { expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { defineComponent, h, ref } from "vue";
import { navigate, useRoute } from "@/app/router";
import MessageList from "@/sections/chat/MessageList.vue";
import MessageRow from "@/sections/chat/MessageRow.vue";
import { state } from "@/sections/chat/store";
import { setLang, t } from "@/i18n";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";
import "@/styles/md.css";

it("virtualizes long message history and can jump to an offscreen message", async () => {
  setLang("en");
  state.activeKey = "p:private:test";
  state.msgStart = 0;
  state.messages = Array.from({ length: 150 }, (_, index) => ({ role: "user", content: `Message ${index}: ${"variable height content ".repeat(index % 4 + 1)}` }));
  state.total = state.messages.length;
  state.sending = false;
  state.live = null;
  const thread = ref<InstanceType<typeof MessageList> | null>(null);
  const Harness = defineComponent(() => () => h(MessageList, { ref: thread }));
  const container = document.createElement("div");
  container.style.cssText = "height:500px;width:900px;display:flex;flex-direction:column";
  document.body.append(container);
  const screen = await render(Harness, { container, global: { config: { globalProperties: { $t: t } } } });
  await vi.waitFor(() => {
    const count = screen.container.querySelectorAll(".virtual-row").length;
    expect(count).toBeGreaterThan(0);
    expect(count).toBeLessThan(150);
  });
  await thread.value!.scrollToContext(0);
  await vi.waitFor(() => expect(screen.container.querySelector('[data-context-index="0"]')).not.toBeNull());
  state.messages[0]!.content = "Long message: " + "content ".repeat(800);
  await vi.waitFor(() => expect(screen.container.querySelectorAll(".virtual-row").length).toBeLessThan(150));
});

it("shows a loading animation while messages are being fetched", async () => {
  setLang("en");
  state.activeKey = "p:private:loading";
  state.messages = [];
  state.total = 0;
  state.msgStart = 0;
  state.sending = false;
  state.live = null;
  state.loadingMessages = true;
  const screen = await render(MessageList, { global: { config: { globalProperties: { $t: t } } } });
  const status = screen.getByRole("status");
  await expect.element(status).toBeInTheDocument();
  expect(status.element().textContent).toContain(t("chat_loading_messages"));
  expect(status.element().querySelectorAll(".thread-loading-line").length).toBe(7);
  expect(screen.container.querySelector(".thread-empty")).toBeNull();
  state.loadingMessages = false;
  await vi.waitFor(() => expect(screen.container.querySelector(".thread-loading")).toBeNull());

  state.activeKey = "";
  state.loadingSessions = true;
  await expect.element(screen.getByRole("status")).toBeInTheDocument();
  state.loadingSessions = false;
  state.activeKey = "p:private:loading";
  await vi.waitFor(() => expect(screen.container.querySelector(".thread-loading")).toBeNull());
});

it("strips a persisted sender label even when the nickname has parentheses", async () => {
  setLang("en");
  state.activeKey = "p:group:1";
  const message = {
    role: "user" as const,
    content: "看得惯好看（监督群主找工作.ver）(1948137407): [回复]@378097332 有事瞒着我们了",
    sender: "1948137407",
    sender_name: "看得惯好看（监督群主找工作.ver）",
  };
  const screen = await render(MessageRow, {
    props: { message, index: 0 },
    global: { config: { globalProperties: { $t: t } } },
  });
  await expect.element(screen.getByText("[回复]@378097332 有事瞒着我们了")).toBeInTheDocument();
  expect(screen.container.querySelector(".msg-speaker")?.textContent).toBe("看得惯好看（监督群主找工作.ver）");
  expect(screen.container.querySelector(".msg-plain")?.textContent).toBe("[回复]@378097332 有事瞒着我们了");
});

it("opens the run chain from an assistant message", async () => {
  setLang("en");
  navigate("/chat/p:private:test", true);
  state.activeKey = "p:private:test";
  const message = {
    role: "assistant" as const,
    content: "done",
    meta: { run_id: "run-123" },
  };
  const screen = await render(MessageRow, {
    props: { message, index: 0 },
    global: { config: { globalProperties: { $t: t } } },
  });
  screen.container.querySelector<HTMLButtonElement>(".msg-more")!.click();
  await vi.waitFor(() => {
    expect([...document.querySelectorAll<HTMLButtonElement>(".menu-item")]
      .some((button) => button.textContent?.includes(t("run_view_chain")))).toBe(true);
  });
  const item = [...document.querySelectorAll<HTMLButtonElement>(".menu-item")]
    .find((button) => button.textContent?.includes(t("run_view_chain")))!;
  item.click();
  expect(useRoute().section).toBe("observe");
  expect(useRoute().page).toBe("runs");
  expect(useRoute().param).toBe("run-123");
  navigate("/chat", true);
});

it("shows the run chain entry for assistant messages without a run id and falls back to the session chain", async () => {
  setLang("en");
  navigate("/chat/p:private:old", true);
  state.activeKey = "p:private:old";
  const message = {
    role: "assistant" as const,
    content: "old reply",
    ts: 1700000000,
  };
  const screen = await render(MessageRow, {
    props: { message, index: 0 },
    global: { config: { globalProperties: { $t: t } } },
  });
  screen.container.querySelector<HTMLButtonElement>(".msg-more")!.click();
  await vi.waitFor(() => {
    expect([...document.querySelectorAll<HTMLButtonElement>(".menu-item")]
      .some((button) => button.textContent?.includes(t("run_view_chain")))).toBe(true);
  });
  const item = [...document.querySelectorAll<HTMLButtonElement>(".menu-item")]
    .find((button) => button.textContent?.includes(t("run_view_chain")))!;
  item.click();
  expect(useRoute().section).toBe("observe");
  expect(useRoute().page).toBe("runs");
  expect(useRoute().param).toBe("session/p%3Aprivate%3Aold/at/1700000000");
  navigate("/chat", true);
});

it("renders other bot messages on the left with a bot marker and strips the bot label", async () => {
  setLang("en");
  state.activeKey = "p:group:1";
  const message = {
    role: "user" as const,
    content: "小eris(1325859446)[bot]: 收到，图片在查",
    sender: "1325859446",
    sender_name: "小eris",
    sender_is_bot: true,
    ts: 1700000100,
  };
  const screen = await render(MessageRow, {
    props: { message, index: 0 },
    global: { config: { globalProperties: { $t: t } } },
  });
  await expect.element(screen.getByText("收到，图片在查")).toBeInTheDocument();
  const row = screen.container.querySelector<HTMLElement>(".msg.is-bot")!;
  expect(row).not.toBeNull();
  expect(row.classList.contains("user")).toBe(true);
  expect(row.querySelector(".msg-plain")?.textContent).toBe("收到，图片在查");
  expect(row.querySelector(".msg-source")?.textContent).toBe(t("chat_bot_sender"));
  expect(["flex-start", "flow-start"]).toContain(getComputedStyle(row).alignItems);
  expect(getComputedStyle(row.querySelector<HTMLElement>(".msg-bubble")!).backgroundColor).not.toBe("rgb(63, 134, 255)");
});
