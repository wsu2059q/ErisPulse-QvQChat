import type { A2uiField } from "./types";

export type FormValues = Record<string, string | boolean>;

/** 根据字段声明初始化表单值 */
export function formValues(fields: A2uiField[] | undefined): FormValues {
  const values: FormValues = {};
  for (const field of fields ?? []) {
    if (field.type === "checkbox") {
      values[field.id] = Boolean(field.checked);
    } else if (field.type === "select") {
      const options = field.options ?? [];
      values[field.id] = String(field.value || options[0]?.value || "");
    } else {
      values[field.id] = String(field.value ?? "");
    }
  }
  return values;
}

/** 返回第一个未填写的必填字段；全部满足时为 null */
export function missingRequired(fields: A2uiField[] | undefined, values: FormValues): A2uiField | null {
  for (const field of fields ?? []) {
    if (!field.required || field.type === "checkbox") continue;
    const value = values[field.id];
    if (typeof value === "string" && value.trim()) continue;
    return field;
  }
  return null;
}

/** 把 submit.prompt 中的 {{field_id}} 占位符替换为当前表单值 */
export function renderActionPrompt(
  template: string,
  fields: A2uiField[] | undefined,
  values: FormValues,
): string {
  const allowed = new Set((fields ?? []).map((field) => field.id));
  return String(template ?? "")
    .replace(/\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}/g, (_match, name: string) => {
      if (!allowed.has(name)) return "";
      const value = values[name];
      if (typeof value === "boolean") return value ? "true" : "false";
      return value === undefined || value === null ? "" : String(value);
    })
    .trim();
}
