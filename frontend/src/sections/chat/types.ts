export interface SessionPolicy {
  muted?: boolean;
  low_token?: boolean;
  priority?: string;
  session_budget?: number;
  full_access?: boolean;
  [key: string]: unknown;
}

export interface SessionUi {
  density?: string;
  model?: string;
  effort?: string;
  trigger_mode?: string;
}

export interface Session {
  chat_key: string;
  platform: string;
  detail_type: string;
  target_id: string;
  name: string;
  persona: string;
  turns: number;
  updated: number;
  preview?: string;
  pinned?: boolean;
  archived?: boolean;
  listen_off?: boolean;
  ui?: SessionUi;
  members?: string[];
  sources?: string[];
  manual?: boolean;
  policy?: SessionPolicy;
  kind?: "sub" | "handover";
  sub_of?: string;
  live?: boolean;
  snippet?: string;
}

export interface ToolStep {
  tool?: string;
  name?: string;
  arguments?: string;
  output?: string;
  ms?: number;
  step_id?: string;
  span_id?: string;
  run_id?: string;
  origin?: string;
  owner?: string;
  duplicate?: boolean;
  error?: boolean;
}

export interface Round {
  think?: string;
  text?: string;
  tools?: ToolStep[];
}

export interface Attachment {
  name: string;
  mime?: string;
  data: string;
  image?: boolean;
}

export interface MessageMeta {
  inject?: string[];
  model?: string;
  run_id?: string;
  usage?: { prompt_tokens?: number; completion_tokens?: number; total_tokens?: number };
  [key: string]: unknown;
}

export interface MessageHit {
  index: number;
  role: string;
  ts?: number;
  snippet: string;
  match: string;
}

export interface MessageSearchResponse {
  chat_key: string;
  query: string;
  hits?: MessageHit[];
  total?: number;
}

export interface Message {
  role: "user" | "assistant";
  content: string;
  ts?: number;
  sender?: string;
  sender_name?: string;
  sender_is_bot?: boolean;
  atts?: Attachment[];
  meta?: MessageMeta;
  rounds?: Round[];
  trace?: ToolStep[];
}

export interface AccountOverview {
  account: string;
  platforms?: string[];
  sessions?: number;
  persona?: string;
}

export interface AccountsInfo {
  adapters?: string[];
  accounts?: AccountOverview[];
  display_names?: Record<string, string>;
}

export interface SessionsResponse {
  sessions?: Session[];
  total?: number;
  accounts?: AccountsInfo;
  ui_defaults?: SessionUi;
}

export interface MessagesResponse {
  messages?: Message[];
  total?: number;
  start?: number;
}

export interface ModelEntry {
  id: string;
  label?: string;
  context_length?: number;
  capabilities?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface PersonaEntry {
  id: string;
  name: string;
  [key: string]: unknown;
}

export interface SkillEntry {
  name: string;
  description?: string;
  [key: string]: unknown;
}

export interface ToolEntry {
  name: string;
  description?: string;
  origin?: string;
  [key: string]: unknown;
}

export interface TodoEntry {
  id: string;
  content: string;
  status: "pending" | "in_progress" | "completed" | string;
  due_at?: number;
  assignee?: string;
  reminder_task_id?: string;
}

export interface HandoverState {
  active: boolean;
  sub_key?: string;
  setup?: string;
  turns?: number;
  max_turns?: number;
  model?: string;
  listen?: string;
  started?: number;
}

export type LiveSegment =
  | { type: "text"; text: string }
  | { type: "think"; text: string }
  | { type: "tool"; start?: ToolStep; end?: ToolStep };

export interface LiveStreamState {
  segments: LiveSegment[];
  reasoning: string;
  text: string;
  status: string;
}

export interface QueueItem {
  key: string;
  text: string;
  atts: Attachment[];
}

export interface Draft {
  text: string;
  atts: Attachment[];
}
