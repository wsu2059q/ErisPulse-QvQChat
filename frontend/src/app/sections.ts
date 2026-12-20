import { RULE_CATEGORIES } from "@/sections/settings/rules";
import type { IconName } from "@/ui/icons";

export interface PageDef {
  id: string;
  navKey: string;
  descKey: string;
  icon: IconName;
}

export interface SectionDef {
  id: "chat" | "agent" | "knowledge" | "observe" | "data" | "settings";
  navKey: string;
  icon: IconName;
  pages: PageDef[];
}

const RULE_PAGES: PageDef[] = RULE_CATEGORIES.map(({ id, navKey, descKey, icon }) => ({
  id,
  navKey,
  descKey,
  icon: icon as IconName,
}));

export const SECTIONS: SectionDef[] = [
  {
    id: "chat",
    navKey: "qvq.section.chat",
    icon: "message",
    pages: [],
  },
  {
    id: "agent",
    navKey: "qvq.section.agent",
    icon: "bot",
    pages: [
      { id: "models", navKey: "qvq.page.models", descKey: "models_desc", icon: "cpu" },
      { id: "personas", navKey: "nav_personas", descKey: "personas_desc", icon: "user" },
      { id: "skills", navKey: "nav_skills", descKey: "skills_desc", icon: "zap" },
      { id: "tools", navKey: "nav_tools", descKey: "tools_desc", icon: "wrench" },
      { id: "mcp", navKey: "nav_mcp", descKey: "mcp_desc", icon: "network" },
      { id: "extensions", navKey: "nav_extensions", descKey: "qvq.page.extensions.desc", icon: "blocks" },
      { id: "tasks", navKey: "nav_tasks", descKey: "tasks_desc", icon: "calendar" },
      { id: "triggers", navKey: "nav_triggers", descKey: "triggers_desc", icon: "bell" },
    ],
  },
  {
    id: "knowledge",
    navKey: "qvq.section.knowledge",
    icon: "library",
    pages: [
      { id: "memory", navKey: "nav_memory", descKey: "memory_desc", icon: "bulb" },
      { id: "knowledge", navKey: "nav_knowledge", descKey: "knowledge_desc", icon: "library" },
    ],
  },
  {
    id: "observe",
    navKey: "qvq.section.observe",
    icon: "activity",
    pages: [
      { id: "overview", navKey: "qvq.page.status", descKey: "qvq.page.status.desc", icon: "gauge" },
      { id: "runs", navKey: "qvq.page.runs", descKey: "qvq.page.runs.desc", icon: "activity" },
      { id: "usage", navKey: "nav_usage", descKey: "qvq.page.usage.desc", icon: "chart" },
      { id: "inbox", navKey: "nav_inbox", descKey: "qvq.page.inbox.desc", icon: "inbox" },
    ],
  },
  {
    id: "data",
    navKey: "qvq.section.data",
    icon: "database",
    pages: [
      { id: "sessions", navKey: "nav_sessions", descKey: "qvq.page.sessions.desc", icon: "users" },
      { id: "audit", navKey: "nav_audit", descKey: "audit_desc", icon: "shield" },
      { id: "storage", navKey: "qvq.page.storage", descKey: "qvq.page.storage.desc", icon: "archive" },
    ],
  },
  {
    id: "settings",
    navKey: "qvq.section.settings",
    icon: "settings",
    pages: [...RULE_PAGES, { id: "channels", navKey: "qvq.page.channels", descKey: "qvq.page.channels.desc", icon: "send" }],
  },
];

export function sectionOf(id: string): SectionDef | undefined {
  return SECTIONS.find((section) => section.id === id);
}
