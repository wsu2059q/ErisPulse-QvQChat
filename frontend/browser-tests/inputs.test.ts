import { expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { defineComponent, h, ref } from "vue";
import { setLang, t } from "@/i18n";
import TagInput from "@/ui/TagInput.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

it("shows selectable candidates and accepts custom wildcard entries", async () => {
  setLang("en");
  const model = ref<string[]>([]);
  const Harness = defineComponent(() => () => h(TagInput, {
    modelValue: model.value,
    options: ["eco_search", "mcp_fetch"],
    placeholder: "Pick tools",
    ariaLabel: "Tools",
    "onUpdate:modelValue": (value: string[]) => { model.value = value; },
  }));
  const screen = await render(Harness, { global: { config: { globalProperties: { $t: t } } } });
  await screen.getByRole("button", { name: "eco_search", exact: true }).click();
  await vi.waitFor(() => expect(model.value).toEqual(["eco_search"]));
  await screen.getByRole("textbox", { name: "Tools", exact: true }).fill("eco_*");
  await screen.getByRole("button", { name: "Add", exact: true }).click();
  await vi.waitFor(() => expect(model.value).toEqual(["eco_search", "eco_*"]));
  expect(screen.container.querySelectorAll(".tag-chip").length).toBe(2);
});
