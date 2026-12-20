"""本地预览用的后端替身：真实的 DashboardManager 处理接口，宿主模块换成测试替身并预置演示数据。

用法：uv run python demo/mock_backend.py [端口]，端口默认 8766；访问令牌固定为 demo。
前端开发服务器把 /QvQChat/api 与 /QvQChat/v1 转发到这里（vite.config.ts 的 QVQ_API_TARGET）。
模型调用由脚本化的替身完成，不访问外网。
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from types import MethodType
from types import SimpleNamespace

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

from fakes import FakeRequest, FakeSendChain, make_console_host, wire_dashboard  # noqa: E402
from QvQChat.Config import QvQConfig  # noqa: E402
from QvQChat.Main import Main  # noqa: E402
from QvQChat.dashboard.manager import DashboardManager  # noqa: E402
from QvQChat.engine.base import ChatResponse  # noqa: E402

TOKEN = "demo"
DEFAULT_PORT = 8766
USAGE_DAYS = 13
STREAM_CHUNK_CHARS = 6
MAIN_MODEL = "deepseek:deepseek-chat"

PROVIDERS = [
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "api_key": "demo-key",
        "domain": "deepseek.com",
        "models": [
            {"id": "deepseek-chat", "enabled": True, "context_length": 131072, "max_output_tokens": 8192},
            {"id": "deepseek-reasoner", "enabled": True, "context_length": 131072, "max_output_tokens": 65536},
        ],
    },
    {
        "id": "siliconflow",
        "name": "SiliconFlow",
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key": "demo-key",
        "domain": "siliconflow.cn",
        "models": [
            {"id": "Qwen/Qwen2.5-72B-Instruct", "enabled": True, "context_length": 131072},
            {"id": "deepseek-ai/DeepSeek-V3", "enabled": False, "context_length": 131072},
        ],
    },
    {
        "id": "openai",
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "api_key": "",
        "domain": "openai.com",
        "models": [{"id": "gpt-4o", "enabled": True, "context_length": 128000}],
    },
]

PERSONAS = [
    {
        "id": "sakura",
        "name": "小樱",
        "nickname": "小樱",
        "owner": "主人",
        "system": "你是小樱，主人的贴身助理。语气轻快，句尾常带「喵」。回答先给结论，再给必要细节，不堆砌套话。",
        "opening": ["主人回来啦～今天想先做点什么？"],
        "catchphrases": ["喵"],
        "temperature": 0.8,
    },
    {
        "id": "assistant",
        "name": "助理",
        "system": "你是高效的中文助理。回答准确、简洁，不确定的信息明确说明。",
    },
    {
        "id": "coder",
        "name": "编程搭子",
        "system": "你是资深程序员。给可运行的代码，指出边界情况，不解释基础语法。",
        "temperature": 0.3,
    },
]

SKILLS = [
    {
        "name": "weekly-report",
        "description": "把一周的记录整理成周报",
        "body": "按「完成 / 进行中 / 风险 / 下周计划」四段整理，每条一句话，突出结论。",
    },
    {
        "name": "code-review",
        "description": "按清单审查代码",
        "body": "依次检查：空值与边界、异常处理、并发安全、命名与可读性。每条给出位置与修改建议。",
    },
    {
        "name": "meeting-notes",
        "description": "把会议记录整理成纪要",
        "body": "输出议题、结论、待办（负责人、截止时间）。没有结论的议题标注「待定」。",
    },
    {
        "name": "sql-optimize",
        "description": "分析慢查询并给出优化方案",
        "body": "先看执行计划，再看索引与字段类型，最后给出改写后的语句与预期收益。",
    },
]

KNOWLEDGE = [
    {
        "title": "部署流程",
        "content": "发布顺序：先发 SDK，再发模块，最后发前端静态资源。回滚时按相反顺序。发布后在群里发版本号与变更摘要。",
        "source": "运维手册",
        "triggers": "发布,部署,上线,回滚",
        "priority": 8,
    },
    {
        "title": "群规",
        "content": "不讨论政治与敏感话题；广告与刷屏先警告后禁言；技术问题尽量带上报错与复现步骤。",
        "source": "群公告",
        "triggers": "群规,规矩,能聊什么",
    },
    {
        "title": "常用接口地址",
        "content": "Dashboard: /Dashboard；QvQChat 面板: /QvQChat/view；OpenAI 兼容入口: /QvQChat/v1/chat/completions。",
        "source": "内部文档",
        "triggers": "接口,地址,api",
    },
    {
        "title": "值班表",
        "content": "周一到周五轮值：周一 阿澪、周二 陈哥、周三 小樱、周四 阿澪、周五 陈哥。节假日顺延。",
        "source": "排班表",
        "triggers": "值班,谁在,找谁",
    },
]

TASKS = [
    {
        "name": "早报",
        "schedule": "cron:0 9 * * *",
        "platform": "onebot11",
        "target_type": "group",
        "target_id": "1049",
        "prompt": "汇总今天的待办与群里的未决问题，用三条以内发出来。",
        "persona": "assistant",
    },
    {
        "name": "周报提醒",
        "schedule": "cron:0 18 * * 5",
        "platform": "onebot11",
        "target_type": "private",
        "target_id": "643319481",
        "prompt": "提醒主人写周报，并列出本周完成的事项。",
        "persona": "sakura",
    },
    {
        "name": "清理事记忆",
        "schedule": "every:6h",
        "platform": "dashboard",
        "target_type": "private",
        "target_id": "web",
        "prompt": "检查存储占用，超过阈值时给出清理建议。",
    },
]

# (platform, detail_type, target_id, 名称, 策略, 附加标记, 对话轮)
SESSIONS = [
    (
        "onebot11",
        "group",
        "1049",
        "ErisPulse 丨 喵之领域已展开",
        {},
        {"pinned": True},
        [
            ("今天有什么打算?", "守着群等你们来找我玩啦，有事直接说～", False),
            (
                "B 站通不通？",
                "B 站通的，状态很健康喵：\n\n- DNS 114.230.222.142，10ms\n- TCP 27ms，TLS 39ms\n- HTTP 200\n\n全程不到 0.2 秒。",
                True,
            ),
        ],
    ),
    (
        "onebot11",
        "private",
        "643319481",
        "小樱",
        {"low_token": True, "priority": "high", "session_budget": 20000},
        {},
        [("论文初稿发你了", "收到啦，晚上给你标注意见喵。第二节的实验设计可以再收紧一点。", False)],
    ),
    (
        "onebot11",
        "group",
        "8871",
        "开发组",
        {"muted": True, "priority": "low"},
        {},
        [("锁库问题怎么解？", "定位到了：SQLite 写锁竞争加同步接口阻塞。把存储访问换成异步调用即可。", True)],
    ),
    (
        "onebot11",
        "group",
        "3301@SnowOvO",
        "语音房闲聊",
        {},
        {},
        [("晚上有人吗", "我在的喵，八点以后都在。", False)],
    ),
    (
        "yunhu",
        "private",
        "740318@小喵",
        "云湖私聊-陈哥",
        {},
        {},
        [("那个脚本还能跑吗", "能跑，把 Python 升到 3.11 以上就行。", False)],
    ),
    (
        "onebot11",
        "group",
        "2210",
        "闲聊灌水区",
        {"session_budget": 5000},
        {"archived": True},
        [("周末去哪玩", "去江边走走吧，天气不错。", False)],
    ),
    (
        "dashboard",
        "private",
        "web",
        "",
        {},
        {},
        [
            (
                "帮我写个批量重命名的小脚本",
                "好喵，给你个常用的：批量重命名文件小脚本。\n\n```python\nimport os\n\n\ndef batch_rename(folder, prefix=\"file_\"):\n"
                '    for i, name in enumerate(sorted(os.listdir(folder)), 1):\n'
                '        ext = os.path.splitext(name)[1]\n'
                '        os.rename(os.path.join(folder, name), os.path.join(folder, f"{prefix}{i:03d}{ext}"))\n```\n\n'
                "改下文件夹路径就能跑，会把文件重命名成 `照片_001.jpg` 这种带序号的格式。",
                True,
            )
        ],
    ),
]

MEMORIES = [
    ("onebot11:private:643319481", "主人是夜猫子，常在晚上十一点后活跃", "习惯", 4),
    ("onebot11:private:643319481", "主人正在写论文，主题是基于图的检索", "事实", 5),
    ("onebot11:private:643319481", "主人喜欢简洁的回答，不喜欢客套", "偏好", 5),
    ("onebot11:group:1049", "群里周三是答疑日", "事实", 3),
    ("dashboard:private:web", "常用模型是 deepseek-chat", "偏好", 2),
]

@dataclass
class DemoPluginConfig:
    """演示用生态模块配置（qvq_settings 流的替身）。"""

    style: str = "轻松"
    max_lines: int = 3
    enabled: bool = True


DEMO_TRANSLATIONS = {
    "Call a platform adapter": "直接调用平台适配器的原生 API，用于访问平台专属能力。",
    "Call another ErisPulse": "调用其他 ErisPulse 模块的服务。",
    "Cancel a scheduled task": "按 id 取消定时任务。",
    "Create a scheduled task": "创建定时任务：到点执行提示词，并把结果发送到目标。",
    "Delete a single file": "删除该会话沙箱内的单个文件（不支持目录）。",
    "Download an http(s) URL": "把 http(s) 链接下载到该会话的文件沙箱。",
    "Delete long-term memories": "删除匹配查询的长期记忆。",
    "Read the FULL raw content": "读取触发本回合消息的完整原文与全部消息段。",
}

PARTICIPATION_DECISIONS = [
    {
        "kind": "interject",
        "chat_key": "onebot11:group:1049",
        "decision": "speak",
        "reason": "话题相关度高",
        "provider": "QvQStalker",
        "providers_queried": ["QvQStalker"],
        "score": 0.72,
        "budget_ok": True,
        "ts": datetime.now().timestamp() - 600,
    },
    {
        "kind": "interject",
        "chat_key": "onebot11:group:8871",
        "decision": "silent",
        "reason": "冷却期内",
        "provider": "",
        "providers_queried": ["QvQStalker"],
        "score": 0.41,
        "budget_ok": False,
        "ts": datetime.now().timestamp() - 1800,
    },
    {
        "kind": "proactive",
        "chat_key": "onebot11:group:1049",
        "decision": "speak",
        "reason": "每日主动发言",
        "provider": "",
        "providers_queried": [],
        "score": None,
        "budget_ok": True,
        "ts": datetime.now().timestamp() - 7200,
    },
]

MCP_SERVERS = [
    {
        "name": "filesystem",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "data/QvQChat"],
    },
    {
        "name": "remote-docs",
        "transport": "http",
        "url": "https://mcp.example.com/sse",
        "headers": {"Authorization": "Bearer demo"},
    },
]

NOTICES = [
    "群 8871 迎新提示已发送",
    "适配器 onebot11 重连成功",
    "今日用量已达到日限额的 80%",
]

AUDITS = [
    ("run_python", {"code": "print(sorted([3, 1, 2]))", "ok": True}),
    ("web_search", {"query": "ErisPulse 文档", "results": 5, "ok": True}),
    ("send_message", {"chat_key": "onebot11:group:1049", "chars": 86, "ok": True}),
    ("run_command", {"command": "git status", "ok": True}),
    ("knowledge_search", {"query": "部署流程", "hits": 2, "ok": True}),
    ("run_python", {"code": "open('x.txt')", "ok": False, "error": "FileNotFoundError"}),
]


def build_config(**overrides) -> QvQConfig:
    """真实配置类的默认值加上给定覆盖。"""
    cfg = QvQConfig()
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return cfg


def day_usage(tokens: int, calls: int) -> dict:
    share = {"chat": 0.62, "task": 0.14, "subagent": 0.12, "proactive": 0.07, "dashboard": 0.05}
    return {
        "tokens": tokens,
        "calls": calls,
        "by_chat": {"onebot11:group:1049": int(tokens * 0.4), "onebot11:private:643319481": int(tokens * 0.25)},
        "by_user": {"643319481": int(tokens * 0.25), "1049": int(tokens * 0.4)},
        "by_origin": {name: {"tokens": int(tokens * ratio), "calls": max(1, int(calls * ratio))} for name, ratio in share.items()},
        "by_model": {
            MAIN_MODEL: {"tokens": int(tokens * 0.72), "in": int(tokens * 0.55), "out": int(tokens * 0.17)},
            "siliconflow:Qwen/Qwen2.5-72B-Instruct": {"tokens": int(tokens * 0.28), "in": int(tokens * 0.2), "out": int(tokens * 0.08)},
        },
    }


async def seed_history(main) -> None:
    today = datetime.now()
    for back in range(USAGE_DAYS, 0, -1):
        date = (today - timedelta(days=back)).strftime("%Y-%m-%d")
        calls = 18 + (back * 7) % 23
        tokens = calls * 4200 + (back * 31000) % 140000
        await main.sdk.storage.aset(f"QvQChat:usage:{date}", day_usage(tokens, calls))
    flow = []
    origins = ["chat", "task", "subagent", "proactive", "dashboard"]
    for index in range(12):
        flow.append(
            {
                "ts": today.timestamp() - index * 1800,
                "chat_key": "onebot11:group:1049" if index % 3 else "onebot11:private:643319481",
                "origin": origins[index % len(origins)],
                "model": MAIN_MODEL if index % 4 else "siliconflow:Qwen/Qwen2.5-72B-Instruct",
                "in": 6200 + index * 320,
                "out": 240 + index * 18,
            }
        )
    await main.sdk.storage.aset(f"QvQChat:usageflow:{today.strftime('%Y-%m-%d')}", flow)


async def seed_sessions(manager, main) -> None:
    for index, (platform, detail_type, target_id, name, policy, flags, turns) in enumerate(SESSIONS):
        key = await main.sessions.create(platform, detail_type, target_id)
        if name:
            await manager.session_rename(FakeRequest(body={"chat_key": key, "name": name}))
        if policy:
            await manager.session_policy(FakeRequest(body={"chat_key": key, **policy}))
        if flags:
            await manager.session_flags(FakeRequest(body={"chat_key": key, **flags}))
        sender = target_id.split("@")[0]
        for question, answer, uses_tool in turns:
            await main.sessions.append_user(key, question, sender_id=sender)
            tools = (
                [{"tool": "run_python", "arguments": json.dumps({"code": "print(1)"}), "output": "1", "ms": 412}]
                if uses_tool
                else []
            )
            rounds = [{"think": "先确认对方要什么，再给结论。", "tools": tools, "text": answer}]
            usage = {"prompt_tokens": 8210 + index * 310, "completion_tokens": 128 + index * 40}
            usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
            await main.sessions.finalize(
                key,
                answer,
                rounds=rounds,
                usage=usage,
                model=MAIN_MODEL,
                user_id=sender,
                origin="dashboard" if platform == "dashboard" else "chat",
            )


def scripted_chat(main):
    """模型调用替身：按固定脚本推进一轮，并走真实的落库路径。"""

    async def run(
        chat_key,
        text,
        *,
        images=None,
        skill_names=None,
        mcp_tools=None,
        persona_id="",
        model="",
        temperature=None,
        on_delta=None,
        on_reset=None,
        on_tool_event=None,
        on_reasoning=None,
    ) -> str:
        await main.sessions.append_user(chat_key, text, sender_id="dashboard")
        model = model or MAIN_MODEL
        think = "先确认对方要什么，再给结论。"
        reply = f"收到：{text}\n\n这是一条来自本地替身的回复，用来预览对话页的渲染与流式输出。"
        if on_reasoning is not None:
            await on_reasoning(think)
        tools = []
        if on_tool_event is not None:
            arguments = json.dumps({"code": "print(1)"})
            await on_tool_event({"phase": "start", "step_id": "s1", "name": "run_python", "arguments": arguments})
            await asyncio.sleep(0.4)
            await on_tool_event({"phase": "end", "step_id": "s1", "name": "run_python", "output": "1", "ms": 412})
            tools = [{"tool": "run_python", "arguments": arguments, "output": "1", "ms": 412}]
        pieces = [reply[i : i + STREAM_CHUNK_CHARS] for i in range(0, len(reply), STREAM_CHUNK_CHARS)]
        for piece in pieces:
            if on_delta is not None:
                await on_delta(piece)
            await asyncio.sleep(0.04)
        usage = {"prompt_tokens": 8210, "completion_tokens": 388, "total_tokens": 8598}
        inject_parts = [
            {"kind": "persona", "chars": 412, "preview": "你是小樱，主人的贴身助理。语气轻快，先给结论再给细节。"},
            {"kind": "capability", "chars": 238, "preview": "你可以调用工具完成任务；不确定的信息先检索再回答。"},
            {"kind": "todo", "chars": 96, "preview": "- 整理本周群聊要点 / 复核部署脚本"},
        ]
        await main.sessions.finalize(
            chat_key,
            reply,
            rounds=[{"think": think, "tools": tools, "text": reply}],
            usage=usage,
            model=model,
            user_id="dashboard",
            origin="dashboard",
            inject=[part["kind"] for part in inject_parts],
            inject_parts=inject_parts,
        )
        return reply

    return run


def scripted_pool(main) -> None:
    """模型分派替身：按任务类别返回固定文本，替代真实模型请求。"""

    async def dispatch(spec, request, on_delta=None, on_reset=None, on_reasoning=None):
        if spec.kind == "translate":
            try:
                payload = json.loads(request.messages[-1]["content"])
            except Exception:
                payload = {}
            translated = {}
            for key, value in (payload.items() if isinstance(payload, dict) else []):
                text = str(value)
                translated[key] = next(
                    (zh for prefix, zh in DEMO_TRANSLATIONS.items() if text.startswith(prefix)),
                    text,
                )
            content = json.dumps(translated, ensure_ascii=False)
        elif spec.kind == "compact":
            content = "（摘要）此前对话要点：确认了待办与进度，讨论了接口地址与部署注意事项。"
        elif spec.kind == "title":
            content = "预览会话"
        else:
            content = "（脚本化响应）"
        return ChatResponse(
            content=content,
            model=MAIN_MODEL,
            usage={"prompt_tokens": 120, "completion_tokens": 48, "total_tokens": 168},
        )

    main.pool.dispatch = dispatch


async def prepare() -> tuple[dict[tuple[str, str], object], DashboardManager]:
    main = make_console_host(view_token=TOKEN, daily_token_limit=2000000, participation_enabled=True)
    main.cfg = build_config(view_token=TOKEN, daily_token_limit=2000000, participation_enabled=True)
    main.audit = MethodType(Main.audit, main)
    main._inbox_notice = MethodType(Main._inbox_notice, main)
    main.run_dashboard_chat = scripted_chat(main)
    scripted_pool(main)
    await main.extensions.start()
    manager = DashboardManager(main)
    for platform in ("onebot11", "yunhu"):
        main.sdk.adapter.add(platform, FakeSendChain())
    class _DemoPlugin:
        ConfigClass = DemoPluginConfig

    main.sdk.module._module_classes["QvQStalker"] = _DemoPlugin
    main.plugin_settings_catalog = {"QvQStalker": "QvQStalker"}
    main.eco._ext_prompts = [
        {"module": "QvQStalker", "text": "群里冷场时可以考虑接一句轻松的话，别硬找话题。"}
    ]

    for provider in PROVIDERS:
        await main.pool.save_provider(dict(provider))
    await manager.chain_save(FakeRequest(body={"chain": [{"provider": "deepseek", "model": "deepseek-chat"},
                                                        {"provider": "siliconflow", "model": "Qwen/Qwen2.5-72B-Instruct"}]}))
    for persona in PERSONAS:
        await manager.personas_save(FakeRequest(body=dict(persona)))
    await manager.personas_bind(FakeRequest(body={"chat_key": "onebot11:private:643319481", "persona": "sakura"}))
    await manager.personas_bind(FakeRequest(body={"chat_key": "@SnowOvO", "persona": "sakura"}))
    for skill in SKILLS:
        await manager.skills_save(FakeRequest(body=dict(skill)))
    for entry in KNOWLEDGE:
        await manager.kb_add(FakeRequest(body=dict(entry)))
    for task in TASKS:
        await manager.tasks_save(FakeRequest(body=dict(task)))
    await main.sdk.storage.aset(
        "QvQChat:task_runs",
        [
            {"task_id": "demo-1", "name": "早报", "at": datetime.now().timestamp() - 3600, "status": "ok", "error": ""},
            {"task_id": "demo-2", "name": "周报提醒", "at": datetime.now().timestamp() - 7200, "status": "error", "error": "model timeout"},
            {"task_id": "demo-1", "name": "早报", "at": datetime.now().timestamp() - 86400, "status": "ok", "error": ""},
        ],
    )
    await seed_history(main)
    await seed_sessions(manager, main)
    for server in MCP_SERVERS:
        await main.mcp.save_server(dict(server))
    # 已连接客户端桩：不启动真实进程，仅用于预览连接状态与工具计数
    main.mcp.clients["filesystem"] = SimpleNamespace(
        name="filesystem",
        transport="stdio",
        status="connected",
        tools=["read_file", "list_dir", "write_file", "search_files"],
    )
    await main.sdk.storage.aset(
        "QvQChat:subjob:" + "sub:onebot11:group:1049:demo",
        {
            "status": "done",
            "task": "整理本周群聊要点",
            "parent_chat_key": "onebot11:group:1049",
            "started": datetime.now().timestamp() - 5400,
            "finished": datetime.now().timestamp() - 5350,
            "ms": 48210,
            "error": "",
        },
    )
    await main.sdk.storage.aset("QvQChat:subjob_index", ["sub:onebot11:group:1049:demo"])
    await manager._trash.put("skill", {"name": "weekly-report", "description": "旧版周报模板", "body": "旧模板"})
    await manager._trash.put("kb", {"id": "demo", "title": "过期公告", "content": "旧公告内容", "source": "", "owner": "", "created": datetime.now().timestamp() - 86400})
    participation = getattr(main, "participation", None)
    if participation is not None:
        for entry in reversed(PARTICIPATION_DECISIONS):
            participation.log_decision(dict(entry))
        await participation.budget.record("onebot11:group:1049", "proactive")
        await participation.budget.record("onebot11:group:1049", "interject")
        await participation.budget.record("onebot11:group:8871", "interject")
    for chat_key, content, category, importance in MEMORIES:
        await main.memory.remember(chat_key, content, category=category, importance=importance)
    profile_store = getattr(main.conversations, "profile", None)
    if profile_store is not None:
        await profile_store._save(
            "onebot11:1049",
            {
                "traits": [{"text": "组里的活跃发言者", "ts": datetime.now().timestamp()}],
                "preferences": [{"text": "喜欢直接给结论的回答", "ts": datetime.now().timestamp()}],
                "facts": [{"text": "在维护 ErisPulse 的适配器", "ts": datetime.now().timestamp()}],
                "updated": datetime.now().timestamp(),
            },
        )
    for summary in NOTICES:
        await main._inbox_notice("onebot11:group:1049", summary)
    for tool, detail in AUDITS:
        ctx = SimpleNamespace(chat_key="onebot11:group:1049", origin="chat", user_id="643319481")
        await main.audit(tool, detail, ctx)
    await main.run_data_migrations("startup")
    return wire_dashboard(manager), manager


def build_app(routes: dict[tuple[str, str], object], main) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    config_path = "api/qvq/config"

    @app.api_route("/QvQChat/{path:path}", methods=["GET", "POST"])
    async def dispatch(path: str, request: Request):
        handler = routes.get((request.method, f"/QvQChat/{path}"))
        if handler is None:
            return JSONResponse({"error": f"no route: /QvQChat/{path}"}, status_code=404)
        # 替身 SDK 不会把写入的配置重载到模块上，这里按处理器的写入结果同步 main.cfg
        values = await request.json() if request.method == "POST" and path == config_path else None
        result = await handler(request)
        if values is not None and not (isinstance(result, tuple) and result[1] >= 400):
            for key in result.get("applied", []):
                ok, coerced, _ = QvQConfig.coerce(key, values.get(key))
                if ok:
                    setattr(main.cfg, key, coerced)
        if isinstance(result, tuple):
            return JSONResponse(result[0], status_code=int(result[1]))
        return result

    return app


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    routes, manager = asyncio.run(prepare())
    uvicorn.run(build_app(routes, manager.main), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
