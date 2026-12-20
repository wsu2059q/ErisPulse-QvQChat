import { api, isOk } from "@/api/client";
import { toast } from "@/app/toast";
import { saveDraft } from "@/sections/chat/store";
import { chatPath, navigate } from "./router";

/** 新建 Dashboard 会话并预填提示词，交给用户在对话页确认或继续补充 */
export async function startAssistantChat(prompt: string): Promise<boolean> {
  const data = await api<{ chat_key?: string }>("/api/qvq/sessions/create", "POST", {});
  if (!isOk(data) || !data.chat_key) {
    toast(String(data?.error ?? `HTTP ${data?.__http}`), "er");
    return false;
  }
  saveDraft(data.chat_key, prompt);
  navigate(chatPath(data.chat_key));
  return true;
}
