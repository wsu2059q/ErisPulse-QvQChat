/** 会话键的组成 */
export interface ChatKeyParts {
  platform: string;
  detailType: string;
  /** 不含账户后缀与成员隔离后缀的目标 id */
  targetId: string;
  /** 账户隔离后缀（target@account），无则空串 */
  account: string;
  /** 群成员隔离后缀（…:u<成员>），无则空串 */
  member: string;
  /** 子运行键（sub:<会话键>:<编号>）的编号，非子运行键为空串 */
  subId: string;
}

interface Badge {
  text: string;
  color: string;
}

/** 已知平台的徽标短标识与品牌色 */
const KNOWN_BADGES: Record<string, Badge> = {
  dashboard: { text: "WEB", color: "#6b7f99" },
  discord: { text: "DC", color: "#5865f2" },
  dingtalk: { text: "DT", color: "#0089ff" },
  email: { text: "@", color: "#c94f7c" },
  feishu: { text: "FS", color: "#3370ff" },
  lark: { text: "FS", color: "#3370ff" },
  matrix: { text: "MX", color: "#0dbd8b" },
  onebot11: { text: "QQ", color: "#12b7f5" },
  qq: { text: "QQ", color: "#12b7f5" },
  snowluma: { text: "SL", color: "#7c6cf2" },
  telegram: { text: "TG", color: "#2aabee" },
  wechat: { text: "WX", color: "#07c160" },
  weixin: { text: "WX", color: "#07c160" },
  yunhu: { text: "YH", color: "#f5a623" },
};

const FALLBACK_COLOR = "#8a94a6";

/** 拆解 platform:detail_type:target[@account][…:u<成员>] 或 sub:<会话键>:<编号>；不是会话键返回 null */
export function parseChatKey(key: string): ChatKeyParts | null {
  let text = String(key ?? "");
  let subId = "";
  const sub = /^sub:handover:(.+):([^:]+)$/.exec(text) ?? /^sub:(.+):([^:]+)$/.exec(text);
  const parent = sub?.[1] ?? "";
  if (parent && isChatKey(parent)) {
    text = parent;
    subId = sub?.[2] ?? "";
  }
  const match = /^([^:]+):([^:]+):(.+)$/.exec(text);
  if (!match) return null;
  const platform = match[1] ?? "";
  const detailType = match[2] ?? "";
  let target = match[3] ?? "";
  let member = "";
  if (detailType === "group") {
    const isolated = /^(.*):u([^:]+)$/.exec(target);
    if (isolated) {
      target = isolated[1] ?? "";
      member = isolated[2] ?? "";
    }
  }
  let account = "";
  const at = target.lastIndexOf("@");
  if (at >= 0) {
    account = target.slice(at + 1);
    target = target.slice(0, at);
  }
  return { platform, detailType, targetId: target, account, member, subId };
}

function isChatKey(key: string): boolean {
  return /^([^:]+):([^:]+):(.+)$/.test(key) && !/^sub:/.test(key);
}

/** 键所属会话的键：去掉子运行包装与群成员隔离后缀；已是会话键时原样返回 */
export function baseChatKey(key: string): string {
  const parts = parseChatKey(key);
  if (!parts) return key;
  if (!parts.subId && !parts.member) return key;
  const suffix = parts.account ? `@${parts.account}` : "";
  return `${parts.platform}:${parts.detailType}:${parts.targetId}${suffix}`;
}

function hash(text: string): number {
  let value = 0;
  for (let i = 0; i < text.length; i += 1) value = (value * 31 + text.charCodeAt(i)) >>> 0;
  return value;
}

/** 平台徽标：已知平台取品牌标识，其余平台取名称前两位与哈希色 */
export function platformBadge(platform: string): Badge {
  const known = KNOWN_BADGES[platform.toLowerCase()];
  if (known) return known;
  if (!platform) return { text: "?", color: FALLBACK_COLOR };
  return {
    text: platform.slice(0, 2).toUpperCase(),
    color: `hsl(${hash(platform.toLowerCase()) % 360} 48% 56%)`,
  };
}
