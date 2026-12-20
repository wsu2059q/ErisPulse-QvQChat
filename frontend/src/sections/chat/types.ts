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

export interface A2uiSelectOption {
  label: string;
  value: string;
}

export interface A2uiField {
  type: "input" | "select" | "checkbox" | string;
  id: string;
  label?: string;
  placeholder?: string;
  value?: string;
  required?: boolean;
  multiline?: boolean;
  options?: A2uiSelectOption[];
  checked?: boolean;
}

export interface A2uiSubmit {
  label: string;
  prompt: string;
  variant?: string;
}

export interface A2uiTextNode {
  type: "text";
  text: string;
  variant?: string;
  tone?: string;
}

export interface A2uiBadgeNode {
  type: "badge";
  text: string;
  tone?: string;
}

export interface A2uiCardNode {
  type: "card";
  title?: string;
  subtitle?: string;
  children?: A2uiNode[];
}

export interface A2uiStackNode {
  type: "row" | "column";
  children?: A2uiNode[];
}

export interface A2uiDividerNode {
  type: "divider";
}

export interface A2uiImageNode {
  type: "image";
  src: string;
  alt?: string;
  height?: number;
}

export interface A2uiProgressNode {
  type: "progress";
  value: number;
  label?: string;
}

export interface A2uiTableNode {
  type: "table";
  columns: string[];
  rows: string[][];
  caption?: string;
}

export interface A2uiButtonNode {
  type: "button";
  label: string;
  prompt: string;
  variant?: string;
  disabled?: boolean;
}

export interface A2uiFormNode {
  type: "form";
  fields: A2uiField[];
  submit: A2uiSubmit;
}

export type A2uiNode =
  | A2uiCardNode
  | A2uiStackNode
  | A2uiTextNode
  | A2uiBadgeNode
  | A2uiDividerNode
  | A2uiImageNode
  | A2uiProgressNode
  | A2uiTableNode
  | A2uiButtonNode
  | A2uiFormNode;

export interface A2uiSurface {
  title?: string;
  components: A2uiNode[];
}

export interface MessageMeta {
  inject?: string[];
  a2ui?: A2uiSurface[];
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
  | { type: "tool"; start?: ToolStep; end?: ToolStep }
  | { type: "ui"; surface: A2uiSurface };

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
