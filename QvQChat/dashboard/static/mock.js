/* QvQChat 面板演示 mock 层：拦截 fetch，返回内置假数据；
 * 对话走脚本化 SSE（思考流 → 工具调用 → 分段正文），按用户消息关键词选择场景。
 * 纯静态可用：demo/index.html 双击（file://）或任意静态托管（wrangler pages）即可演示。
 */
(function () {
  'use strict';

  // 演示态标记：前端据此跳过没有后端支撑的资源请求（如模型提供商 logo）
  window.__QVQ_MOCK__ = true;

  var NOW = Math.floor(Date.now() / 1000);
  function r(min, max) { return Math.floor(Math.random() * (max - min + 1)) + min; }
  function pick(arr) { return arr[r(0, arr.length - 1)]; }

  function json(data, status) {
    return Promise.resolve(new Response(JSON.stringify(data), {
      status: status || 200,
      headers: { "Content-Type": "application/json" },
    }));
  }

  function originLabel(origin) {
    var labels = { builtin: "内置", skill: "技能", eco: "生态", mcp: "MCP", ext: "扩展", module: "模块" };
    return labels[origin] || origin || "内置";
  }

  /* ---------------- 基础数据 ---------------- */

  var VERSION = "5.0.0-demo";

  function dayKey(offset) {
    var d = new Date(NOW * 1000 - offset * 86400000);
    return d.toISOString().slice(0, 10);
  }
  var usageDays = [];
  var SANDBOX_N = 0;
  [4.1, 12.7, 18.5, 0.3, 0.2, 0.1, 0.26, 0, 0, 0, 0, 0, 0.4, 1.1].forEach(function (m, i) {
    var toks = Math.round(m * 1e6);
    var entry = { date: dayKey(13 - i), tokens: toks, calls: Math.round(m * 47) };
    if (toks > 0) {
      entry.by_model = {
        "deepseek:deepseek-chat": { tokens: Math.round(toks * 0.62), in: Math.round(toks * 0.5), out: Math.round(toks * 0.12) },
        "deepseek:deepseek-reasoner": { tokens: Math.round(toks * 0.26), in: Math.round(toks * 0.2), out: Math.round(toks * 0.06) },
        "siliconflow:Qwen/Qwen2.5-72B-Instruct": { tokens: Math.round(toks * 0.12), in: Math.round(toks * 0.09), out: Math.round(toks * 0.03) },
      };
      entry.by_chat = {
        "onebot11:group:1049": Math.round(toks * 0.44),
        "onebot11:private:643319481": Math.round(toks * 0.27),
        "onebot11:group:8871": Math.round(toks * 0.16),
        "dashboard:private:web": Math.round(toks * 0.13),
      };
      entry.by_origin = {
        chat: { tokens: Math.round(toks * 0.68), calls: Math.round(m * 33) },
        dashboard: { tokens: Math.round(toks * 0.14), calls: Math.round(m * 7) },
        task: { tokens: Math.round(toks * 0.09), calls: Math.round(m * 4) },
        proactive: { tokens: Math.round(toks * 0.06), calls: Math.round(m * 2) },
        subagent: { tokens: Math.round(toks * 0.03), calls: Math.round(m * 1) },
      };
      entry.by_user = { "643319481": Math.round(toks * 0.3), "1049 群": Math.round(toks * 0.45) };
    }
    usageDays.push(entry);
  });
  var usageFlow = [
    { ts: NOW - 300, chat_key: "onebot11:group:1049", origin: "chat", model: "deepseek:deepseek-chat", in: 8210, out: 1282 },
    { ts: NOW - 900, chat_key: "dashboard:private:web", origin: "dashboard", model: "deepseek:deepseek-chat", in: 6900, out: 1617 },
    { ts: NOW - 2600, chat_key: "onebot11:private:643319481", origin: "chat", model: "deepseek:deepseek-reasoner", in: 12010, out: 3220 },
    { ts: NOW - 4200, chat_key: "onebot11:group:8871", origin: "chat", model: "siliconflow:Qwen/Qwen2.5-72B-Instruct", in: 5210, out: 1100 },
    { ts: NOW - 5400, chat_key: "onebot11:group:1049", origin: "task", model: "deepseek:deepseek-chat", in: 1500, out: 620 },
    { ts: NOW - 6600, chat_key: "onebot11:group:1049", origin: "subagent", model: "deepseek:deepseek-chat", in: 4300, out: 810 },
    { ts: NOW - 8000, chat_key: "onebot11:group:2210", origin: "proactive", model: "deepseek:deepseek-chat", in: 2600, out: 390 },
  ];

  var CONFIG_DRAFT = {
    bot_name: "小喵", language: "zh-CN", daily_token_limit: 10000000,
    trigger_mode: "follow", max_tool_rounds: 50, tool_select: "auto",
    tool_select_threshold: 50, reply_split: "paragraph", typing_speed: 1.0,
    handover_enabled: true, multi_agent: true, trust_agent: false,
    security_level: "standard", memory_enabled: true, audit_limit: 5000,
  };

  var CONFIG_FIELDS = [
    ["bot_name", "bot 名字（人格自我介绍用）", "text", "chat", 1],
    ["language", "界面与回复语言", "select", "chat", 2, ["zh-CN", "zh-TW", "en", "ja", "ru"]],
    ["trigger_mode", "群聊触发方式", "select", "chat", 3, ["follow", "all", "at_only", "lurk", "off"]],
    ["reply_split", "长回复分段投递", "select", "chat", 4, ["paragraph", "off"]],
    ["typing_speed", "分段打字速度倍率", "number", "chat", 5],
    ["max_tool_rounds", "单回合工具轮数上限", "number", "tools", 1],
    ["multi_agent", "多智能体（spawn_agent 后台派单）", "switch", "tools", 2],
    ["subjob_timeout", "后台子智能体超时秒数", "number", "tools", 3],
    ["tool_select", "动态工具注入", "select", "tools", 1, ["auto", "on", "off"]],
    ["tool_select_threshold", "注入触发工具数阈值", "number", "tools", 2],
    ["trust_agent", "完全信任（跳过危险操作确认）", "switch", "security", 1, null, true],
    ["security_level", "run_command 安全级别", "select", "security", 2, ["strict", "standard", "permissive"]],
    ["handover_enabled", "会话让渡（角色扮演切换）", "switch", "chat", 6],
    ["memory_enabled", "跨会话记忆", "switch", "chat", 7],
    ["daily_token_limit", "日 token 限额", "number", "chat", 8],
    ["audit_limit", "审计留存条数", "number", "security", 3],
  ].map(function (f) {
    return {
      key: f[0], description: f[1], widget: f[2], group: f[3], order: f[4],
      choices: f[5] || null, dangerous: !!f[6], value: CONFIG_DRAFT[f[0]],
    };
  });
  var CONFIG_GROUPS = [{ id: "model" }, { id: "chat" }, { id: "tools" }, { id: "security" }];
  var CONFIG_OVERRIDES = {};

  function configPayload() {
    var source = null;
    var lang = "zh-CN";
    try {
      lang = localStorage.getItem("qvq_lang") || "";
    } catch (e) { /* 忽略 */ }
    if (!lang) {
      var nav = String((navigator && navigator.language) || "zh-CN").toLowerCase();
      if (nav.indexOf("zh") === 0) lang = (nav.indexOf("tw") >= 0 || nav.indexOf("hk") >= 0) ? "zh-TW" : "zh-CN";
      else if (nav.indexOf("ja") === 0) lang = "ja";
      else if (nav.indexOf("ru") === 0) lang = "ru";
      else lang = "en";
    }
    if (window.GENERATED_CONFIG_BY_LANG) source = window.GENERATED_CONFIG_BY_LANG[lang] || window.GENERATED_CONFIG_BY_LANG["zh-CN"] || null;
    if (!source) source = window.GENERATED_CONFIG || null;
    if (!source) source = { fields: CONFIG_FIELDS, groups: CONFIG_GROUPS };
    return {
      fields: (source.fields || []).map(function (field) {
        return Object.assign({}, field, Object.prototype.hasOwnProperty.call(CONFIG_OVERRIDES, field.key)
          ? { value: CONFIG_OVERRIDES[field.key] } : {});
      }),
      groups: source.groups || CONFIG_GROUPS,
    };
  }

  var PROVIDERS = [
    { id: "deepseek", name: "DeepSeek", base_url: "https://api.deepseek.com/v1", api_key_masked: "********c3f9", enabled: true, models: [
      { id: "deepseek-chat", tool_call: true, context_length: 65536, cost: { input: 0.27, output: 1.1 } },
      { id: "deepseek-reasoner", reasoning: true, tool_call: true, context_length: 65536, cost: { input: 0.55, output: 2.19 } },
    ] },
    { id: "siliconflow", name: "SiliconFlow", base_url: "https://api.siliconflow.cn/v1", api_key_masked: "********8a21", enabled: true, models: [
      { id: "Qwen/Qwen2.5-72B-Instruct", tool_call: true, context_length: 32768 },
      { id: "deepseek-ai/DeepSeek-V3", tool_call: true, context_length: 65536 },
      { id: "Qwen/Qwen2.5-VL-72B-Instruct", vision: true, context_length: 32768 },
    ] },
    { id: "openai", name: "OpenAI", base_url: "https://api.openai.com/v1", api_key_masked: "", enabled: false, models: [] },
  ];
  var CHAIN = [
    { provider: "deepseek", model: { id: "deepseek-chat", context_length: 128000, max_output_tokens: 8192 } },
    { provider: "deepseek", model: { id: "deepseek-reasoner", context_length: 128000, max_output_tokens: 65536 } },
    { provider: "siliconflow", model: { id: "Qwen/Qwen2.5-72B-Instruct", context_length: 32768, max_output_tokens: 16384 } },
  ];
  /* 可写状态：默认模型（POST /config 持久）与熔断冷却（POST /breakers/reset 移除，演示重置反馈） */
  var DEFAULT_MODEL = "deepseek:deepseek-chat";
  var BREAKERS = [{ model: "siliconflow:Qwen/Qwen2.5-72B-Instruct", reason: "timeout", retry_at: NOW + 180 }];

  var PERSONAS = [
    {
      id: "sakura", name: "小樱", nickname: "小樱", owner_title: "主人", avatar: "",
      system: "你正以小樱的身份发言：元气猫娘，语气活泼，技术问题先给结论再解释，不堆砌客套话。",
      opening: ["喵～今天也要元气满满！", "主人来得正好，本喵刚整理完笔记。"],
      tools: null, prefill: "", builtin: true, modified: false,
      style: { emoji_density: "medium", verbosity: "balanced", formality: "casual" },
      examples: [{ user: "在吗", assistant: "在呀喵～有什么事直接说。" }],
      banned_words: [], catchphrases: ["喵～", "本喵"], temperature: 0.8, max_tokens: null,
    },
    {
      id: "helper", name: "助手", nickname: "助手", owner_title: "用户", avatar: "",
      system: "你是简洁高效的助手，先给结论和可执行步骤，语气中性直接，不夸张、不卖萌。",
      opening: ["你好，需要我做什么？", "请直接说目标或贴报错。"],
      tools: null, prefill: "", builtin: true, modified: false,
      style: { emoji_density: "low", verbosity: "concise", formality: "neutral" },
      examples: [{ user: "总结这段日志", assistant: "结论：连接超时。下一步：检查代理与 DNS。" }],
      banned_words: [], catchphrases: [], temperature: 0.3, max_tokens: null,
    },
  ];
  var BINDINGS = {
    "snowluma:private:2694611137": "sakura",
    "onebot11:group:1049": "helper",
    "@default": "sakura",
    "@web": "helper",
    "yunhu:*": "helper",
  };

  var SKILLS = [
    { name: "weekly", description: "抓取仓库动态汇总成周报", source: "dashboard", enabled: true, path: "skills/weekly.md",
      body: "# 周报生成\n\n1. 汇总本周仓库提交、Issue 与发布记录\n2. 按项目归类为进展、风险、下周计划\n3. 输出简洁的 Markdown 周报" },
    { name: "rename", description: "按序号批量重命名文件", source: "dashboard", enabled: true, path: "skills/rename.md",
      body: "# 批量重命名\n\n按目录内文件名排序，使用前缀与三位序号重命名，并保留原扩展名。" },
    { name: "stalker", description: "监控发布源并推送", source: "module", enabled: false, path: "skills/stalker.md",
      body: "# 追更速报\n\n定时检查订阅的发布源，只在新条目出现时整理摘要并推送到会话。" },
  ];

  var TOOLS = [
    ["send_message", "发送平台消息", "builtin", { type: "object", properties: { text: { type: "string", description: "消息正文（Markdown）" }, target: { type: "string", description: "可选：目标会话 chat_key，缺省发当前会话" } }, required: ["text"] }], ["run_command", "执行 shell 命令", "builtin"],
    ["run_python", "执行 Python 代码", "builtin"], ["web_search", "联网搜索", "builtin", { type: "object", properties: { query: { type: "string", description: "搜索关键词" }, top_k: { type: "integer", description: "返回条数（默认 3）" } }, required: ["query"] }],
    ["web_fetch", "抓取网页正文", "builtin"], ["knowledge_search", "知识库检索", "builtin"],
    ["memory_write", "写入长期记忆", "builtin"], ["todo_write", "维护任务清单", "builtin"],
    ["spawn_agent", "派发后台子智能体", "builtin"], ["handover_session", "会话让渡（角色扮演）", "builtin"],
    ["schedule_create", "创建定时任务", "builtin"], ["image_gen", "生成图片", "skill"],
    ["stalker_check", "检查发布源更新", "skill"], ["search_erispulse_docs", "框架文档检索", "builtin"],
    ["eco_QvQMemes_send_sticker", "发送表情包", "eco", { type: "object", properties: { name: { type: "string", description: "表情包名称" } }, required: ["name"] }],
    ["eco_QvQStalker_check_source", "检查发布源更新", "eco"],
    ["mcp_docs_search", "检索 MCP 文档", "mcp", { type: "object", properties: { q: { type: "string", description: "检索词" } }, required: ["q"] }],
    ["mcp_repo_list", "列出 MCP 仓库", "mcp"],
  ].map(function (t) {
    return { name: t[0], label: t[1], origin: t[2], origin_label: originLabel(t[2]), description: t[1] + "。", danger: t[0] === "run_command" || t[0] === "run_python",
             access: ["send_message", "eco_QvQMemes_send_sticker", "mcp_docs_search", "knowledge_search", "memory_write"].indexOf(t[0]) >= 0 ? "safe" : "admin",
             parameters: t[3] || { type: "object", properties: {}, required: [] } };
  });

  var SESSIONS = [
    { chat_key: "onebot11:group:1049", name: "ErisPulse 丨 喵之领域已展开", turns: 128, updated: NOW - 320, detail_type: "group", pinned: true, archived: false, platform: "onebot11", members: ["*"], sources: [], policy: { muted: false, low_token: false, priority: "normal", session_budget: 0 }, ui: {} },
    { chat_key: "onebot11:private:643319481", name: "小樱", turns: 76, updated: NOW - 2600, detail_type: "private", pinned: false, archived: false, platform: "onebot11", members: [], sources: [], policy: { muted: false, low_token: true, priority: "high", session_budget: 20000 }, ui: {} },
    { chat_key: "dashboard:private:web", name: "网页对话", turns: 12, updated: NOW - 1800, detail_type: "private", pinned: false, archived: false, platform: "dashboard", members: [], sources: [], policy: { muted: false, low_token: false, priority: "normal", session_budget: 0 }, ui: {} },
    { chat_key: "onebot11:group:8871", name: "开发组", turns: 41, updated: NOW - 86400, detail_type: "group", pinned: false, archived: false, platform: "onebot11", members: [], sources: [], policy: { muted: true, low_token: false, priority: "low", session_budget: 0 }, ui: {} },
    { chat_key: "onebot11:group:2210", name: "闲聊灌水区", turns: 19, updated: NOW - 86400 * 9, detail_type: "group", pinned: false, archived: true, platform: "onebot11", members: [], sources: [], policy: { muted: false, low_token: false, priority: "normal", session_budget: 5000 }, ui: {} },
    { chat_key: "onebot11:group:3301@SnowOvO", name: "语音房闲聊", turns: 8, updated: NOW - 7200, detail_type: "group", pinned: false, archived: false, platform: "onebot11", members: [], sources: [], policy: { muted: false, low_token: false, priority: "normal", session_budget: 0 }, ui: {} },
    { chat_key: "yunhu:private:740318@小喵", name: "云湖私聊-陈哥", turns: 5, updated: NOW - 5400, detail_type: "private", pinned: false, archived: false, platform: "yunhu", members: [], sources: [], policy: { muted: false, low_token: false, priority: "normal", session_budget: 0 }, ui: {} },
  ];

  /* 多账户页：适配器（运行中/已停用折叠演示 + 平台级人格绑定）+ 账户（平台/会话数/人格绑定） */
  var ADAPTERS = [
    { platform: "onebot11", status: "started", enabled: true, persona: "", bots: [
      { id: "3864258723", status: "online", last_active: NOW - 35, nickname: "小喵" },
    ] },
    { platform: "yunhu", status: "started", enabled: true, persona: "helper", bots: [
      { id: "740318", status: "online", last_active: NOW - 62, nickname: "小喵" },
    ] },
    { platform: "oopz", status: "started", enabled: true, persona: "", bots: [
      { id: "9f8e2c1d", status: "online", last_active: NOW - 240, nickname: "SnowOvO" },
    ] },
    { platform: "qqbot", status: "", enabled: false, persona: "", bots: [] },
    { platform: "telegram", status: "", enabled: false, persona: "", bots: [] },
  ];
  var MOCK_ACCOUNTS = [
    { account: "小喵", platforms: ["onebot11", "yunhu"], sessions: 5, persona: "sakura", enabled: true },
    { account: "web", platforms: ["dashboard"], sessions: 1, persona: "helper", enabled: true },
    { account: "SnowOvO", platforms: ["oopz"], sessions: 2, persona: "", enabled: true },
    { account: "legacy", platforms: ["telegram"], sessions: 3, persona: "", enabled: true },
  ];
  var IDENTITY_MAP = {
    "onebot11:private:512777": "onebot11:private:643319481",
  };
  var IDENTITY_SUGGESTIONS = [
    { source: "qq:private:643319481", target: "onebot11:private:643319481", detail: "private:643319481" },
    { source: "telegram:group:1049", target: "onebot11:group:1049", detail: "group:1049" },
  ];

  var ROUNDS_PING = [
    { text: "收到，这就去测喵。", tools: [] },
    { text: "容器里没 ping 命令，换个方式测连通性。", tools: [
      { tool: "run_command", origin: "builtin", arguments: "curl -o /dev/null -s -w \"DNS:%{time_namelookup} TCP:%{time_connect}\" https://bilibili.com", output: "DNS:0.004 TCP:0.027\nHTTP/2 200", ms: 4 },
    ] },
    { text: "B 站通的，状态很健康喵：\n\n- **DNS** 114.230.222.142，10ms\n- **TCP** 27ms，TLS 39ms，总连接 76ms\n- **HTTP** 200，首字节 164ms\n\n全程不到 0.2 秒，头发丝都测不到卡。", tools: [
      { tool: "run_python", origin: "builtin", arguments: "import urllib.request\nprint(urllib.request.urlopen(\"https://bilibili.com\").status)", output: "200", ms: 429 },
    ] },
  ];
  var MESSAGES = {
    "dashboard:private:web": [
      { role: "user", content: "ping一下bilibili", ts: NOW - 86400 * 2 },
      { role: "user", content: "帮我写个批量重命名的小脚本", ts: NOW - 3600 },
      { role: "assistant", content: "", rounds: ROUNDS_PING, ts: NOW - 3500, meta: { model: "deepseek:deepseek-chat", run_id: "demo-main", usage: { prompt_tokens: 8421, completion_tokens: 96, total_tokens: 8517 } } },
      { role: "assistant", content: "好喵，给你个常用的：批量重命名文件小脚本。\n\n```python\nimport os\n\ndef batch_rename(folder, prefix=\"file_\", ext_filter=None):\n    files = sorted(os.listdir(folder))\n    for i, name in enumerate(files, 1):\n        path = os.path.join(folder, name)\n        if not os.path.isfile(path):\n            continue\n        ext = os.path.splitext(name)[1]\n        os.rename(path, os.path.join(folder, f\"{prefix}{i:03d}{ext}\"))\n\nbatch_rename(\"D:/图片\", prefix=\"照片_\", ext_filter=(\".jpg\", \".png\"))\n```\n\n改下文件夹路径就能跑，会把文件重命名成 `照片_001.jpg` 这种带序号的格式。", ts: NOW - 1800, meta: { model: "deepseek:deepseek-chat", run_id: "demo-prev", usage: { prompt_tokens: 9104, completion_tokens: 388, total_tokens: 9492 } } },
    ],
    "onebot11:group:3301@SnowOvO": [
      { role: "user", content: "今晚连麦打游戏吗", ts: NOW - 7200, sender_name: "阿雪" },
      { role: "assistant", content: "来啊，老时间语音房集合喵！", ts: NOW - 7100 },
    ],
    "yunhu:private:740318@小喵": [
      { role: "user", content: "论文初稿我发你邮箱了", ts: NOW - 5400 },
      { role: "assistant", content: "收到，晚上给你标注意见喵。", ts: NOW - 5300 },
    ],
    "onebot11:group:1049": [
      { role: "user", content: "今天有什么打算？", ts: NOW - 180 },
      { role: "user", content: "小eris(1325859446)[bot]: 收到，图片在查，稍等——先给你回个「？」", sender: "1325859446", sender_name: "小eris", sender_is_bot: true, ts: NOW - 120 },
      { role: "assistant", content: "守着群等你们来找我玩喵。有事直接说～", ts: NOW - 90 },
    ],
  };
  MESSAGES["sub:onebot11:group:1049:9f8e7d6c"] = [
    { role: "user", content: "抓取 GitHub trending 并汇总" },
    { role: "assistant", content: "trending 前三：eryajf/ThankStars、codecrafters-io/build-your-own-x、xitanggg/open-resume，均为开发工具类。" },
  ];

  var TODOS = [
    { id: "t1", content: "整理 4.7.0 发布清单", status: "completed", created: NOW - 3600, updated: NOW },
    { id: "t2", content: "给 demo 页补 handover 场景", status: "in_progress", created: NOW - 1800, updated: NOW },
    { id: "t3", content: "重拍 README 截图", status: "pending", created: NOW - 900, updated: NOW - 600 },
  ];

  var RUNS = [
    { id: "demo-main", root_id: "demo-main", parent_id: "", cause_id: "", chat_key: "onebot11:group:1049", origin: "chat", state: "succeeded", text_head: "整理最近项目动态，分头收集资料", created_at: NOW - 90, started_at: NOW - 90, finished_at: NOW - 70, duration: 20, model: "deepseek:deepseek-chat", total_tokens: 2600, tool_calls: 2, delivery: "sent" },
    { id: "demo-child-a", root_id: "demo-main", parent_id: "demo-main", cause_id: "", chat_key: "sub:onebot11:group:1049:c0ffee01", origin: "subagent", state: "running", text_head: "收集仓库发布记录", created_at: NOW - 80, started_at: NOW - 80, finished_at: 0, duration: 80, model: "deepseek:deepseek-chat", total_tokens: 1800, delivery: "unknown" },
    { id: "demo-child-b", root_id: "demo-main", parent_id: "demo-main", cause_id: "", chat_key: "sub:onebot11:group:1049:c0ffee02", origin: "subagent", state: "succeeded", text_head: "整理已公开的项目资料", created_at: NOW - 79, started_at: NOW - 79, finished_at: NOW - 40, duration: 39, model: "deepseek:deepseek-chat", total_tokens: 1300, delivery: "unknown" },
    { id: "demo-report", root_id: "demo-main", parent_id: "", cause_id: "demo-child-b", chat_key: "onebot11:group:1049", origin: "proactive", state: "waiting", text_head: "收到资料，确认后写入汇总文件", created_at: NOW - 35, started_at: NOW - 35, finished_at: 0, duration: 35, total_tokens: 800, delivery: "unknown", interaction: { id: "demo-report:1", kind: "confirm", prompt: "是否将公开项目资料写入会话工作区？", timeout: 60 } },
    { id: "demo-prev", root_id: "demo-prev", parent_id: "", cause_id: "", chat_key: "onebot11:group:1049", origin: "chat", state: "succeeded", text_head: "上一轮对话：汇总群里今天的讨论", created_at: NOW - 3600, started_at: NOW - 3600, finished_at: NOW - 3580, duration: 20, model: "deepseek:deepseek-chat", total_tokens: 1400, tool_calls: 1, delivery: "sent" },
  ];
  var EXPORT_JOBS = [];
  var EVENT_CLIENTS = [];
  var EVENT_SEQ = 0;
  function publishRun(row) {
    EVENT_SEQ += 1;
    var value = "event: change\ndata: " + JSON.stringify({ seq: EVENT_SEQ, ts: Date.now() / 1000, type: "run.state", run_id: row.id, data: { to: row.state }, run: row }) + "\n\n";
    EVENT_CLIENTS.forEach(function (client) { client.enqueue(new TextEncoder().encode(value)); });
  }

  var SUBJOBS = [
    { sub_key: "sub:onebot11:group:1049:9f8e7d6c", status: "done", ms: 45230, task: "抓取 GitHub trending 并汇总", parent_chat_key: "onebot11:group:1049", started: NOW - 7200, finished: NOW - 7150 },
  ];
  var HANDOVER = null;  // {active, sub_key, setup, turns, max_turns, model, listen}

  var AUDIT = [
    ["run_command", "dashboard", { command: "uv run pytest -q", exit: 0 }],
    ["spawn_agent", "onebot11:group:1049", { task: "抓取 GitHub trending", steps: 4 }],
    ["handover_stop", "dashboard", { chat_key: "onebot11:group:1049" }],
    ["knowledge_search", "onebot11:643319481", { query: "周报", hits: 3 }],
    ["memory_write", "onebot11:643319481", { bytes: 391, scope: "chat" }],
    ["schedule_create", "dashboard", { name: "日报提醒", cron: "0 21 * * *" }],
    ["session_full_access", "dashboard", { chat_key: "onebot11:group:8871", value: true }],
    ["subjob_cancel", "dashboard", { sub_key: "sub:onebot11:group:1049:aa11bb22" }],
    ["todo_write", "dashboard", { items: 3 }],
    ["image_gen", "onebot11:private:512777", { prompt: "赛博朋克城市夜景", ms: 4310 }],
    ["mcp_fetch", "onebot11:group:8871", { server: "docs", ms: 812 }],
    ["storage_slim", "dashboard", { freed: "1.8 MB" }],
  ].map(function (a, i) {
    return { ts: NOW - (i + 1) * 617, tool: a[0], user_id: a[1], detail: a[2], chat_key: a[1].startsWith("dashboard") ? "dashboard:private:web" : a[1], origin: a[1].startsWith("dashboard") ? "dashboard" : "chat" };
  });

  var KB = [
    { id: "k1", title: "ErisPulse 适配器开发要点", content: "adapter 需实现 on_message 与 send 系列接口；事件字段按 OneBot12 标准映射，发送失败返回 failed 状态。", source: "docs", owner: "", created: NOW - 86400 * 3, updated: NOW - 86400, triggers: ["适配器", "adapter"], priority: 2, cooldown_min: 5 },
    { id: "k2", title: "群规速记", content: "禁止未脱敏日志截图；禁止广告与刷屏；涉及他人隐私的内容先打码。", source: "群规", owner: "onebot11:group:8871", created: NOW - 86400 * 2, updated: NOW - 3600, triggers: ["群规"], priority: 1, cooldown_min: 0 },
    { id: "k3", title: "周报模板", content: "## 本周进展\n- 完成项\n\n## 风险与阻塞\n- 待协调项\n\n## 下周计划\n- 优先事项", source: "群文档", owner: "", created: NOW - 86400, updated: NOW - 7200, triggers: ["周报", "模板"], priority: 0, cooldown_min: 10 },
  ];

  var TASKS = [
    {
      id: "qvq:profile_consolidate", name: "画像整理", kind: "profile_consolidate", task_kind: "profile_consolidate",
      schedule_raw: "cron:0 5 * * *", next_run: NOW + 3600 * 6, next_formatted: "明天 05:40",
      last_run: NOW - 3600 * 18, last_formatted: "昨天 05:40", prompt: "合并重复画像条目并更新长期记忆",
      platform: "", target_type: "private", target_id: "", account: "", persona: "", model: "",
    },
    {
      id: "qvq:storage_maintain", name: "存储维护", kind: "storage_maintain", task_kind: "storage_maintain",
      schedule_raw: "cron:0 3 * * *", next_run: NOW + 3600 * 4, next_formatted: "11-20 03:00",
      last_run: NOW - 3600 * 20, last_formatted: "昨天 03:00", prompt: "清理过期回收站与工作区文件并压缩会话记录",
      platform: "", target_type: "private", target_id: "", account: "", persona: "", model: "",
    },
    {
      id: "daily-report", name: "日报提醒", kind: "chat", task_kind: "chat",
      schedule_raw: "cron:0 21 * * *", next_run: NOW + 3600 * 2, next_formatted: "今天 21:00",
      last_run: NOW - 86400 + 3600 * 2, last_formatted: "昨天 21:00", prompt: "汇总今天的群聊要点并生成群日报",
      platform: "onebot11", target_type: "group", target_id: "1049", account: "小喵", persona: "helper", model: "deepseek:deepseek-chat",
    },
    {
      id: "weekly-share", name: "空间日常分享", kind: "chat", task_kind: "chat",
      schedule_raw: "cron:0 20 * * 5", next_run: NOW + 3600 * 30, next_formatted: "11-24 20:23",
      last_run: NOW - 3600 * 72, last_formatted: "周五 20:00", prompt: "整理本周趣事并发到闲聊区",
      platform: "onebot11", target_type: "group", target_id: "2210", account: "小喵", persona: "sakura", model: "deepseek:deepseek-chat",
    },
  ];
  var TASK_RUNS = [
    { task_id: "daily-report", name: "日报提醒", status: "ok", at: NOW - 86400 + 3600 * 2, at_formatted: "昨天 21:00", error: "", text: "今日群聊共 128 条，模板日报已发送" },
    { task_id: "qvq:profile_consolidate", name: "画像整理", status: "ok", at: NOW - 3600 * 18, at_formatted: "昨天 05:40", error: "", text: "已合并 3 条重复画像" },
    { task_id: "weekly-share", name: "空间日常分享", status: "error", at: NOW - 3600 * 72, at_formatted: "周五 20:00", error: "平台限流，发送失败后已重试", text: "" },
  ];

  var MCP = {
    servers: [
      { name: "docs", transport: "http", url: "https://mcp.example.com/docs", headers: { Authorization: "Bearer demo" } },
      { name: "repo", transport: "stdio", command: "npx", args: ["-y", "@modelcontextprotocol/server-github"], env: { GITHUB_TOKEN: "demo" } },
      { name: "search", transport: "http", url: "https://search.example.com/mcp" },
    ],
    clients: [
      { name: "docs", transport: "http", status: "connected", tools: 6, tool_names: ["docs_search", "docs_get", "docs_list", "docs_index", "docs_version", "docs_health"] },
      { name: "repo", transport: "stdio", status: "connected", tools: 4, tool_names: ["repo_list", "repo_issues", "repo_pull", "repo_file"] },
      { name: "search", transport: "http", status: "disconnected", tools: 0, tool_names: [] },
    ],
  };

  var TRIGGERS = [
    {
      id: "trg-daily", name: "群聊日报", kind: "command", enabled: true, command: "daily", aliases: ["日报"],
      match: { keywords: [], regex: "", chat_keys: ["onebot11:group:*"] },
      prompt: "根据当前会话最近的聊天记录生成今日摘要，列出重点讨论、待办与待确认事项。",
      context: "当前会话：{{chat_key}}\n触发用户：{{sender_name}}", persona: "helper", model: "deepseek:deepseek-chat",
      persist: false, cooldown: 60, permission: "all", source: "console",
      created: NOW - 86400 * 7, updated: NOW - 3600, last_run: NOW - 7200, last_formatted: "今天 18:05", runs_count: 12, last_error: "",
    },
    {
      id: "trg-release", name: "发布提醒", kind: "message", enabled: true, command: "", aliases: [],
      match: { keywords: ["更新", "发布"], regex: "", chat_keys: ["onebot11:group:1049", "onebot11:group:8871"] },
      prompt: "检查 ErisPulse 最新发布记录，提炼与当前群相关的变更并提醒管理员。",
      context: "命中消息：{{text}}", persona: "", model: "", persist: false, cooldown: 300, permission: "admin", source: "console",
      created: NOW - 86400 * 5, updated: NOW - 600, last_run: NOW - 86400, last_formatted: "昨天 14:20", runs_count: 4, last_error: "",
    },
    {
      id: "trg-eco-stalker", name: "追更快报", kind: "message", enabled: false, command: "", aliases: [],
      match: { keywords: ["追更", "更新了"], regex: "", chat_keys: [] },
      prompt: "调用发布源检查工具，汇报新条目摘要。", context: "",
      persona: "", model: "", persist: false, cooldown: 120, permission: "all", source: "eco:QvQStalker",
      created: NOW - 86400 * 2, updated: NOW - 86400, last_run: 0, last_formatted: "", runs_count: 0, last_error: "",
    },
  ];
  var TRIGGER_RUNS = [
    { trigger_id: "trg-daily", name: "群聊日报", kind: "command", chat_key: "onebot11:group:1049", text: "/daily", status: "ok", error: "", at: NOW - 7200, at_formatted: "今天 18:05" },
    { trigger_id: "trg-release", name: "发布提醒", kind: "message", chat_key: "onebot11:group:8871", text: "ErisPulse 5.0 发布了吗", status: "error", error: "模型请求超时", at: NOW - 86400, at_formatted: "昨天 14:20" },
  ];

  var EXTENSIONS = [
    {
      id: "qvq.builtin", name: "QvQChat 内置能力", version: VERSION, api_version: 2, author: "ErisPulse", homepage: "",
      description: "提供对话管线、内置工具、内存与知识库基础能力。", permissions: ["tools.register", "hooks.register", "storage.read", "storage.write"],
      requires_modules: [], first_party: true, state: "active", kind: "builtin", module: "", granted: ["tools.register", "hooks.register", "storage.read", "storage.write"],
      denied: [], detail: "", error: "", failures: 0, counts: { hooks: 3, prompts: 2, media: 1 }, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400 * 5, tools: 12,
    },
    {
      id: "qvq.mcp", name: "MCP 工具", version: VERSION, api_version: 2, author: "ErisPulse", homepage: "",
      description: "把已连接的 MCP 服务器工具接入统一工具目录。", permissions: ["tools.register", "module.call"],
      requires_modules: [], first_party: true, state: "active", kind: "builtin", module: "", granted: ["tools.register", "module.call"],
      denied: [], detail: "", error: "", failures: 0, counts: { hooks: 0 }, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400 * 5, tools: 2,
    },
    {
      id: "qvq.eco", name: "生态服务工具", version: VERSION, api_version: 2, author: "ErisPulse", homepage: "",
      description: "将生态模块声明的工具与面板能力发布到统一目录。", permissions: ["tools.register", "module.call"],
      requires_modules: [], first_party: true, state: "active", kind: "builtin", module: "", granted: ["tools.register", "module.call"],
      denied: [], detail: "", error: "", failures: 0, counts: { hooks: 1 }, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400 * 5, tools: 2,
    },
    {
      id: "module.QvQMemes", name: "QvQMemes 表情包", version: "1.4.0", api_version: 2, author: "ErisPulse", homepage: "https://github.com/wsu2059q/ErisPulse-QvQMemes",
      description: "表情包收录、召回与发送，提供梗图库面板配置。", permissions: ["tools.register", "prompts.register", "media.register", "storage.read", "storage.write"],
      requires_modules: ["QvQMemes"], first_party: false, state: "active", kind: "module", module: "QvQMemes",
      granted: ["tools.register", "prompts.register", "media.register", "storage.read", "storage.write"], denied: [],
      detail: "", error: "", failures: 0, counts: { prompts: 1, media: 1 }, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400 * 2, tools: 2,
    },
    {
      id: "module.QvQStalker", name: "QvQStalker 群聊参与决策", version: "1.2.0", api_version: 2, author: "ErisPulse", homepage: "",
      description: "根据群聊热度与预算决定是否插话，并提供发布源追更能力。", permissions: ["tools.register", "skills.register", "prompts.register", "hooks.register"],
      requires_modules: ["QvQStalker"], first_party: false, state: "active", kind: "module", module: "QvQStalker",
      granted: ["tools.register", "skills.register", "prompts.register", "hooks.register"], denied: [],
      detail: "", error: "", failures: 0, counts: { skills: 1, prompts: 2, hooks: 1 }, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400, tools: 1,
    },
    {
      id: "module.MyServer", name: "MyServer", version: "1.0.3", api_version: 2, author: "Community", homepage: "",
      description: "Minecraft 服务器查询、备份与管理工具集。", permissions: ["tools.register", "prompts.register"],
      requires_modules: ["MyServer"], first_party: false, state: "active", kind: "module", module: "MyServer",
      granted: ["tools.register", "prompts.register"], denied: [], detail: "", error: "", failures: 0,
      counts: { prompts: 1 }, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400 * 3, tools: 3,
    },
    {
      id: "module.TTS", name: "TTS 语音合成", version: "0.9.0", api_version: 2, author: "Community", homepage: "",
      description: "把回复转换为语音发送；声明了需要网络调用的模块权限。", permissions: ["tools.register", "module.call"],
      requires_modules: ["TTS"], first_party: false, state: "pending_approval", kind: "module", module: "TTS",
      granted: [], denied: ["tools.register", "module.call"], detail: "tools.register,module.call", error: "", failures: 0,
      counts: {}, withheld_tools: { tts_voice: "permission:tools.register" }, dropped: { tools: 1 }, activated_at: 0, tools: 1,
    },
    {
      id: "module.Takumi", name: "Takumi 卡片渲染", version: "1.1.0", api_version: 2, author: "ErisPulse", homepage: "",
      description: "聊天卡片图片渲染；当前被管理员停用。", permissions: ["media.register"],
      requires_modules: ["Takumi"], first_party: false, state: "disabled", kind: "module", module: "Takumi",
      granted: [], denied: ["media.register"], detail: "停用名单：module.Takumi", error: "", failures: 0,
      counts: {}, withheld_tools: {}, dropped: {}, activated_at: NOW - 86400 * 4, tools: 0,
    },
    {
      id: "module.LegacyBridge", name: "Legacy Bridge", version: "0.1.0", api_version: 1, author: "Community", homepage: "",
      description: "旧版扩展示例：清单声明的 API 主版本过旧。", permissions: ["tools.register"],
      requires_modules: ["LegacyBridge"], first_party: false, state: "failed", kind: "module", module: "LegacyBridge",
      granted: [], denied: ["tools.register"], detail: "", error: "unsupported harness api major: 1", failures: 2,
      counts: {}, withheld_tools: {}, dropped: {}, activated_at: 0, tools: 0,
    },
  ];
  var REGISTRY_POLICY = {
    approval: "installed",
    approved: [],
    denied: { "module.TTS": ["tools.register", "module.call"] },
    disabled: ["module.Takumi"],
  };
  var EXTRA_CONTRIBUTIONS = {
    "module.QvQMemes": {
      prompts: [{ kind: "chat", text: "用户发图时自动收录新梗图", priority: 2 }],
      media: [{ mode: "image", service: "memes" }],
    },
    "module.QvQStalker": {
      skills: [{ name: "stalker_check", description: "检查发布源更新" }],
      prompts: [{ kind: "chat", text: "有新发布时主动播报", priority: 1 }, { kind: "chat", text: "群聊冷场时按阈值决定是否插话", priority: 2 }],
      hooks: [{ point: "run.tools", priority: 10 }],
    },
    "module.MyServer": {
      prompts: [{ kind: "chat", text: "服务器异常时先查日志再汇报", priority: 2 }],
    },
    "module.TTS": {},
    "module.Takumi": {},
    "module.LegacyBridge": {},
  };

  var ONBOARDING = [
    { module: "QvQMemes", count: 2, preview: "用户发图时自动收录新梗图", injected: true },
    { module: "QvQStalker", count: 1, preview: "有新发布时主动播报", injected: false },
    { module: "MyServer", count: 1, preview: "服务器异常时先查日志再汇报", injected: true },
  ];

  var PLUGIN_MODULES = [
    { module: "MyServer", title: "MyServer", config_key: "MyServer",
      schema: { fields: {
        host: { description: "服务器地址", type: "text" },
        port: { description: "RCON 端口", type: "number" },
        token: { description: "访问令牌", type: "text", secret: true },
        auto_backup: { description: "定时备份", type: "switch" },
      } },
      values: { host: "mc.example.com", port: 25575, auto_backup: true } },
    { module: "QvQMemes", title: "QvQMemes 表情包", config_key: "QvQMemes",
      schema: { fields: {
        recall_limit: { description: "单次召回条数", type: "number" },
        auto_collect: { description: "自动收录新图", type: "switch" },
        pack: { description: "默认图包", type: "select", options: ["default", "cat", "reaction"] },
      } },
      values: { recall_limit: 5, auto_collect: true, pack: "cat" } },
    { module: "QvQPokeBack", title: "戳一戳自动回应", config_key: "QvQPokeBack",
      schema: { fields: {
        enabled: { description: "启用自动回应", type: "switch" },
        chance: { description: "回应概率", type: "number", min: 0, max: 100 },
      } },
      values: { enabled: true, chance: 60 } },
    { module: "QvQStalker", title: "QvQStalker 群聊参与决策", config_key: "QvQStalker",
      schema: { fields: {
        threshold: { description: "插话阈值", type: "number" },
        cooldown: { description: "冷却秒数", type: "number" },
        persona_aware: { description: "感知人格", type: "switch" },
      } },
      values: { threshold: 0.6, cooldown: 120, persona_aware: true } },
    { module: "TTS", title: "TTS 语音合成", config_key: "TTS",
      schema: { fields: {
        voice: { description: "音色", type: "select", options: ["xiaoxiao", "yunxi", "xiaoyi"] },
        rate: { description: "语速", type: "number", min: 0.5, max: 2, step: 0.1 },
        max_chars: { description: "单条字数上限", type: "number" },
      } },
      values: { voice: "xiaoxiao", rate: 1, max_chars: 80 } },
  ];

  var PROFILE_DATA = {
    traits: [{ text: "夜猫子，凌晨三点还醒着", ts: NOW - 259200 }],
    preferences: [{ text: "偏好简洁直接的回复风格", ts: NOW - 172800 }],
    facts: [{ text: "主语言 Python，在做 ErisPulse 生态模块", ts: NOW - 259200 }],
    updated: NOW - 86400,
    scope_verified: true,
  };
  var MEMORY_ENTRIES = {};
  SESSIONS.forEach(function (s, i) {
    MEMORY_ENTRIES[s.chat_key] = [
      { content: "主人常用 Windows + uv，跑测试用 uv run pytest", ts: NOW - 86400 - i * 3600, category: "环境", importance: 4, source: "auto" },
      { content: "喜欢回复带点猫娘语气，但技术内容要准确", ts: NOW - 172800 - i * 3600, category: "偏好", importance: 3, source: "auto" },
      { content: "每周五下班前要交项目周报", ts: NOW - 259200 - i * 3600, category: "工作", importance: 2, source: "user" },
    ];
  });

  var MIGRATION_STEPS = [
    ["models_legacy", 1], ["persona_mirror", 2], ["policy_defaults", 7], ["legacy_uploads", 3],
    ["conv_state", 412], ["conv_index", 412], ["conv_meta", 412], ["mcp_transport", 1], ["ui_defaults", 1],
  ];
  var MIGRATION_REPORT = {
    at: NOW - 86400, trigger: "startup", version: VERSION,
    steps: MIGRATION_STEPS.map(function (entry, i) {
      return { id: entry[0], status: "ok", changed: entry[1], at: NOW - 86400 + i, trigger: "startup", detail: { changed: entry[1] } };
    }),
  };
  var TRASH_ITEMS = [
    { token: "demo-trash-1", kind: "session", summary: "onebot11:group:2210", ts: NOW - 3600, expires_in: 13 * 86400 },
    { token: "demo-trash-2", kind: "kb", summary: "旧版 FAQ 条目 (2 entries)", ts: NOW - 7200, expires_in: 13 * 86400 },
  ];

  var INBOX = {
    total: 3, unread: 2, offset: 0, limit: 200, events: [
      { id: "e1", kind: "request", request_id: "req_9", summary: "好友请求：阿澈", detail_type: "friend", account: "default", ts: NOW - 600, read: false },
      { id: "e2", kind: "notice", summary: "群 8871 迎新提示已发送", detail_type: "group", account: "default", ts: NOW - 1200, read: false },
      { id: "e3", kind: "notice", summary: "适配器 onebot11 重连成功", account: "default", ts: NOW - 3000, read: true },
    ],
  };

  /* ---------------- 对话场景脚本 ---------------- */

  function chunks(text, size) {
    var out = [];
    for (var i = 0; i < text.length; i += size) out.push(text.slice(i, i + size));
    return out;
  }

  function scenario(text) {
    text = String(text || "");
    if (/ping|测速|连通|bilibili|github/i.test(text)) return {
      reasoning: "用户要我测网络连通性。先用 curl 拿 DNS/TCP 耗时，再用 Python 确认 HTTP 状态，最后汇总成几条结论。",
      steps: [
        { tool: "run_command", arguments: "curl -o /dev/null -s -w \"DNS:%{time_namelookup} TCP:%{time_connect} TTFB:%{time_starttransfer}\" https://bilibili.com", output: "DNS:0.004 TCP:0.027 TTFB:0.164", ms: 260 },
        { tool: "run_python", arguments: "import urllib.request, time\nt = time.time()\nr = urllib.request.urlopen(\"https://bilibili.com\")\nprint(r.status, round((time.time()-t)*1000), \"ms\")", output: "200 171 ms", ms: 429 },
      ],
      reply: "B 站通的，状态很健康喵：\n\n- **DNS** 114.230.222.142，10ms\n- **TCP** 27ms，TLS 39ms，总连接 76ms\n- **HTTP** 200，首字节 164ms\n\n全程不到 0.2 秒，头发丝都测不到卡。",
    };
    if (/后台|派|抓取|子智能体|agent/i.test(text)) return {
      reasoning: "这是个长任务：抓取要几分钟，应该后台派单，自己先回复用户，完成后自动回报。",
      steps: [
        { tool: "spawn_agent", arguments: { task: "抓取 GitHub trending 并汇总成中文周报", background: true }, output: "已在后台启动：sub:onebot11:group:1049:cafe1234", ms: 120, background: true },
      ],
      reply: "已把抓取任务交给后台智能体了喵，本喵先盯着群～完成后会自动来汇报结果。",
    };
    if (/扮演|让渡|病人|医生|剧本/i.test(text)) return {
      reasoning: "用户想玩角色扮演。这属于让渡场景：把对话窗口交给设定角色，主会话不沾剧情。",
      steps: [
        { tool: "handover_session", arguments: { setup: "你是急诊科医生，接诊一位肚子疼的病人（由用户扮演），语气专业但温和", listen: "inherit" }, output: "让渡已开启：sub:handover:dashboard:private:web:feed1234", ms: 90, handover: true },
      ],
      reply: "好呀～现在开始我是急诊科医生。哪里不舒服？疼了多久了？",
    };
    if (/写|脚本|代码|python/i.test(text)) return {
      reasoning: "用户要批量重命名脚本。写一个带前缀/扩展名过滤的小函数，给出示例调用。",
      steps: [],
      reply: "好喵，给你个常用的：批量重命名文件小脚本。\n\n```python\nimport os\n\ndef batch_rename(folder, prefix=\"file_\", ext_filter=None):\n    files = sorted(os.listdir(folder))\n    for i, name in enumerate(files, 1):\n        path = os.path.join(folder, name)\n        if not os.path.isfile(path):\n            continue\n        ext = os.path.splitext(name)[1]\n        os.rename(path, os.path.join(folder, f\"{prefix}{i:03d}{ext}\"))\n\nbatch_rename(\"D:/图片\", prefix=\"照片_\", ext_filter=(\".jpg\", \".png\"))\n```\n\n改下文件夹路径就能跑，会把文件重命名成 `照片_001.jpg` 这种带序号的格式。",
    };
    return {
      reasoning: pick([
        "日常闲聊，简短接住话头就好，别啰嗦。",
        "这句没有明确任务，用轻松的语气回一句，顺便留个话头。",
      ]),
      steps: [],
      reply: pick([
        "喵？听起来不错呀，然后呢？",
        "收到收到～本喵记下了，还有别的要交代吗？",
        "好呀好呀，就按你说的办喵。\n\n需要我顺手把相关的事也安排上吗？",
      ]),
    };
  }

  function sseBlock(event, data) {
    return "event: " + event + "\ndata: " + JSON.stringify(data) + "\n\n";
  }

  function mockChatStream(body) {
    var chatKey = String(body.session || body.chat_key || "dashboard:private:web");
    var text = String(body.text || body.prompt || "");
    var sc = scenario(text);
    var stream = new ReadableStream({
      start: function (controller) {
        var enc = new TextEncoder();
        var closed = false;
        function push(s) {
          if (!closed) { controller.enqueue(enc.encode(s)); }
        }
        function later(fn, ms) { setTimeout(function () { try { fn(); } catch (e) { /* 客户端可能已断开 */ } }, ms); }
        var segIdx = 0;

        // 历史：先落 user 消息
        var history = MESSAGES[chatKey] = MESSAGES[chatKey] || [];
        history.push({ role: "user", content: text });

        // 1) 思考流
        var think = chunks(sc.reasoning, 6);
        think.forEach(function (c, i) {
          later(function () { push(sseBlock("reasoning", { t: c })); }, 220 + i * 55);
        });
        var t0 = 300 + think.length * 55;

        // 2) 工具序列
        var ms = t0 + 240;
        (sc.steps || []).forEach(function (st) {
          var stepId = "s" + ms;
          later(function () {
            push(sseBlock("tool", { phase: "start", step_id: stepId, name: st.tool, arguments: typeof st.arguments === "string" ? st.arguments : JSON.stringify(st.arguments) }));
          }, ms);
          ms += Math.max(200, (st.ms || 300) - 80);
          later(function () {
            push(sseBlock("tool", { phase: "end", step_id: stepId, name: st.tool, output: st.output, ms: st.ms || 300 }));
            if (st.background) {
              SUBJOBS.unshift({ sub_key: "sub:" + chatKey + ":cafe" + r(1000, 9999), status: "running", task: "抓取 GitHub trending 并汇总成中文周报", parent_chat_key: chatKey, started: NOW });
            }
            if (st.handover) {
              HANDOVER = { active: true, sub_key: "sub:handover:" + chatKey + ":feed" + r(1000, 9999), setup: "急诊科医生接诊肚子疼的病人", turns: 0, max_turns: 30, model: "", listen: "inherit" };
            }
          }, ms);
          ms += 320;
        });

        // 3) 正文分段（按空行拆段，段内按小块流式）
        // 含代码块的回复整段连续流（真实引擎按 token 连续，不在 ``` 内拆段）
        var paras = sc.reply.indexOf("```") >= 0 ? [sc.reply] : sc.reply.split(/\n{2,}/);
        var delay = ms + 260;
        paras.forEach(function (para, pi) {
          var segI = segIdx++;
          var pieces = chunks(para, 7);
          if (pi) delay += 260;  // 段间停顿，模拟真人打字
          pieces.forEach(function (c, i) {
            later(function () { push(sseBlock("delta", { t: (i === 0 && pi ? "\n\n" : "") + c, i: segI })); }, delay);
            delay += r(26, 60);
          });
        });

        // 4) 收尾：done + 落历史（rounds 带全量工具明细）
        var tools = (sc.steps || []).map(function (st) {
          return { tool: st.tool, arguments: typeof st.arguments === "string" ? st.arguments : JSON.stringify(st.arguments), output: st.output, ms: st.ms || 300 };
        });
        later(function () {
          push(sseBlock("done", {}));
          history.push({ role: "assistant", content: "", rounds: [{ text: sc.reply, tools: tools }] });
          controller.close();
          closed = true;
        }, delay + 240);
      },
    });
    return Promise.resolve(new Response(stream, { headers: { "Content-Type": "text/event-stream" } }));
  }

  /* ---------------- fetch 拦截 ---------------- */

  var realFetch = window.fetch;
  window.fetch = function (url, opts) {
    opts = opts || {};
    var u = String(url);
    var path = u.replace(/^.*\/api\/qvq/, "/api/qvq").split("?")[0];
    var query = {};
    try {
      (u.split("?")[1] || "").split("&").forEach(function (kv) {
        if (!kv) return;
        var p = kv.split("=");
        query[decodeURIComponent(p[0])] = decodeURIComponent(p[1] || "");
      });
    } catch (e) { /* 忽略 */ }
    var method = (opts.method || "GET").toUpperCase();

    if (path === "/api/qvq/auth") return json({ ok: true });
    if (path === "/api/qvq/events") {
      var eventStream = new ReadableStream({ start: function (client) {
        EVENT_CLIENTS.push(client);
        client.enqueue(new TextEncoder().encode("event: snapshot\ndata: " + JSON.stringify({ runs: RUNS, stream_id: "demo", seq: EVENT_SEQ }) + "\n\n"));
        if (opts.signal) opts.signal.addEventListener("abort", function () { EVENT_CLIENTS = EVENT_CLIENTS.filter(function (item) { return item !== client; }); client.close(); }, { once: true });
      }, cancel: function () { EVENT_CLIENTS = []; } });
      return Promise.resolve(new Response(eventStream, { headers: { "Content-Type": "text/event-stream" } }));
    }
    if (path === "/api/qvq/chat/stream" && method === "POST") {
      var body = {};
      try { body = JSON.parse(opts.body || "{}"); } catch (e) { /* 忽略 */ }
      return mockChatStream(body);
    }
    if (path === "/api/qvq/chat/live" || path === "/api/qvq/chat/live/subscribe") {
      if (path.endsWith("/subscribe")) {
        return Promise.resolve(new Response("event: end\ndata: {}\n\n", { headers: { "Content-Type": "text/event-stream" } }));
      }
      return json({ status: "idle" });
    }
    if (path === "/api/qvq/chat/cancel") return json({ ok: true });

    if (method === "GET") {
      switch (path) {
        case "/api/qvq/status": return json({
          version: VERSION, models: 9, tools: { builtin: 61, skill: 3, mcp: 10, eco: 57 },
          sessions: 412, tasks: TASKS.length, eco: { modules: 6, tools: 57 },
          extensions: [{ name: "QvQMemes" }, { name: "QvQStalker" }, { name: "MyServer" }], mcp: MCP.clients.map(function (c) { return { name: c.name, status: c.status, tools: c.tools }; }),
          security_level: "standard", trust_agent: false, takeovers: 0,
          usage_today: { tokens: usageDays[usageDays.length - 1].tokens, limit: 10000000, calls: usageDays[usageDays.length - 1].calls },
        });
        case "/api/qvq/usage": return json({ days: usageDays, limit: 10000000, user_limit: 0, flow: usageFlow });
        case "/api/qvq/usage/records": return json({ items: [
          { chat_key: "onebot11:group:1049", name: "ErisPulse 丨 喵之领域已展开", ts: NOW - 600, model: "deepseek:deepseek-chat", tokens: 9492, preview: "收到，这就去测喵。容器里没 ping 命令，换个方式测连通性。B 站通的，状态很健康喵。" },
          { chat_key: "dashboard:private:web", name: "网页对话", ts: NOW - 1800, model: "deepseek:deepseek-chat", tokens: 8517, preview: "好喵，给你个常用的：批量重命名文件小脚本。改下文件夹路径就能跑。" },
          { chat_key: "onebot11:private:643319481", name: "小樱", ts: NOW - 4200, model: "deepseek:deepseek-reasoner", tokens: 15230, preview: "论文初稿收到啦，晚上给你标注意见喵。第二节的实验设计可以再收紧一点。" },
          { chat_key: "onebot11:group:8871", name: "开发组", ts: NOW - 9000, model: "siliconflow:Qwen/Qwen2.5-72B-Instruct", tokens: 6310, preview: "锁库问题定位了：SQLite 写锁竞争 + 同步接口阻塞，改 storage.aset 异步调用以彻底解耦。" },
        ] });
        case "/api/qvq/costs": return json({
          daily: usageDays.map(function (d) { return { date: d.date, cost: round4(d.tokens / 1e6 * 0.42) }; }),
          by_model: { "custom:glm-5.3-flash": 1.9753, "deepseek:deepseek-chat": 1.2841, "siliconflow:Qwen/Qwen3.5-35B-A3B": 0.6411, "scnet:GLM-5.3-Flash": 0.0756 },
          total: 3.9761,
        });
        case "/api/qvq/models": return json({ providers: PROVIDERS, chain: CHAIN, models: CHAIN.map(function (c) { return { id: c.provider + ":" + c.model.id, context_length: c.model.context_length, max_output_tokens: c.model.max_output_tokens }; }), default: DEFAULT_MODEL, presets: [] });
        case "/api/qvq/sessions": {
          /* 与真后端同形：archived=1 只出已归档，默认只出未归档；名字/chat_key 不中时扫 MESSAGES 正文（内容级全局搜索），命中行带 snippet */
          var q = String(query.q || "").trim().toLowerCase();
          var rows = query.archived === "1"
            ? SESSIONS.filter(function (s) { return s.archived; })
            : SESSIONS.filter(function (s) { return !s.archived; });
          var pool = rows;
          if (q) {
            rows = [];
            pool.forEach(function (s) {
              var name = String(s.name || "").toLowerCase();
              var key = String(s.chat_key || "").toLowerCase();
              if (name.indexOf(q) >= 0 || key.indexOf(q) >= 0) { rows.push(s); return; }
              var body = (MESSAGES[s.chat_key] || []).map(function (m) {
                return typeof m.content === "string" ? m.content
                  : Array.isArray(m.content) ? m.content.map(function (p) { return (p && p.text) || ""; }).join(" ") : "";
              }).join("\n").toLowerCase();
              var idx = body.indexOf(q);
              if (idx < 0) return;
              var head = Math.max(0, idx - 40);
              var snippet = body.slice(head, idx + q.length + 60).replace(/\s+/g, " ").trim();
              var copy = Object.assign({}, s, { snippet: (head > 0 ? "…" : "") + snippet + "…" });
              rows.push(copy);
            });
          }
          return json({ sessions: rows, total: rows.length, start: 0, limit: 200, live_sessions: [], ui_defaults: {}, accounts: { adapters: ADAPTERS, accounts: MOCK_ACCOUNTS }, identity_map: IDENTITY_MAP, identity_suggestions: IDENTITY_SUGGESTIONS });
        }
        case "/api/qvq/accounts": return json({
          accounts: { adapters: ADAPTERS, accounts: MOCK_ACCOUNTS },
          identity_map: IDENTITY_MAP,
          identity_suggestions: IDENTITY_SUGGESTIONS,
        });
        case "/api/qvq/session/messages/search": {
          var sq = String(query.q || "").toLowerCase();
          var source = MESSAGES[query.chat_key] || [];
          var found = [];
          if (sq) source.forEach(function (m, i) {
            var body = typeof m.content === "string" ? m.content : "";
            var at = body.toLowerCase().indexOf(sq);
            if (at < 0) return;
            var head = Math.max(0, at - 40);
            var tail = Math.min(body.length, at + sq.length + 60);
            found.push({ index: i, role: m.role, ts: m.ts, match: body.slice(at, at + sq.length),
                         snippet: (head > 0 ? "…" : "") + body.slice(head, tail).replace(/\s+/g, " ").trim() + (tail < body.length ? "…" : "") });
          });
          found.reverse();
          return json({ chat_key: query.chat_key, query: query.q || "", hits: found, total: found.length });
        }
        case "/api/qvq/session/messages": {
          var msgs = MESSAGES[query.chat_key] || [];
          try {
            window.__msgLog = window.__msgLog || [];
            window.__msgLog.push({ key: query.chat_key, n: msgs.length });
          } catch (e) { /* 忽略 */ }
          return json({ messages: msgs.slice(-24), total: msgs.length, start: Math.max(0, msgs.length - 24), limit: 24 });
        }
        case "/api/qvq/todo": return json({ todos: TODOS });
        case "/api/qvq/personas": return json({ personas: PERSONAS, bindings: BINDINGS });
        case "/api/qvq/skills": return json({ skills: SKILLS });
        case "/api/qvq/tools": return json({ tools: TOOLS, disabled: [], risk: "高风险" });
        case "/api/qvq/mcp": return json(MCP);
        case "/api/qvq/kb": {
          var kbLimit = Math.max(1, Number(query.limit) || 200);
          var kbOffset = Math.max(0, Number(query.offset) || 0);
          return json({
            entries: KB.slice(kbOffset, kbOffset + kbLimit),
            total: KB.length,
            stats: { entries: KB.length, chunks: KB.reduce(function (sum, e) { return sum + Math.max(1, Math.ceil(String(e.content || "").length / 120)); }, 0) },
          });
        }
        case "/api/qvq/tasks": return json({ tasks: TASKS, runs: TASK_RUNS });
        case "/api/qvq/triggers": return json({ triggers: TRIGGERS, runs: TRIGGER_RUNS });
        case "/api/qvq/registry": return json({ extensions: EXTENSIONS, api_major: 2, policy: REGISTRY_POLICY });
        case "/api/qvq/registry/detail": {
          var extRecord = EXTENSIONS.find(function (item) { return item.id === query.id; });
          if (!extRecord) return json({ error: "extension not found" }, 404);
          var extTools = TOOLS.filter(function (tool) {
            if (extRecord.id === "qvq.eco") return tool.origin === "eco";
            if (extRecord.id === "qvq.mcp") return tool.origin === "mcp";
            if (extRecord.id === "module.QvQMemes") return tool.name === "eco_QvQMemes_send_sticker";
            if (extRecord.id === "module.QvQStalker") return tool.name === "eco_QvQStalker_check_source" || tool.name === "stalker_check";
            if (extRecord.id === "module.MyServer") return tool.name === "send_message" || tool.name === "web_fetch" || tool.name === "web_search";
            if (extRecord.id === "qvq.builtin") return tool.origin === "builtin";
            return false;
          }).map(function (tool) {
            return {
              name: tool.name, description: tool.description, parameters: tool.parameters,
              module: extRecord.module || "", service: "", access: tool.access,
              permissions: ["tools.register"], withheld: extRecord.withheld_tools[tool.name] || "",
            };
          });
          while (extTools.length < Math.min(Number(extRecord.tools) || 0, 8)) {
            var idx = extTools.length + 1;
            extTools.push({
              name: (extRecord.module || extRecord.id).toLowerCase().replace(/[^a-z0-9]+/g, "_") + "_tool_" + idx,
              description: "示例工具 " + idx, parameters: { type: "object", properties: {}, required: [] },
              module: extRecord.module || "", service: "demo", access: "safe", permissions: ["tools.register"], withheld: "",
            });
          }
          return json({
            extension: extRecord,
            permissions: extRecord.permissions.map(function (name) { return { name: name, granted: extRecord.granted.indexOf(name) >= 0 }; }),
            tools: extTools,
            contributions: Object.assign({}, EXTRA_CONTRIBUTIONS[extRecord.id] || {}),
          });
        }
        case "/api/qvq/runs": return json({ runs: RUNS, total: RUNS.length });
        case "/api/qvq/runs/detail": {
          var record = RUNS.find(function (row) { return row.id === query.id; });
          if (!record) return json({ error: "run not found" }, 404);
          return json({ run: record, events: [
            { seq: 1, ts: record.started_at, type: "model.call", run_id: record.id, data: { phase: "start", span_id: "demo-model", model: record.model || "deepseek:deepseek-chat" } },
            { seq: 2, ts: record.started_at + 2, type: "model.call", run_id: record.id, data: { phase: "end", span_id: "demo-model", model: record.model || "deepseek:deepseek-chat", ms: 2000, ok: true } },
            { seq: 3, ts: record.started_at + 3, type: "run.tool", run_id: record.id, data: { phase: "start", call_id: "demo-tool", name: "web_fetch", origin: "builtin", access: "safe", arguments: "{\"url\":\"https://github.com/trending\"}" } },
            { seq: 4, ts: record.started_at + 6, type: "run.tool", run_id: record.id, data: { phase: "end", call_id: "demo-tool", name: "web_fetch", origin: "builtin", access: "safe", arguments: "{\"url\":\"https://github.com/trending\"}", output: "trending 前三：eryajf/ThankStars、codecrafters-io/build-your-own-x、xitanggg/open-resume", ms: 3000, ok: true } },
            { seq: 5, ts: record.started_at + 7, type: "run.tool", run_id: record.id, data: { phase: "start", call_id: "demo-eco", name: "eco_QvQMemes_send_sticker", origin: "eco", owner: "qvq.eco", access: "safe", arguments: "{\"name\":\"happy\"}" } },
            { seq: 6, ts: record.started_at + 8, type: "run.tool", run_id: record.id, data: { phase: "end", call_id: "demo-eco", name: "eco_QvQMemes_send_sticker", origin: "eco", owner: "qvq.eco", access: "safe", arguments: "{\"name\":\"happy\"}", output: "已发送表情包 happy", ms: 420, ok: true } },
            { seq: 7, ts: record.started_at + 9, type: "run.tool", run_id: record.id, data: { phase: "start", call_id: "demo-mcp", name: "mcp_docs_search", origin: "mcp", owner: "qvq.mcp", access: "safe", arguments: "{\"q\":\"erispulse adapter\"}" } },
            { seq: 8, ts: record.started_at + 10, type: "run.tool", run_id: record.id, data: { phase: "end", call_id: "demo-mcp", name: "mcp_docs_search", origin: "mcp", owner: "qvq.mcp", access: "safe", arguments: "{\"q\":\"erispulse adapter\"}", output: "docs: adapter guide", ms: 180, ok: true } },
          ] });
        }
        case "/api/qvq/export/jobs":
          EXPORT_JOBS = EXPORT_JOBS.filter(function (job) { return !job.expires_at || job.expires_at > Date.now() / 1000; });
          return json({ jobs: EXPORT_JOBS });
        case "/api/qvq/export/download": {
          var exportJob = EXPORT_JOBS.find(function (job) { return job.id === query.job && job.status === "done"; });
          if (!exportJob) return json({ error: "export expired" }, 404);
          var bytes = exportJob.media_type === "application/zip" ? Uint8Array.from(atob("UEsFBgAAAAAAAAAAAAAAAAAAAAAAAA=="), function (c) { return c.charCodeAt(0); }) : JSON.stringify({ demo: true });
          return Promise.resolve(new Response(bytes, { headers: { "Content-Type": exportJob.media_type } }));
        }
        case "/api/qvq/running": return json({ running: RUNS.filter(function (row) { return row.state === "running" || row.state === "waiting"; }).map(function (row) { return { session: row.chat_key, status: "running", started: row.started_at, steps: 2, text_head: row.text_head, agent: row.origin }; }) });
        case "/api/qvq/subjobs": return json({ jobs: SUBJOBS, total: SUBJOBS.length });
        case "/api/qvq/breakers": return json({ breakers: BREAKERS });
        case "/api/qvq/audit": {
          var auditRows = AUDIT.slice();
          if (query.tool) auditRows = auditRows.filter(function (row) { return row.tool === query.tool; });
          if (query.keyword) {
            var akw = String(query.keyword).toLowerCase();
            auditRows = auditRows.filter(function (row) { return (row.tool + " " + row.chat_key + " " + JSON.stringify(row.detail)).toLowerCase().indexOf(akw) >= 0; });
          }
          var auditLimit = Math.max(1, Number(query.limit) || 200);
          var auditOffset = Math.max(0, Number(query.offset) || 0);
          return json({ entries: auditRows.slice(auditOffset, auditOffset + auditLimit), total: auditRows.length });
        }
        case "/api/qvq/inbox": return json(INBOX);
        case "/api/qvq/handover": return json(HANDOVER ? Object.assign({}, HANDOVER) : { active: false });
        case "/api/qvq/memory": {
          var memoryKey = String(query.chat_key || "");
          var memoryProfileUser = "643319481";
          if (memoryKey) {
            var allEntries = MEMORY_ENTRIES[memoryKey] || [];
            var mLimit = Math.max(1, Number(query.limit) || 200);
            var mOffset = Math.max(0, Number(query.offset) || 0);
            return json({
              entries: allEntries.slice(mOffset, mOffset + mLimit),
              total: allEntries.length,
              profile_user: memoryProfileUser,
              profile: PROFILE_DATA,
            });
          }
          var scopes = Object.keys(MEMORY_ENTRIES).map(function (key) {
            var list = MEMORY_ENTRIES[key] || [];
            return {
              chat_key: key, count: list.length,
              last_ts: list.length ? Math.max.apply(null, list.map(function (e) { return e.ts || 0; })) : NOW,
              last_text: list.length ? list[0].content : "",
            };
          }).filter(function (scope) { return scope.count > 0; });
          return json({ scopes: scopes, profile_user: memoryProfileUser, profile: PROFILE_DATA });
        }
        case "/api/qvq/config": return json(configPayload());
        case "/api/qvq/plugin_settings": return json({ modules: PLUGIN_MODULES });
        case "/api/qvq/eco_panel": return json({ panels: [
          { module: "QvQMemes", cards: [
            { title: "梗图库", text: "已收录 142 张梗图 · 最近 7 天新增 6 张" },
            { title: "热梗指数", text: "「贴贴」本周热度 +18%" },
          ], actions: [
            { label: "打开梗图库", kind: "url", target: "https://example.com/memes" },
          ] },
        ] });
        case "/api/qvq/extensions": return json({ extensions: [
          { module: "QvQMemes", personas: 0, schemas: 3, skills: 0, knowledge: 0, prompts: 1,
            details: { schemas: ["qvq_media", "meme_recall", "sticker_pack"], skills: [], knowledge: [], prompts: [{ text: "用户发图时自动收录新梗图", priority: 2 }], personas: [] } },
          { module: "QvQStalker", personas: 0, schemas: 4, skills: 1, knowledge: 0, prompts: 3,
            details: { schemas: ["stalker_source", "stalker_sub", "stalker_push", "stalker_stats"], skills: [{ name: "stalker_check", description: "检查发布源更新" }], knowledge: [], prompts: [{ text: "有新发布时主动播报", priority: 1 }], personas: [] } },
          { module: "MyServer", personas: 0, schemas: 10, skills: 0, knowledge: 0, prompts: 1,
            details: { schemas: ["mc_status", "mc_players", "mc_backup", "mc_restart", "mc_logs", "mc_rcon", "mc_whitelist", "mc_ban", "mc_tps", "mc_map"], skills: [], knowledge: [], prompts: [{ text: "服务器异常时先查日志再汇报", priority: 2 }], personas: [] } },
          { module: "TTS", personas: 0, schemas: 4, skills: 0, knowledge: 0, prompts: 1,
            details: { schemas: ["tts_voice", "tts_rate", "tts_style", "tts_cache"], skills: [], knowledge: [], prompts: [{ text: "语音回复控制在三句内", priority: 3 }], personas: [] } },
          { module: "Takumi", personas: 0, schemas: 0, skills: 0, knowledge: 0, prompts: 0, details: { schemas: [], skills: [], knowledge: [], prompts: [], personas: [] } },
        ] });
        case "/api/qvq/storage": return json({
          total_bytes: 23172889,
          domains: [
            { id: "sessions", keys: 412, bytes: 7025458 }, { id: "models", keys: 2, bytes: 6606023 },
            { id: "profiles", keys: 645, bytes: 2411724 }, { id: "memories", keys: 79, bytes: 382406 },
            { id: "audit", keys: 1, bytes: 180942 },
          ],
          files: [
            { id: "uploads", path: "data/QvQChat/uploads", files: 14, bytes: 2726297 },
            { id: "work", path: "data/QvQChat/work", files: 6, bytes: 2411520 },
          ],
        });
        case "/api/qvq/storage/keys": return json({ domain: query.domain || "sessions", total: 3, keys: [
          { key: "QvQChat:conv:" + (query.domain === "sessions" ? "onebot11:group:1049" : "demo"), bytes: 2750075 },
          { key: "QvQChat:conv:" + (query.domain === "sessions" ? "dashboard:private:web" : "demo2"), bytes: 84210 },
          { key: "QvQChat:conv_index", bytes: 88023 },
        ] });
        case "/api/qvq/storage/entry": return json({ key: query.key || "QvQChat:demo", value: "{\n  \"demo\": true,\n  \"key\": \"" + (query.key || "QvQChat:demo") + "\"\n}", truncated: false, bytes: 56 });
        case "/api/qvq/migrations": {
          var migrationState = {};
          MIGRATION_REPORT.steps.forEach(function (step) {
            migrationState[step.id] = { status: step.status, changed: step.changed, at: step.at, trigger: MIGRATION_REPORT.trigger };
          });
          return json({ report: MIGRATION_REPORT, state: migrationState });
        }
        case "/api/qvq/trash/list": return json({ items: TRASH_ITEMS, retention_days: 14 });
        case "/api/qvq/export": return json({ exported: true, note: "演示环境不导出真实数据" });
        case "/api/qvq/prompt/preview": return json({
          chat_key: "dashboard:private:web", model: "deepseek-chat", persona: "小樱",
          system_chars: 2416, history_turns: 12,
          debug: { pack_enabled: false, model_length: 65536, low_token: false,
            parts: [
              { kind: "persona", chars: 386, required: true, preview: "你正以人格「小樱」(id=sakura) 的身份发言。元气猫娘……" },
              { kind: "persona_extra", chars: 154, required: false, preview: "角色细节扩展：说话习惯、口癖……" },
              { kind: "capability", chars: 512, required: true, preview: "你可以使用工具、派发子智能体、进行会话让渡……" },
              { kind: "roster", chars: 96, required: false, preview: "你认识这些同伴：小樱（sakura）……" },
              { kind: "chat_rules", chars: 220, required: false, preview: "回复规范：段落短句、不书面腔……" },
              { kind: "summary", chars: 260, required: false, preview: "【对话摘要】此前你们讨论过周报自动化……" },
              { kind: "facts", chars: 118, required: false, preview: "【已确认事实】ENTITY|用户在做 ErisPulse 框架……" },
              { kind: "todo", chars: 84, required: false, preview: "【任务清单】- [x] 整理发布清单……" },
              { kind: "profile", chars: 176, required: false, preview: "【用户画像】特质：夜猫子；偏好：直接给结论……" },
              { kind: "memory", chars: 132, required: false, preview: "【相关记忆】- 上次聊过 bilibili 直连测试……" },
              { kind: "skill_list", chars: 210, required: false, preview: "<skills>周报生成：抓取仓库动态……</skills>" },
            ] },
          system: "你正以人格「小樱」(id=sakura) 的身份发言。……（调试预览全文，dry-run 不落库）",
        });
        case "/api/qvq/profile/clear": return json({ ok: true });
        case "/api/qvq/profile/edit": return json({ ok: true, profile: { traits: [{ text: "夜猫子（已纠正）", ts: NOW }], preferences: [], facts: [], updated: NOW } });
        case "/api/qvq/settings/defaults": return json({ density: "detail" });
        case "/api/qvq/onboarding": return json({ modules: ONBOARDING });
        case "/api/qvq/participation": return json({
          enabled: true, strategy: "first_speak",
          providers: [{ name: "cheap" }],
          budget: { limits: { hourly_limit: 6, cooldown_seconds: 300, proactive_daily_limit: 8 }, chats: {}, proactive_today: 2, proactive_date: NOW && new Date(NOW * 1000).toISOString().slice(0, 10) },
          decisions: [
            { chat_key: "onebot11:group:1049", decision: "speak", reason: "budget", provider: "cheap", score: 0.82, ts: NOW - 1800 },
            { chat_key: "onebot11:group:8871", decision: "silent", reason: "cooldown", provider: "cheap", score: 0.31, ts: NOW - 3600 },
            { chat_key: "onebot11:group:2210", decision: "speak", reason: "mention", provider: "cheap", score: 0.91, ts: NOW - 7200 },
          ],
        });
        case "/api/qvq/session/share": return json({ url: "/share?token=demo-token" });
        default:
          if (path.indexOf("/api/qvq/") === 0) return json({ ok: true });
          return realFetch(url, opts);
      }
    }

    // POST/DELETE：写操作统一 ok；特殊端点维护 mock 状态
    switch (path) {
      case "/api/qvq/sessions/create": {
        SANDBOX_N = (SANDBOX_N || 0) + 1;
        var sandboxKey = "dashboard:private:sb" + SANDBOX_N;
        SESSIONS.unshift({
          chat_key: sandboxKey, name: "新对话 " + SANDBOX_N, turns: 0, updated: NOW, detail_type: "private",
          pinned: false, archived: false, platform: "dashboard", members: ["*"], sources: [],
          policy: { muted: false, low_token: false, priority: "normal", session_budget: 0 }, ui: {},
        });
        MESSAGES[sandboxKey] = [];
        return json({ ok: true, chat_key: sandboxKey });
      }
      case "/api/qvq/models/probe": {
        var _pb = parseBody(opts);
        return new Promise(function (res) {
          setTimeout(function () {
            res(json({ ok: true, model: _pb.provider_id + ":" + _pb.id, max_concurrency: 4,
                       levels: [
                         { concurrency: 1, succeeded: 1, failed: 0, avg_ms: 480 },
                         { concurrency: 2, succeeded: 2, failed: 0, avg_ms: 620 },
                         { concurrency: 4, succeeded: 4, failed: 0, avg_ms: 880 }
                       ], error: "" }));
          }, 1200);
        });
      }
      case "/api/qvq/models/test": {
        var _tb = parseBody(opts);
        var _n = Math.max(1, Math.min(Number(_tb.concurrency) || 1, 10));
        return new Promise(function (res) {
          setTimeout(function () {
            var _ms = 420 + Math.floor(Math.random() * 300);
            if (_n > 1) {
              var _moved = Math.random() > 0.5 ? 1 : 0;
              var _models = {};
              _models[_tb.id || "mock:model"] = _n - _moved;
              if (_moved) _models["mock:backup"] = _moved;
              res(json({ ok: true, requested: _tb.id || "", concurrency: _n, succeeded: _n, failed: 0,
                         transferred: _moved, avg_ms: _ms, max_ms: _ms + 120, ms: _ms, models: _models,
                         errors: [], results: [] }));
              return;
            }
            res(json({ ok: true, ms: _ms, requested: _tb.id || "", model: _tb.id || "mock:model", transferred: false }));
          }, 700);
        });
      }
      case "/api/qvq/handover/stop": HANDOVER = null; return json({ ok: true });
      case "/api/qvq/registry/approve":
      case "/api/qvq/registry/enable":
      case "/api/qvq/registry/disable": {
        var regBody = parseBody(opts);
        var regExt = EXTENSIONS.find(function (item) { return item.id === regBody.id; });
        if (!regExt) return json({ error: "extension not found" }, 404);
        if (path === "/api/qvq/registry/disable") {
          regExt.state = "disabled"; regExt.granted = []; regExt.denied = regExt.permissions.slice();
          regExt.detail = "停用名单：" + regExt.id;
          if (REGISTRY_POLICY.disabled.indexOf(regExt.id) < 0) REGISTRY_POLICY.disabled.push(regExt.id);
        } else {
          regExt.state = "active"; regExt.granted = regExt.permissions.slice(); regExt.denied = [];
          regExt.detail = ""; regExt.error = ""; regExt.activated_at = NOW;
          regExt.withheld_tools = {}; regExt.dropped = {};
          REGISTRY_POLICY.approved = REGISTRY_POLICY.approved.filter(function (id) { return id !== regExt.id; });
          REGISTRY_POLICY.disabled = REGISTRY_POLICY.disabled.filter(function (id) { return id !== regExt.id; });
          if (REGISTRY_POLICY.denied) delete REGISTRY_POLICY.denied[regExt.id];
        }
        var regChanges = {};
        regChanges[regExt.id] = regExt.state;
        return json({ ok: true, state: regExt.state, changes: regChanges });
      }
      case "/api/qvq/triggers/save": {
        var trBody = parseBody(opts);
        var trRecord = trBody.id ? TRIGGERS.find(function (item) { return item.id === trBody.id; }) : null;
        if (trRecord && String(trRecord.source || "").indexOf("eco:") === 0) return json({ error: "ecosystem triggers are read-only; disable it instead" }, 400);
        var trMatch = trBody.match || {};
        var trNow = Date.now() / 1000;
        var savedTrigger = {
          id: (trRecord && trRecord.id) || ("trg-" + Math.round(trNow * 1000)),
          name: String(trBody.name || (trRecord && trRecord.name) || "触发").slice(0, 80),
          kind: String(trBody.kind || (trRecord && trRecord.kind) || "message") === "command" ? "command" : "message",
          enabled: trBody.enabled !== undefined ? !!trBody.enabled : (trRecord ? trRecord.enabled : true),
          command: String(trBody.command || "").replace(/^[/#]+/, ""),
          aliases: Array.isArray(trBody.aliases) ? trBody.aliases.map(String).slice(0, 20) : [],
          match: {
            keywords: Array.isArray(trMatch.keywords) ? trMatch.keywords.map(String) : [],
            regex: String(trMatch.regex || ""),
            chat_keys: Array.isArray(trMatch.chat_keys) ? trMatch.chat_keys.map(String) : [],
          },
          prompt: String(trBody.prompt || ""),
          context: String(trBody.context || ""),
          persona: String(trBody.persona || ""),
          model: String(trBody.model || ""),
          persist: !!trBody.persist,
          cooldown: Number(trBody.cooldown) || 0,
          permission: trBody.permission === "admin" ? "admin" : "all",
          source: (trRecord && trRecord.source) || "console",
          created: (trRecord && trRecord.created) || trNow,
          updated: trNow,
          last_run: (trRecord && trRecord.last_run) || 0,
          last_formatted: (trRecord && trRecord.last_formatted) || "",
          runs_count: (trRecord && trRecord.runs_count) || 0,
          last_error: "",
        };
        if (trRecord) TRIGGERS = TRIGGERS.map(function (item) { return item.id === savedTrigger.id ? savedTrigger : item; });
        else TRIGGERS.unshift(savedTrigger);
        return json({ ok: true, trigger: savedTrigger });
      }
      case "/api/qvq/triggers/delete": {
        var trDel = parseBody(opts);
        var trTarget = TRIGGERS.find(function (item) { return item.id === trDel.id; });
        if (trTarget && String(trTarget.source || "").indexOf("eco:") === 0) return json({ error: "ecosystem triggers are read-only" }, 400);
        TRIGGERS = TRIGGERS.filter(function (item) { return item.id !== trDel.id; });
        return json({ ok: true });
      }
      case "/api/qvq/triggers/toggle": {
        var trToggle = parseBody(opts);
        var trToggleTarget = TRIGGERS.find(function (item) { return item.id === trToggle.id; });
        if (!trToggleTarget) return json({ error: "trigger not found" }, 404);
        trToggleTarget.enabled = trToggle.enabled !== false;
        return json({ ok: true, trigger: trToggleTarget });
      }
      case "/api/qvq/triggers/preview": {
        var trPreview = parseBody(opts);
        var trDraft = trPreview.trigger || TRIGGERS.find(function (item) { return item.id === trPreview.id; }) || {};
        var trText = String(trPreview.text || "");
        var trContext = String(trDraft.context || "").replace(/\{\{text\}\}/g, trText).replace(/\{\{chat_key\}\}/g, "onebot11:group:1").replace(/\{\{sender_name\}\}/g, "User");
        var trPrompt = String(trDraft.prompt || "") + (trText ? "\n\n触发内容：" + trText : "");
        return json({ prompt: trPrompt, context: trContext });
      }
      case "/api/qvq/tasks/save": {
        var taskBody = parseBody(opts);
        var taskId = String(taskBody.id || "");
        var existingTask = taskId ? TASKS.find(function (item) { return item.id === taskId; }) : null;
        var nowSec = Date.now() / 1000;
        var savedTask = {
          id: taskId || ("task-" + Math.round(nowSec * 1000)),
          name: String(taskBody.name || (existingTask && existingTask.name) || "任务"),
          kind: "chat", task_kind: "chat",
          schedule_raw: String(taskBody.schedule || (existingTask && existingTask.schedule_raw) || "cron:0 9 * * *"),
          next_run: nowSec + 3600, next_formatted: "1 小时后",
          last_run: (existingTask && existingTask.last_run) || 0,
          last_formatted: (existingTask && existingTask.last_formatted) || "",
          platform: String(taskBody.platform || ""),
          target_type: String(taskBody.target_type || "private"),
          target_id: String(taskBody.target_id || ""),
          account: String(taskBody.account || ""),
          persona: String(taskBody.persona || ""),
          model: String(taskBody.model || ""),
          prompt: String(taskBody.prompt || ""),
        };
        if (existingTask) TASKS = TASKS.map(function (item) { return item.id === savedTask.id ? savedTask : item; });
        else TASKS.push(savedTask);
        return json({ ok: true, task: savedTask });
      }
      case "/api/qvq/tasks/run": {
        var runTaskBody = parseBody(opts);
        var taskToRun = TASKS.find(function (item) { return item.id === runTaskBody.id; });
        if (!taskToRun) return json({ error: "task not found" }, 404);
        var nowRun = Date.now() / 1000;
        taskToRun.last_run = nowRun; taskToRun.last_formatted = "刚刚";
        TASK_RUNS.unshift({ task_id: taskToRun.id, name: taskToRun.name, status: "ok", at: nowRun, at_formatted: "刚刚", error: "", text: "演示环境已跳过真实执行" });
        return json({ ok: true, name: taskToRun.name });
      }
      case "/api/qvq/tasks/delete": {
        var taskDel = parseBody(opts);
        TASKS = TASKS.filter(function (item) { return item.id !== taskDel.id; });
        return json({ ok: true });
      }
      case "/api/qvq/mcp/save": {
        var mcpBody = parseBody(opts);
        var mcpName = String(mcpBody.name || "").trim();
        if (!mcpName) return json({ error: "name required" }, 400);
        var mcpServer = { name: mcpName, transport: mcpBody.transport === "http" ? "http" : "stdio" };
        if (mcpServer.transport === "http") {
          mcpServer.url = String(mcpBody.url || "");
          if (mcpBody.headers) mcpServer.headers = mcpBody.headers;
        } else {
          mcpServer.command = String(mcpBody.command || "");
          mcpServer.args = Array.isArray(mcpBody.args) ? mcpBody.args.map(String) : [];
          if (mcpBody.env) mcpServer.env = mcpBody.env;
        }
        var existingServer = MCP.servers.find(function (item) { return item.name === mcpName; });
        if (existingServer) MCP.servers = MCP.servers.map(function (item) { return item.name === mcpName ? mcpServer : item; });
        else MCP.servers.push(mcpServer);
        var existingClient = MCP.clients.find(function (item) { return item.name === mcpName; });
        if (existingClient) { existingClient.transport = mcpServer.transport; existingClient.status = "connected"; existingClient.tools = existingClient.tools || 3; existingClient.tool_names = existingClient.tool_names.length ? existingClient.tool_names : [mcpName + "_search", mcpName + "_info", mcpName + "_list"]; }
        else MCP.clients.push({ name: mcpName, transport: mcpServer.transport, status: "connected", tools: 3, tool_names: [mcpName + "_search", mcpName + "_info", mcpName + "_list"] });
        return json({ ok: true, server: mcpServer, info: { connected: true }, error: null });
      }
      case "/api/qvq/mcp/delete": {
        var mcpDel = parseBody(opts);
        MCP.servers = MCP.servers.filter(function (item) { return item.name !== mcpDel.name; });
        MCP.clients = MCP.clients.filter(function (item) { return item.name !== mcpDel.name; });
        return json({ ok: true });
      }
      case "/api/qvq/mcp/connect": {
        var mcpConn = parseBody(opts);
        var connClient = MCP.clients.find(function (item) { return item.name === mcpConn.name; });
        if (connClient) { connClient.status = "connected"; connClient.tools = connClient.tools || 3; if (!connClient.tool_names.length) connClient.tool_names = [mcpConn.name + "_search", mcpConn.name + "_info", mcpConn.name + "_list"]; }
        else MCP.clients.push({ name: mcpConn.name, transport: "http", status: "connected", tools: 3, tool_names: [mcpConn.name + "_search", mcpConn.name + "_info", mcpConn.name + "_list"] });
        return json({ ok: true });
      }
      case "/api/qvq/mcp/disconnect": {
        var mcpDisc = parseBody(opts);
        var discClient = MCP.clients.find(function (item) { return item.name === mcpDisc.name; });
        if (discClient) discClient.status = "disconnected";
        return json({ ok: true });
      }
      case "/api/qvq/identity/set": {
        var idSet = parseBody(opts);
        if (idSet.source && idSet.target) {
          IDENTITY_MAP[idSet.source] = idSet.target;
          IDENTITY_SUGGESTIONS = IDENTITY_SUGGESTIONS.filter(function (item) { return item.source !== idSet.source; });
        }
        return json({ ok: true, mode: idSet.mode || "alias" });
      }
      case "/api/qvq/identity/remove": {
        var idRemove = parseBody(opts);
        delete IDENTITY_MAP[idRemove.source];
        return json({ ok: true });
      }
      case "/api/qvq/identity/merge_account": {
        var idMerge = parseBody(opts);
        var migrated = SESSIONS.filter(function (s) { return String(s.chat_key || "").indexOf(idMerge.platform + ":") === 0 && String(s.chat_key || "").slice(-(String(idMerge.from || "").length + 1)) === "@" + idMerge.from; }).length;
        return json({ ok: true, migrated: migrated, failed: [] });
      }
      case "/api/qvq/kb/add": {
        var kbAdd = parseBody(opts);
        var kbNow = Date.now() / 1000;
        var newKb = {
          id: "k" + Math.round(kbNow * 1000),
          title: String(kbAdd.title || ""), content: String(kbAdd.content || ""),
          source: String(kbAdd.source || ""), owner: String(kbAdd.scope || kbAdd.owner || ""),
          created: kbNow, updated: kbNow,
          triggers: Array.isArray(kbAdd.triggers) ? kbAdd.triggers.map(String) : [],
          priority: Number(kbAdd.priority) || 0, cooldown_min: kbAdd.cooldown_min == null ? 0 : Number(kbAdd.cooldown_min),
        };
        KB.unshift(newKb);
        return json({ ok: true, entry: newKb });
      }
      case "/api/qvq/kb/update": {
        var kbUpd = parseBody(opts);
        var kbTarget = KB.find(function (item) { return item.id === kbUpd.id; });
        if (!kbTarget) return json({ error: "entry not found" }, 404);
        ["title", "content", "source", "owner", "scope", "triggers", "priority", "cooldown_min"].forEach(function (key) {
          if (kbUpd[key] === undefined) return;
          if (key === "scope") kbTarget.owner = String(kbUpd.scope || "");
          else if (key === "triggers") kbTarget.triggers = Array.isArray(kbUpd.triggers) ? kbUpd.triggers.map(String) : [];
          else if (key === "priority") kbTarget.priority = Number(kbUpd.priority) || 0;
          else if (key === "cooldown_min") kbTarget.cooldown_min = Number(kbUpd.cooldown_min) || 0;
          else kbTarget[key] = String(kbUpd[key] || "");
        });
        kbTarget.updated = Date.now() / 1000;
        return json({ ok: true, entry: kbTarget });
      }
      case "/api/qvq/kb/delete": {
        var kbDel = parseBody(opts);
        KB = KB.filter(function (item) { return item.id !== kbDel.id; });
        return json({ ok: true });
      }
      case "/api/qvq/kb/batch-delete": {
        var kbBatch = parseBody(opts);
        var ids = Array.isArray(kbBatch.ids) ? kbBatch.ids : [];
        var beforeKb = KB.length;
        KB = KB.filter(function (item) { return ids.indexOf(item.id) < 0; });
        return json({ ok: true, removed: beforeKb - KB.length });
      }
      case "/api/qvq/kb/export": return json({ entries: KB });
      case "/api/qvq/kb/import": {
        var kbImport = parseBody(opts);
        var imported = Array.isArray(kbImport.entries) ? kbImport.entries : [];
        imported.forEach(function (entry, i) {
          KB.push(Object.assign({ id: "k" + Math.round(Date.now() / 1000 * 1000) + i, created: Date.now() / 1000, owner: String(entry.owner || entry.scope || ""), triggers: [] }, entry));
        });
        return json({ ok: true, added: imported.length });
      }
      case "/api/qvq/kb/organize": return json({ ok: true, report: "已合并 1 条重复条目并补充 2 个触发词（演示）", actions: 2 });
      case "/api/qvq/memory/delete": {
        var memDel = parseBody(opts);
        var memList = MEMORY_ENTRIES[memDel.chat_key] || [];
        var removedMem = 0;
        if (memDel.content) {
          var nextList = memList.filter(function (item) { return item.content !== memDel.content; });
          removedMem = memList.length - nextList.length;
          MEMORY_ENTRIES[memDel.chat_key] = nextList;
        } else if (memDel.query) {
          var qText = String(memDel.query).toLowerCase();
          var filteredMem = memList.filter(function (item) { return String(item.content || "").toLowerCase().indexOf(qText) < 0; });
          removedMem = memList.length - filteredMem.length;
          MEMORY_ENTRIES[memDel.chat_key] = filteredMem;
        } else {
          removedMem = memList.length;
          MEMORY_ENTRIES[memDel.chat_key] = [];
        }
        return json({ ok: true, removed: removedMem });
      }
      case "/api/qvq/profile/edit": {
        var profileEdit = parseBody(opts);
        var section = String(profileEdit.section || "traits");
        if (["traits", "preferences", "facts"].indexOf(section) >= 0) {
          PROFILE_DATA[section] = (Array.isArray(profileEdit.items) ? profileEdit.items : []).map(function (text) {
            return { text: String(text), ts: Date.now() / 1000 };
          });
        }
        PROFILE_DATA.updated = Date.now() / 1000;
        return json({ ok: true, profile: PROFILE_DATA });
      }
      case "/api/qvq/profile/clear": {
        var removedProfile = 0;
        ["traits", "preferences", "facts"].forEach(function (key) { removedProfile += PROFILE_DATA[key].length; PROFILE_DATA[key] = []; });
        PROFILE_DATA.updated = Date.now() / 1000;
        return json({ ok: true, removed: removedProfile });
      }
      case "/api/qvq/audit/delete": {
        var auditDel = parseBody(opts);
        if (auditDel.clear) { AUDIT = []; return json({ ok: true, removed: 0 }); }
        var auditIdx = Array.isArray(auditDel.indexes) ? auditDel.indexes : [];
        var removedAudit = auditIdx.length;
        AUDIT = AUDIT.filter(function (_row, index) { return auditIdx.indexOf(index) < 0; });
        return json({ ok: true, removed: removedAudit });
      }
      case "/api/qvq/inbox/handle": {
        var inboxHandle = parseBody(opts);
        INBOX.events = INBOX.events.map(function (item) {
          return item.id === inboxHandle.id ? Object.assign({}, item, { read: true }) : item;
        });
        INBOX.unread = INBOX.events.filter(function (item) { return !item.read; }).length;
        return json({ ok: true, action: inboxHandle.action || "accept" });
      }
      case "/api/qvq/inbox/read": {
        var inboxRead = parseBody(opts);
        var readIds = Array.isArray(inboxRead.ids) ? inboxRead.ids : null;
        INBOX.events.forEach(function (item) {
          if (!readIds || readIds.indexOf(item.id) >= 0) item.read = true;
        });
        INBOX.unread = INBOX.events.filter(function (item) { return !item.read; }).length;
        return json({ ok: true, marked: INBOX.events.length });
      }
      case "/api/qvq/migrations/run": {
        MIGRATION_REPORT.at = Date.now() / 1000;
        MIGRATION_REPORT.trigger = "manual";
        MIGRATION_REPORT.steps.forEach(function (step) { step.at = MIGRATION_REPORT.at; step.trigger = "manual"; step.changed = 0; step.status = "ok"; });
        return json({ ok: true, report: MIGRATION_REPORT });
      }
      case "/api/qvq/trash/restore": {
        var trashRestore = parseBody(opts);
        TRASH_ITEMS = TRASH_ITEMS.filter(function (item) { return item.token !== trashRestore.token; });
        return json({ ok: true });
      }
      case "/api/qvq/trash/delete": {
        var trashDelete = parseBody(opts);
        TRASH_ITEMS = TRASH_ITEMS.filter(function (item) { return item.token !== trashDelete.token; });
        return json({ ok: true });
      }
      case "/api/qvq/storage/delete":
      case "/api/qvq/storage/cleanup": {
        var storageDel = parseBody(opts);
        var count = Array.isArray(storageDel.keys) ? storageDel.keys.length : (Array.isArray(storageDel.domains) ? storageDel.domains.length : 0);
        return json({ ok: true, removed: count });
      }
      case "/api/qvq/storage/slim": return json({ ok: true, slimmed: 3 });
      case "/api/qvq/reset": {
        var resetBody = parseBody(opts);
        var scopes = Array.isArray(resetBody.scopes) ? resetBody.scopes.length : 0;
        return json({ ok: true, removed: scopes * 12 });
      }
      case "/api/qvq/plugin_settings/save": {
        var pluginSave = parseBody(opts);
        var targetModule = PLUGIN_MODULES.find(function (item) { return item.module === pluginSave.module; });
        if (targetModule && pluginSave.values && typeof pluginSave.values === "object") targetModule.values = Object.assign({}, targetModule.values, pluginSave.values);
        return json({ ok: true, applied: Object.keys(pluginSave.values || {}) });
      }
      case "/api/qvq/onboarding": {
        var onboardBody = parseBody(opts);
        var choices = onboardBody.choices && typeof onboardBody.choices === "object" ? onboardBody.choices : {};
        ONBOARDING.forEach(function (item) {
          if (Object.prototype.hasOwnProperty.call(choices, item.module)) item.injected = !!choices[item.module];
        });
        return json({ ok: true, excluded: ONBOARDING.filter(function (item) { return !item.injected; }).map(function (item) { return item.module; }) });
      }
      case "/api/qvq/session/rename": {
        var renameBody = parseBody(opts);
        var renameTarget = SESSIONS.find(function (s) { return s.chat_key === renameBody.chat_key; });
        if (renameTarget) renameTarget.name = String(renameBody.name || "").trim() || renameTarget.name;
        return json({ ok: true, name: renameTarget ? renameTarget.name : String(renameBody.name || "") });
      }
      case "/api/qvq/session/settings": {
        var settingsBody = parseBody(opts);
        var settingsTarget = SESSIONS.find(function (s) { return s.chat_key === settingsBody.chat_key; });
        if (settingsTarget && settingsBody.settings) settingsTarget.ui = Object.assign({}, settingsTarget.ui, settingsBody.settings);
        return json({ ok: true });
      }
      case "/api/qvq/sessions/reset": {
        var resetChat = parseBody(opts);
        MESSAGES[resetChat.chat_key] = [];
        return json({ ok: true });
      }
      case "/api/qvq/sessions/delete": {
        var delSession = parseBody(opts);
        SESSIONS = SESSIONS.filter(function (s) { return s.chat_key !== delSession.chat_key; });
        return json({ ok: true });
      }
      case "/api/qvq/sessions/delete-archived": {
        var beforeArchived = SESSIONS.length;
        SESSIONS = SESSIONS.filter(function (s) { return !s.archived; });
        return json({ ok: true, removed: beforeArchived - SESSIONS.length });
      }
      case "/api/qvq/sessions/batch-delete": {
        var batchDel = parseBody(opts);
        var keys = Array.isArray(batchDel.chat_keys) ? batchDel.chat_keys : [];
        var beforeBatch = SESSIONS.length;
        SESSIONS = SESSIONS.filter(function (s) { return keys.indexOf(s.chat_key) < 0; });
        return json({ ok: true, removed: beforeBatch - SESSIONS.length });
      }
      case "/api/qvq/personas/save": {
        var personaSave = parseBody(opts);
        var personaId = String(personaSave.id || "").trim() || ("persona-" + Math.round(Date.now() / 1000));
        var existingPersona = PERSONAS.find(function (item) { return item.id === personaId; });
        var savedPersona = Object.assign({
          id: personaId, name: "新人格", nickname: "", owner_title: "", avatar: "", system: "",
          opening: [], tools: null, prefill: "", builtin: false, modified: false,
          style: {}, examples: [], banned_words: [], catchphrases: [], temperature: null, max_tokens: null,
        }, existingPersona || {}, personaSave, { id: personaId });
        if (existingPersona) PERSONAS = PERSONAS.map(function (item) { return item.id === personaId ? savedPersona : item; });
        else PERSONAS.push(savedPersona);
        return json({ ok: true, persona: savedPersona });
      }
      case "/api/qvq/personas/delete": {
        var personaDel = parseBody(opts);
        PERSONAS = PERSONAS.filter(function (item) { return item.id !== personaDel.id; });
        return json({ ok: true });
      }
      case "/api/qvq/personas/try": {
        var personaTry = parseBody(opts);
        var tryPersonaObj = PERSONAS.find(function (item) { return item.id === personaTry.persona; });
        return json({ ok: true, reply: (tryPersonaObj ? tryPersonaObj.name : "人格") + "：收到「" + String(personaTry.text || "") + "」，这是演示回复。" });
      }
      case "/api/qvq/skills/save": {
        var skillSave = parseBody(opts);
        var skillName = String(skillSave.name || "").trim();
        if (!skillName) return json({ error: "name required" }, 400);
        var existingSkill = SKILLS.find(function (item) { return item.name === skillName; });
        var savedSkill = {
          name: skillName, description: String(skillSave.description || ""), body: String(skillSave.body || ""),
          source: (existingSkill && existingSkill.source) || "dashboard",
          enabled: existingSkill ? existingSkill.enabled : true,
          path: (existingSkill && existingSkill.path) || ("skills/" + skillName + ".md"),
        };
        if (existingSkill) SKILLS = SKILLS.map(function (item) { return item.name === skillName ? savedSkill : item; });
        else SKILLS.push(savedSkill);
        return json({ ok: true, skill: savedSkill });
      }
      case "/api/qvq/skills/delete": {
        var skillDel = parseBody(opts);
        SKILLS = SKILLS.filter(function (item) { return item.name !== skillDel.name; });
        return json({ ok: true });
      }
      case "/api/qvq/skills/enabled": {
        var skillToggle = parseBody(opts);
        var skillTarget = SKILLS.find(function (item) { return item.name === skillToggle.name; });
        if (skillTarget) skillTarget.enabled = !!skillToggle.enabled;
        return json({ ok: true });
      }
      case "/api/qvq/skills/export": return json({ skills: SKILLS.map(function (item) { return { name: item.name, description: item.description, body: item.body }; }) });
      case "/api/qvq/skills/organize": return json({ ok: true, report: "已整理 1 个技能描述（演示）", actions: 1 });
      case "/api/qvq/skills/batch-delete": {
        var skillsBatch = parseBody(opts);
        var names = Array.isArray(skillsBatch.names) ? skillsBatch.names : [];
        var beforeSkills = SKILLS.length;
        SKILLS = SKILLS.filter(function (item) { return names.indexOf(item.name) < 0; });
        return json({ ok: true, removed: beforeSkills - SKILLS.length });
      }
      case "/api/qvq/session/share": return json({ url: "/share?token=demo-token" });
      case "/api/qvq/session/share/revoke": return json({ ok: true });
      /* 检索测试（POST，与真后端同形）：标题/正文包含命中，带分数与摘要 */
      case "/api/qvq/kb/search": {
        var _tq = String(parseBody(opts).query || "");
        var _hits = KB.filter(function (e) {
          return (_tq && (e.title + e.content + (e.triggers || []).join("")).toLowerCase().indexOf(_tq.toLowerCase().slice(0, 4)) >= 0);
        }).slice(0, 5).map(function (e, i) {
          return { id: e.id, title: e.title, source: e.source || "", snippet: String(e.content || "").slice(0, 80), score: 12 - i * 3 };
        });
        return json({ hits: _hits });
      }
      /* 会话策略（只传要改的键）：维护 mock 状态并回传合并后的 policy */
      case "/api/qvq/session/policy": {
        var pol = parseBody(opts);
        var pTarget = SESSIONS.find(function (s) { return s.chat_key === pol.chat_key; });
        if (pTarget) {
          pTarget.policy = Object.assign({}, pTarget.policy);
          ["muted", "low_token", "priority", "session_budget"].forEach(function (k) {
            if (pol[k] !== undefined) pTarget.policy[k] = pol[k];
          });
          return json({ ok: true, policy: pTarget.policy });
        }
        return json({ ok: true });
      }
      /* 会话标记（置顶/归档）：维护 mock 状态，面板行内开关即时反馈 */
      case "/api/qvq/session/flags": {
        var fl = parseBody(opts);
        var fTarget = SESSIONS.find(function (s) { return s.chat_key === fl.chat_key; });
        if (fTarget) {
          if (fl.pinned !== undefined) fTarget.pinned = !!fl.pinned;
          if (fl.archived !== undefined) fTarget.archived = !!fl.archived;
        }
        return json({ ok: true });
      }
      case "/api/qvq/runs/cancel": {
        var cancelBody = parseBody(opts);
        var cancelRun = RUNS.find(function (row) { return row.id === cancelBody.id; });
        if (!cancelRun || ["running", "queued", "waiting"].indexOf(cancelRun.state) < 0) return json({ ok: false });
        cancelRun.state = "cancelled"; cancelRun.finished_at = Date.now() / 1000; delete cancelRun.interaction; publishRun(cancelRun);
        return json({ ok: true });
      }
      case "/api/qvq/runs/answer": {
        var answerBody = parseBody(opts);
        var answerRecord = RUNS.find(function (row) { return row.id === answerBody.id; });
        if (!answerRecord || !answerRecord.interaction || answerRecord.interaction.id !== answerBody.interaction_id) return json({ error: "interaction expired" }, 409);
        delete answerRecord.interaction; answerRecord.state = answerBody.confirmed ? "running" : "cancelled"; publishRun(answerRecord);
        return json({ ok: true });
      }
      case "/api/qvq/export/jobs": {
        var exportBody = parseBody(opts);
        var exportJob = { id: "demo-export-" + Date.now(), name: exportBody.format === "json" ? "qvqchat-demo.json" : "qvqchat-demo.zip", media_type: exportBody.format === "json" ? "application/json" : "application/zip", status: "queued", stage: "scan", progress: 0, eta_secs: 1, files: 0, bytes: 0, size: 22, error: "", created_at: Date.now() / 1000, expires_at: 0 };
        EXPORT_JOBS.unshift(exportJob);
        setTimeout(function () { if (exportJob.status === "queued") { exportJob.status = "running"; exportJob.stage = "pack"; exportJob.progress = 0.4; } }, 300);
        setTimeout(function () { if (exportJob.status === "running") { exportJob.status = "done"; exportJob.stage = "done"; exportJob.progress = 1; exportJob.eta_secs = null; exportJob.expires_at = Date.now() / 1000 + 600; } }, 1000);
        return json({ job: exportJob });
      }
      case "/api/qvq/export/cancel": {
        var exportCancel = parseBody(opts);
        var job = EXPORT_JOBS.find(function (row) { return row.id === exportCancel.job; });
        if (!job) return json({ ok: false });
        if (job.status === "running" || job.status === "queued") job.status = "cancelled";
        else EXPORT_JOBS = EXPORT_JOBS.filter(function (row) { return row.id !== job.id; });
        return json({ ok: true });
      }
      case "/api/qvq/subjobs/cancel": {
        var sk = "";
        try { sk = JSON.parse(opts.body || "{}").sub_key || ""; } catch (e) { /* 忽略 */ }
        SUBJOBS.forEach(function (j) { if (j.sub_key === sk) j.status = "cancelled"; });
        return json({ ok: true });
      }
      case "/api/qvq/todo/add": TODOS.push({ id: "t" + NOW, content: parseBody(opts).content || "", status: "pending", created: NOW, updated: NOW }); return json({ ok: true });
      case "/api/qvq/todo/update": {
        var b = parseBody(opts);
        TODOS.forEach(function (t) {
          if (t.id !== b.id) return;
          if (b.status !== undefined) t.status = b.status;
          if (b.content !== undefined) t.content = String(b.content);
          if (b.due_at !== undefined) t.due_at = b.due_at;
          if (b.assignee !== undefined) t.assignee = b.assignee;
          t.updated = NOW;
        });
        return json({ ok: true });
      }
      case "/api/qvq/todo/delete": {
        var b2 = parseBody(opts);
        var i2 = TODOS.findIndex(function (t) { return t.id === b2.id; });
        if (i2 >= 0) TODOS.splice(i2, 1);
        return json({ ok: true });
      }
      case "/api/qvq/config": {
        var cfg = parseBody(opts);
        Object.keys(cfg).forEach(function (k) {
          CONFIG_OVERRIDES[k] = cfg[k];
          CONFIG_DRAFT[k] = cfg[k];
          if (k === "default_model") DEFAULT_MODEL = cfg[k];
        });
        return json({ ok: true, applied: Object.keys(cfg) });
      }
      case "/api/qvq/breakers/reset": {
        var rm = parseBody(opts).model || "";
        BREAKERS = BREAKERS.filter(function (b) { return b.model !== rm && b.id !== rm; });
        return json({ ok: true });
      }
      case "/api/qvq/chain/save": {
        var requestedChain = parseBody(opts).chain || [];
        if (requestedChain.length) {
          CHAIN = requestedChain.map(function (entry) {
            var pid = String(entry.provider || "");
            var prov = PROVIDERS.find(function (item) { return item.id === pid; });
            var mid = String(entry.model && entry.model.id ? entry.model.id : (entry.model || ""));
            var model = (prov ? prov.models : []).find(function (item) { return item.id === mid; }) || { id: mid };
            return { provider: pid, name: prov ? prov.name : pid, base_url: prov ? prov.base_url : "", model: model };
          }).filter(function (entry) { return entry.provider && entry.model.id; });
        }
        return json({ ok: true, chain: CHAIN });
      }
      case "/api/qvq/providers/save": {
        var providerSave = parseBody(opts);
        var pId = String(providerSave.id || "").trim();
        if (!pId) return json({ error: "id required" }, 400);
        var existingProv = PROVIDERS.find(function (item) { return item.id === pId; });
        var savedProv = {
          id: pId, name: String(providerSave.name || (existingProv && existingProv.name) || pId),
          base_url: String(providerSave.base_url || (existingProv && existingProv.base_url) || ""),
          api_key_masked: String(providerSave.api_key || "").trim() ? "********demo" : ((existingProv && existingProv.api_key_masked) || ""),
          enabled: providerSave.enabled !== undefined ? !!providerSave.enabled : (existingProv ? existingProv.enabled : true),
          reasoning_effort: String(providerSave.reasoning_effort || ""),
          models: Array.isArray(providerSave.models) ? providerSave.models : ((existingProv && existingProv.models) || []),
        };
        if (existingProv) PROVIDERS = PROVIDERS.map(function (item) { return item.id === pId ? savedProv : item; });
        else PROVIDERS.push(savedProv);
        return json({ ok: true, provider: savedProv, enriched: 0 });
      }
      case "/api/qvq/providers/toggle": {
        var provToggle = parseBody(opts);
        var provTarget = PROVIDERS.find(function (item) { return item.id === provToggle.id; });
        if (provTarget) provTarget.enabled = !!provToggle.enabled;
        return json({ ok: true, id: provToggle.id, enabled: provToggle.enabled });
      }
      case "/api/qvq/providers/delete": {
        var provDel = parseBody(opts);
        PROVIDERS = PROVIDERS.filter(function (item) { return item.id !== provDel.id; });
        return json({ ok: true });
      }
      case "/api/qvq/providers/remote-models": {
        var remote = parseBody(opts);
        return json({ ok: true, models: [{ id: "deepseek-chat" }, { id: "deepseek-reasoner" }, { id: "demo-model" }] });
      }
      case "/api/qvq/models/detect": {
        var detect = parseBody(opts);
        return json({ ok: true, model: detect.model, meta: { context_length: 65536, max_output_tokens: 8192, capabilities: { tool_call: true, reasoning: true } } });
      }
      case "/api/qvq/models/enrich": return json({ ok: true, updated: PROVIDERS.length });
      case "/api/qvq/inbox/clear": INBOX.events = []; INBOX.unread = 0; INBOX.total = 0; return json({ ok: true });
      case "/api/qvq/inbox/delete": {
        var b3 = parseBody(opts);
        INBOX.events = INBOX.events.filter(function (e) { return e.id !== b3.id; });
        INBOX.total = INBOX.events.length;
        INBOX.unread = INBOX.events.filter(function (item) { return !item.read; }).length;
        return json({ ok: true });
      }
      case "/api/qvq/personas/bind": {
        var pb = parseBody(opts);
        var ck = String(pb.chat_key || "");
        var pid = pb.persona || "";
        if (pid) BINDINGS[ck] = pid;
        else delete BINDINGS[ck];
        if (/:\*$/.test(ck)) {
          // 平台级绑定（platform:*）：同步适配器卡显示
          var plat = ck.replace(/:\*$/, "");
          ADAPTERS.forEach(function (a) { if (a.platform === plat) a.persona = pid; });
        } else {
          MOCK_ACCOUNTS.forEach(function (a) {
            if (ck === "@" + a.account) a.persona = pid;
          });
        }
        return json({ ok: true });
      }
      case "/api/qvq/session/messages/delete": {
        var msgDel = parseBody(opts);
        var list = MESSAGES[msgDel.chat_key] || [];
        if (Number(msgDel.index) >= 0 && Number(msgDel.index) < list.length) list.splice(Number(msgDel.index), 1);
        return json({ ok: true });
      }
      case "/api/qvq/session/rewind": {
        var rewindBody = parseBody(opts);
        var rewindList = MESSAGES[rewindBody.chat_key] || [];
        if (Number(rewindBody.index) >= 0) rewindList.splice(Number(rewindBody.index));
        return json({ ok: true });
      }
      case "/api/qvq/session/regenerate": return json({ ok: true, text: "这是演示环境重新生成的回复喵。" });
      case "/api/qvq/session/compact": return json({ ok: true, report: "已压缩 4 轮历史（演示）" });
      case "/api/qvq/takeover/say": return json({ ok: true });
      default: return json({ ok: true });
    }
  };

  function parseBody(opts) {
    try { return JSON.parse(opts.body || "{}") || {}; } catch (e) { return {}; }
  }
  function round4(v) { return Math.round(v * 10000) / 10000; }

  // 演示态：预置访问令牌，面板启动时的令牌校验经 mock 的 /api/qvq/auth 放行
  try {
    if (!localStorage.getItem("qvq_token")) localStorage.setItem("qvq_token", "demo");
  } catch (e) { /* 存储不可用时停在登录页 */ }
})();
