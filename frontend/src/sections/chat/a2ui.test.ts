import { describe, expect, it } from "vitest";

import { formValues, missingRequired, renderActionPrompt } from "./a2ui";
import type { A2uiField } from "./types";

describe("A2UI form helpers", () => {
  const fields: A2uiField[] = [
    { type: "input", id: "city", label: "城市", required: true },
    { type: "select", id: "unit", options: [{ label: "C", value: "C" }, { label: "F", value: "F" }], value: "F" },
    { type: "checkbox", id: "detail", checked: true },
  ];

  it("initializes defaults", () => {
    expect(formValues(fields)).toEqual({ city: "", unit: "F", detail: true });
  });

  it("finds missing required fields", () => {
    expect(missingRequired(fields, { city: "", unit: "F", detail: true })?.id).toBe("city");
    expect(missingRequired(fields, { city: "北京", unit: "F", detail: true })).toBeNull();
  });

  it("renders only declared field placeholders", () => {
    const values = { city: "北京", unit: "F", detail: true };
    expect(renderActionPrompt("查询 {{city}}，单位 {{ unit }}，详细 {{detail}}，未知 {{x}}", fields, values)).toBe(
      "查询 北京，单位 F，详细 true，未知",
    );
  });
});
