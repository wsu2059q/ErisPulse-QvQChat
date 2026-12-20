/** 设置页的规则类别：把后端的配置分组归并成界面类别 */
export interface RuleCategory {
  id: string;
  navKey: string;
  descKey: string;
  icon: string;
  /** 归入该类别的后端配置分组 */
  groups: string[];
}

export const RULE_CATEGORIES: RuleCategory[] = [
  { id: "model", navKey: "group_model", descKey: "qvq.rules.model.desc", icon: "cpu", groups: ["model"] },
  { id: "trigger", navKey: "group_trigger", descKey: "qvq.rules.trigger.desc", icon: "bell", groups: ["trigger"] },
  { id: "chat", navKey: "group_chat", descKey: "qvq.rules.chat.desc", icon: "message", groups: ["chat"] },
  {
    id: "humanize",
    navKey: "group_humanize",
    descKey: "qvq.rules.humanize.desc",
    icon: "smile",
    groups: ["humanize"],
  },
  { id: "tools", navKey: "group_tools", descKey: "qvq.rules.tools.desc", icon: "wrench", groups: ["tools", "mcp"] },
  { id: "eco", navKey: "qvq.rules.eco", descKey: "qvq.rules.eco.desc", icon: "plug", groups: ["eco"] },
  {
    id: "knowledge",
    navKey: "qvq.rules.knowledge",
    descKey: "qvq.rules.knowledge.desc",
    icon: "library",
    groups: ["memory", "kb"],
  },
  { id: "skills", navKey: "group_skills", descKey: "qvq.rules.skills.desc", icon: "zap", groups: ["skills"] },
  {
    id: "automation",
    navKey: "qvq.rules.automation",
    descKey: "qvq.rules.automation.desc",
    icon: "calendar",
    groups: ["task", "participation"],
  },
  { id: "usage", navKey: "group_usage", descKey: "qvq.rules.usage.desc", icon: "chart", groups: ["usage"] },
  {
    id: "security",
    navKey: "group_security",
    descKey: "qvq.rules.security.desc",
    icon: "lock",
    groups: ["security"],
  },
  { id: "access", navKey: "qvq.rules.access", descKey: "qvq.rules.access.desc", icon: "key", groups: ["access"] },
];

/** 不在任何规则类别里的后端分组，界面归入「其它」 */
export const UNCATEGORIZED_GROUP = "other";

export function ruleCategoryOf(id: string): RuleCategory | undefined {
  return RULE_CATEGORIES.find((category) => category.id === id);
}
