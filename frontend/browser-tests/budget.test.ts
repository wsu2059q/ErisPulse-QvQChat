import { expect, it, vi } from "vitest";
import { render } from "vitest-browser-vue";
import { reactive } from "vue";
import { setLang, t } from "@/i18n";
import BudgetSettings, { type BudgetForm } from "@/sections/chat/BudgetSettings.vue";
import "@/styles/tokens.css";
import "@/styles/base.css";
import "@/styles/ep.css";

vi.mock("@/api/client", () => ({ api: async () => ({ __http: 200,
  budget: { enabled: true, source: "global", preset: "economy", history_turns: 8, history_tokens: 2000, output_tokens: 800, behaviors: ["cheap_models", "keyword_memory"] },
  presets: { economy: ["cheap_models", "keyword_memory"], custom: [] },
  behaviors: ["cheap_models", "keyword_memory"],
}) }));

it("shows the effective policy and turns a checkbox change into a custom preset", async () => {
  setLang("en");
  const model = reactive<BudgetForm>({ budget_override: "", budget_profile: "", budget_behaviors: null, budget_history_turns: "", budget_history_tokens: "", budget_output_tokens: "" });
  const screen = await render(BudgetSettings, { props: { model, chatKey: "p:private:1" }, global: { config: { globalProperties: { $t: t } } } });
  await expect.element(screen.getByText(/Current effective policy/)).toBeInTheDocument();
  const keyword = screen.getByRole("checkbox", { name: "Use keyword memory retrieval instead of embeddings", exact: true });
  await expect.element(keyword).toBeChecked();
  await keyword.click();
  expect(model.budget_profile).toBe("custom");
  expect(model.budget_behaviors).toEqual(["cheap_models"]);
  await expect.element(keyword).not.toBeChecked();
});
