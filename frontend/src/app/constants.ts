/** 前端行为参数：轮询间隔、节流时长、尺寸与阈值 */

export const TOAST_MS = 4000;
/** 内嵌时重新读取宿主主题的间隔 */
export const THEME_MIRROR_INTERVAL_MS = 2000;

export const SESSION_POLL_MS = 12000;
export const TODO_POLL_MS = 4000;
export const LIVE_POLL_MS = 1500;
export const LIVE_SSE_STALE_MS = 2500;

/** 运维页（运行/概览）的刷新轮询间隔 */
export const OPS_POLL_MS = 5000;

/** 导出任务面板的进度轮询间隔 */
export const EXPORT_POLL_MS = 800;
export const DOWNLOAD_URL_TTL_MS = 60_000;
export const AUTH_PROBE_TIMEOUT_MS = 5000;
export const EVENT_RECONNECT_MS = 1000;
export const EVENT_RECONNECT_MAX_MS = 30_000;
export const EVENT_STREAM_STALE_MS = 45_000;
export const QUERY_STALE_MS = 30_000;
export const QUERY_CACHE_MS = 300_000;
export const RUN_NODE_PREVIEW_CHARS = 96;
/** 运行页左侧运行列表每批展示条数 */
export const RUN_LIST_BATCH = 15;
/** 运行页会话链路每批展示条数（按时间取最近批次） */
export const RUN_CHAIN_BATCH = 8;
export const MESSAGE_ESTIMATE_HEIGHT_PX = 180;
export const MESSAGE_VIRTUAL_OVERSCAN = 6;
export const MESSAGE_HIGHLIGHT_MS = 1800;
export const PROVIDER_KEYS_MAX = 16;

export const SEARCH_DEBOUNCE_MS = 300;
export const DRAFT_DEBOUNCE_MS = 400;

export const MESSAGES_PAGE_SIZE = 40;
export const SESSIONS_LIMIT = 200;
/** 侧栏「最近」与「试聊」分组各自最多列出的会话数，其余在会话管理页查看 */
export const SIDEBAR_SESSION_LIMIT = 5;
export const COMPOSER_MAX_HEIGHT_PX = 200;
export const ATTACHMENT_MAX_BYTES = 5 * 1024 * 1024;
export const QUOTE_PREVIEW_CHARS = 80;

export const BOTTOM_THRESHOLD_PX = 60;
export const LOAD_MORE_TOP_PX = 60;
export const LOAD_MORE_MIN_OVERFLOW_PX = 120;

export const MESSAGE_GROUP_GAP_SECS = 600;

/** 触屏长按消息呼出操作菜单的时长 */
export const LONG_PRESS_MS = 450;
/** 长按期间手指移动超过该距离即取消 */
export const LONG_PRESS_SLOP_PX = 10;

export const INBOX_PAGE_SIZE = 200;

/** 窄屏布局的断点；样式表里的同名断点写在各组件的 media 查询中 */
export const NARROW_BREAKPOINT_PX = 860;

/** 设置项标题从说明里截取时的最大长度（字符） */
export const RULE_TITLE_MAX_CHARS = 24;
/** 设置项提示语的行内截断长度，超出部分收进「详情」 */
export const RULE_HINT_MAX_CHARS = 80;
/** 下拉选项超过该数量时启用搜索 */
export const SELECT_SEARCH_THRESHOLD = 8;
