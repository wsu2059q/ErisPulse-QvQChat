from __future__ import annotations

import asyncio
import contextlib
import random
import re
import time

from .. import texts, utils
from ..utils import OUTPUT_TAG_RE, strip_output_tag
from . import media
from .media import MediaRouter
from .rhythm import STRUCTURE_FORWARD_RATIO, as_float, as_int, plan_segments, structure_signals
from .visual import build_sections

# 标签工具已上移 utils（agent/runner 也要用）；此处保留原名再导出供既有引用
__all__ = [
    "OUTPUT_TAG_RE", "strip_output_tag", "Delivery",
    "split_paragraphs", "match_platform", "delivery_profile",
]

RECAP_RE = re.compile(r"^(已[经把完成向]|好[的了]|已发送|已发出|done|sent)")

PENDING_KEY_PREFIX = "QvQChat:pending_send:"

# D4：仅对超时/网络类异常做指数退避重试，其余（参数错误/平台不支持等）快速失败
RETRYABLE_EXC = (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError)
RETRYABLE_NAME_HINTS = ("timeout", "timed out", "connection", "network", "temporarily", "unavailable", "reset")
# 不可送达类错误（目标不存在/无好友/被拒）：换方法重试毫无意义，更不能入队反复重放。
# 命中即熔断本条，直接把错误回给调用方（模型可据此改用正确平台/目标）
UNDELIVERABLE_HINTS = (
    "不是机器人好友", "recvId值错误", "not friend", "no such user", "user not found",
    "no relation", "blocked", "blacklist", "拉黑", "rejected", "无权限发送", "forbidden",
    "group not found", "群不存在", "已退出", "not in group", "kicked",
)


def split_paragraphs(text: str, min_length: int = 120, max_parts: int = 6) -> list[str]:

    parts = [p.strip() for p in re.split(r"\n{2,}", str(text or "")) if p.strip()]
    if len(parts) <= 1:
        return []
    merged: list[str] = []
    for part in parts:
        if merged and len(merged[-1]) < min_length:
            merged[-1] += "\n\n" + part
        else:
            merged.append(part)
    if len(merged) < 2 or sum(len(p) for p in merged) < min_length:
        return []
    if len(merged) > max_parts:
        head = merged[: max_parts - 1]
        head.append("\n\n".join(merged[max_parts - 1:]))
        merged = head
    return merged


def match_platform(pattern: str, platform: str) -> bool:
    """平台通配匹配：与 forward_platforms merges 同语义（* 全匹配 / 前缀* / 精确）。"""
    pattern = str(pattern or "")
    return pattern == "*" or pattern == platform or (pattern.endswith("*") and platform.startswith(pattern[:-1]))


def delivery_profile(config, platform: str) -> dict:
    """D2 平台投递 profile：全局配置默认值 + delivery_profiles 通配命中项覆盖。

    覆盖键覆盖 D1 节奏参数与 reply_split/max_parts/forward_min_messages/forward_threshold/forward_reply_chars。
    """
    profile: dict = {
        "sentence_split": bool(getattr(config, "sentence_split", False)),
        "sentence_max": as_int(getattr(config, "sentence_max", 80), 80),
        "typing_speed": as_float(getattr(config, "typing_speed", 25), 25.0),
        "split_jitter": max(0.0, as_float(getattr(config, "split_jitter", 0.35), 0.35)),
        "total_delay_cap": as_float(getattr(config, "total_delay_cap", 20), 20.0),
        "base_delay": as_float(getattr(config, "split_delay", 1.2), 1.2),
        "min_delay": as_float(getattr(config, "min_delay", 0.5), 0.5),
        "max_delay": as_float(getattr(config, "max_delay", 6.0), 6.0),
        "min_length": as_int(getattr(config, "split_min_length", 120), 120),
        "max_parts": max(1, as_int(getattr(config, "max_parts", 6), 6)),
        # 人化节奏（投递层通用行为）：偶尔停顿在想 / 短句连发 / 轻量回复提速
        "humanize": bool(getattr(config, "rhythm_humanize", True)),
        "reply_split": str(getattr(config, "reply_split", "paragraph")),
        "forward_min_messages": as_int(getattr(config, "forward_min_messages", 3), 3),
        "forward_threshold": as_int(getattr(config, "forward_threshold", 600), 600),
        "forward_reply_chars": as_int(getattr(config, "forward_reply_chars", 0), 0),
        "forward_args_chars": as_int(getattr(config, "forward_args_chars", 140), 140) or 140,
        "forward_output_chars": as_int(getattr(config, "forward_output_chars", 500), 500) or 500,
    }
    patterns = getattr(config, "delivery_profiles", None)
    if isinstance(patterns, dict):
        for pattern, overrides in patterns.items():
            if isinstance(overrides, dict) and match_platform(pattern, platform):
                for key, value in overrides.items():
                    if key in profile:
                        profile[key] = value
    return profile


def is_undeliverable(exc: Exception | None) -> bool:
    """目标级不可送达（非网络抖动）：换方法/重试/入队重放都无意义。"""
    if exc is None:
        return False
    name = f"{type(exc).__name__} {exc}".lower()
    return any(hint.lower() in name for hint in UNDELIVERABLE_HINTS)


def is_retryable(exc: Exception | None) -> bool:
    if exc is None:
        return False
    if isinstance(exc, RETRYABLE_EXC):
        return True
    name = f"{type(exc).__name__} {exc}".lower()
    return any(hint in name for hint in RETRYABLE_NAME_HINTS)


def pending_key(chat_key: str) -> str:
    return f"{PENDING_KEY_PREFIX}{chat_key}"


async def enqueue_pending(sdk, config, chat_key: str, entry: dict) -> bool:
    """D4：发送最终失败的消息入 KV 待发队列（FIFO，超上限淘汰最旧）。"""
    if sdk is None or not chat_key:
        return False
    key = pending_key(chat_key)
    try:
        data = await sdk.storage.aget(key, [])
        if not isinstance(data, list):
            data = []
    except Exception:
        return False
    data.append(dict(entry))
    cap = as_int(getattr(config, "pending_send_max", 10), 10)
    if cap > 0 and len(data) > cap:
        data = data[len(data) - cap:]
    try:
        await sdk.storage.aset(key, data)
    except Exception:
        return False
    return True


async def dispatch_text(sdk, config, sender, methods, text: str,
                        queue: dict | None = None, logger=None) -> tuple[str, object, Exception | None]:
    """统一发送实现（D4 收敛点）：方法降级 ->（仅超时/网络类错误）指数退避重试 -> 仍失败入待发队列。

    sender(method, content) 为单次发送回调，返回平台结果；返回 failed 状态视作失败。
    queue 形如 {"chat_key", "platform", "detail_type", "target_id"}，最终失败时把 text 入队。
    返回 (成功方法名, 平台结果, 最后异常)；全部失败时方法名为空串。
    """
    attempts = [m for m in (methods or []) if m]
    retries = max(0, as_int(getattr(config, "send_retry", 1), 1))
    backoff = max(0.0, as_float(getattr(config, "retry_delay", 1.5), 1.5))
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        if attempt:
            if logger is not None:
                try:
                    logger.info(f"send retry attempt {attempt}: {last_error}")
                except Exception:
                    pass
            if backoff > 0:
                await asyncio.sleep(backoff * (2 ** (attempt - 1)))
        for name in attempts:
            content = utils.markdown_to_text(text) if name == "Text" else text
            try:
                result = await sender(name, content)
                if utils._send_failed(result):
                    raise RuntimeError(f"send returned failed status: {result}")
                return name, result, None
            except Exception as e:
                last_error = e
                if logger is not None:
                    try:
                        logger.warning(f"send via {name} failed: {e}")
                    except Exception:
                        pass
                # 不可送达（无好友/目标不存在/被拒）：换方法与重试都不会成功——熔断，
                # 不入待发队列（否则下次启动还会原样撞墙），把错误直接还给调用方
                if is_undeliverable(e):
                    if logger is not None:
                        try:
                            logger.warning(f"send undeliverable, aborting all methods: {e}")
                        except Exception:
                            pass
                    return "", None, e
        if not is_retryable(last_error):
            break
    if queue:
        entry = dict(queue)
        entry.update({"text": text, "ts": time.time()})
        if await enqueue_pending(sdk, config, entry.get("chat_key", ""), entry) and logger is not None:
            try:
                logger.warning("send failed after retries, message queued as pending")
            except Exception:
                pass
    return "", None, last_error


class Delivery:


    def __init__(self, main, rng=None):
        self.main = main
        self.sdk = main.sdk
        self.config = main.cfg
        self._identity: dict = {}
        self._rng = rng or random
        self._replay_tried: set[str] = set()
# 内联媒体标记：表情/语音的供方发现与投递（[表情:关键词]/[语音:文本]）
        self.media = MediaRouter(main)
# H3 响应预算：chat_key → 生成开始时间戳（None=无预算约束）
        self._budget_start: dict[str, float] = {}
# H3 硬打断：chat_key 集合，分段发送循环在段间检查并丢弃未发段
        self._interrupted: set[str] = set()
# 真发送阶段标记：打断只在分段发送期间生效——生成期命中信号交给
# live 冲突决策（queue/demote/interrupt，有回执有落库），否则活跃群里
# 生成窗口内的任何新消息都会把已生成完的回复整条静默吞掉
        self._sending_now: set[str] = set()
# 回复发送阶段的会话级串行锁：长任务收尾与并行支线的两条回复同时发送时分段不交错
        self._send_locks: dict[str, asyncio.Lock] = {}
# H5 撤回：chat_key → 最近一次成功发送的 message_id 信息
        self._last_sent: dict[str, dict] = {}

    def begin_budget(self, chat_key: str, seconds: float) -> None:
        """H3：生成本轮回复前记时；seconds<=0 表示不启用预算。"""
        if not chat_key:
            return
        if seconds and seconds > 0:
            self._budget_start[chat_key] = time.time()
        else:
            self._budget_start.pop(chat_key, None)

    def end_budget(self, chat_key: str) -> None:
        self._budget_start.pop(chat_key, None)

    def budget_left(self, chat_key: str) -> float | None:
        """剩余预算秒数；无预算返回 None。"""
        start = self._budget_start.get(chat_key)
        if start is None:
            return None
        budget = as_float(getattr(self.config, "humanize_budget_seconds", 7.0), 7.0)
        return budget - (time.time() - start)

    def interrupt(self, chat_key: str) -> None:
        """H3 硬打断：丢弃该会话未发送的分段（已发出的照发不撤）。"""
        if chat_key:
            self._interrupted.add(chat_key)

    def take_interrupt(self, chat_key: str) -> bool:
        if chat_key in self._interrupted:
            self._interrupted.discard(chat_key)
            return True
        return False

    async def _sleep_interruptible(self, chat_key: str, seconds: float) -> None:
        """H3：分段间延迟可被硬打断提前唤醒。"""
        deadline = time.time() + max(0.0, seconds)
        while True:
            remain = deadline - time.time()
            if remain <= 0 or chat_key in self._interrupted:
                return
            await asyncio.sleep(min(0.2, remain))

    async def recall_last(self, chat_key: str) -> bool:
        """H5 撤回最近一条机器人消息（平台不支持/超时静默失败）。"""
        info = self._last_sent.get(chat_key)
        if not info or not info.get("message_id"):
            return False
        if time.time() - float(info.get("ts") or 0) > 120:
            return False
        adapter = self.sdk.adapter.get(str(info.get("platform") or ""))
        call_api = getattr(adapter, "call_api", None)
        if not callable(call_api):
            return False
        try:
            await call_api("delete_msg", message_id=info["message_id"])
            self._last_sent.pop(chat_key, None)
            self.main.logger.info(f"recalled last message for {chat_key}")
            return True
        except Exception as e:
            self.main.logger.debug(f"recall failed for {chat_key}: {e}")
            return False

    def profile_for(self, platform: str) -> dict:
        """D2：取平台投递 profile（reply/工具两条路径共用）。"""
        return delivery_profile(self.config, platform)

    def _dbg(self, msg: str) -> None:
        """log_debug 开关下的关键路径调试日志（引用决策/拆分/后台跳过等）。"""
        if bool(getattr(self.config, "log_debug", False)):
            logger = getattr(self.main, "logger", None)
            if logger is not None:
                logger.debug(f"delivery: {msg}")

    def quote_enabled(self, event=None, origin: str = "chat") -> bool:
        """常规回复是否引用触发消息（平台无 Reply 修饰时框架自动跳过引用）。

        reply_quote：on=全部引用 / off=全部不引用 / auto=自适应——
        私聊不引用（对方明确在与 bot 对话）；群聊 @/唤醒词引用（多人环境
        明确指向）；插话（origin=plugin）不引用（没人问它，引用反而像抬杠）。
        """
        mode = str(getattr(self.config, "reply_quote", "auto") or "auto")
        if mode == "on":
            return True
        if mode == "off":
            return False
        try:
            is_group = bool(event.is_group_message()) if event is not None else True
        except Exception:
            is_group = True
        if not is_group:
            self._dbg(f"quote auto -> off (private, origin={origin})")
            return False
        result = str(origin or "chat") != "plugin"
        self._dbg(f"quote auto -> {result} (group, origin={origin})")
        return result

    def merges(self, platform: str) -> bool:
        if platform in [b for b in [str(x) for x in (getattr(self.config, "no_forward_platforms", []) or [])] if platform == b or (b.endswith("*") and platform.startswith(b[:-1]))]:
            return False
        for a in [str(x) for x in (getattr(self.config, "forward_platforms", ["*"]) or ["*"])]:
            if a == "*" or platform == a or (a.endswith("*") and platform.startswith(a[:-1])):
                return True
        return False

    async def bot_identity(self, platform: str, account: str = "") -> tuple[str, str]:
        """机器人自己的 (账号, 昵称)：转发节点显示自己，而不是虚构身份。

        多账户适配器必须按账户查询——不带账户的 get_login_info 返回适配器
        默认账户，其余账户的转发节点会全部标成别人的名字。
        """
        cache_key = f"{platform}@{account or ''}"
        if cache_key in self._identity:
            return self._identity[cache_key]
        user_id, nickname = "", ""
        adapter = self.sdk.adapter.get(platform)
        if adapter is not None:
            for endpoint in ("get_login_info", "get_self_info"):
                try:
                    info = await utils.call_adapter_endpoint(adapter, endpoint, account=account)
                except Exception:
                    continue
                if isinstance(info, dict):
# 信封兼容：OB11 回包昵称在 data 层（{status, data:{user_id, nickname}}），顶层直查拿不到
                    data = info.get("data") if isinstance(info.get("data"), dict) else info
                    user_id = str(data.get("user_id") or data.get("id") or info.get("id") or "")
                    nickname = str(data.get("nickname") or data.get("name") or info.get("name") or "")
                if user_id or nickname:
                    break
        self._identity[cache_key] = (user_id, nickname)
        return user_id, nickname

    def _reply_methods(self, event) -> list:
        methods = []
        for name in utils.REPLY_PREFERENCE:
            try:
                if event.supports(name):
                    methods.append(name)
            except Exception:
                continue
        if "Text" not in methods:
            methods.append("Text")
        return methods

    @staticmethod
    def _is_recap(reply: str, tool_trace: list) -> bool:
        if not tool_trace or not any(t.get("tool") == "send_message" for t in tool_trace):
            return False
        return bool(len(reply.strip()) <= 150 and RECAP_RE.match(reply.strip()))

    def _event_chat_key(self, event) -> str:
        """事件 -> 会话键（与 Main._chat_key_of 同格式，含群隔离与账户后缀）。"""
        platform = str(event.get_platform() or "")
        account = ""
        if getattr(self.config, "account_isolation", True):
            try:
                bots = self.sdk.adapter.list_bots(str(event.get_platform() or "")) or {}
                per_platform = bots.get(str(event.get_platform() or ""), bots) if isinstance(bots, dict) else {}
                if isinstance(per_platform, dict) and len(per_platform) >= 2:
                    account = str(event.get_self_account_id() or "")
            except Exception:
                account = ""
        suffix = f"@{account}" if account else ""
        if event.is_group_message():
            gid = str(event.get_group_id() or "")
            if getattr(self.config, "group_isolation", False):
                uid = str(event.get_user_id() or "")
                if uid:
                    return f"{platform}:group:{gid}:u{uid}{suffix}"
            return f"{platform}:group:{gid}{suffix}"
        return f"{platform}:private:{str(event.get_user_id() or '')}{suffix}"

    def _event_queue(self, event) -> dict | None:
        platform = str(event.get_platform() or "")
        detail_type = "group" if event.is_group_message() else "user"
        target_id = str((event.get_group_id() if detail_type == "group" else event.get_user_id()) or "")
        if not target_id:
            return None
        return {
            "chat_key": self._event_chat_key(event),
            "platform": platform,
            "detail_type": detail_type,
            "target_id": target_id,
        }

    async def _emit_deliver_hook(self, event, segments: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """qvq.deliver hook：分段计算后、发送前广播，订阅方可改写 segments/delays。

        载荷：{chat_key, platform, segments: [(text, delay)...], delays: [float...]}；
        返回 dict 时按其中的 segments 改写（支持 (text, delay) 元组或 {text, delay} 字典项）。
        任何异常吞掉，按原 segments 继续发送。
        """
        payload = {
            "chat_key": self._event_chat_key(event),
            "platform": str(event.get_platform() or ""),
            "segments": [(str(t), float(d)) for t, d in segments],
            "delays": [float(d) for _, d in segments],
        }
        try:
            result = await self.sdk.lifecycle.emit("qvq.deliver", payload)
        except Exception:
            return segments
        if isinstance(result, dict):
            raw = result.get("segments")
            if isinstance(raw, list) and raw:
                rewritten: list[tuple[str, float]] = []
                for item in raw:
                    if isinstance(item, dict):
                        text, delay = item.get("text"), item.get("delay", 0)
                    elif isinstance(item, (list, tuple)) and len(item) == 2:
                        text, delay = item
                    else:
                        continue
                    if str(text or ""):
                        rewritten.append((str(text), max(0.0, as_float(delay, 0.0))))
                if rewritten:
                    return rewritten
        return segments

    async def _try_forward(self, event, reply: str, tool_trace: list, force: bool | None = None,
                           rounds: list | None = None, keep_conclusion_inside: bool = False) -> bool:
        if force is False:
            return False
        platform = event.get_platform() or ""
        adapter = self.sdk.adapter.get(platform)
        if adapter is None:
            return False
        try:
            sends = list(self.sdk.adapter.list_sends(platform))
        except Exception:
            sends = []
        structure_aware = bool(getattr(self.config, "forward_structure_aware", False))
        profile = self.profile_for(platform)
        if force is not True:
            if not self.merges(platform):
                return False
            if not keep_conclusion_inside and not tool_trace and not structure_aware:
                return False
        sections, text_segments = build_sections(
            rounds, reply, tool_trace,
            include_trace=not bool(getattr(self.config, "forward_exclude_trace", False)),
# 卡外直发结论开启时，最终结论不进卡（剔除后卡内只剩过程与中间发言；
# 剔空则下方 not sections 兜底放弃转发，整体回退直发）
            exclude_final_reply=(not keep_conclusion_inside)
            and bool(getattr(self.config, "forward_external_reply", True))
            and bool(str(reply or "").strip()),
            args_chars=as_int(profile.get("forward_args_chars"), 140) or None,
            output_chars=as_int(profile.get("forward_output_chars"), 180) or None,
        )
        if force is not True:
            min_messages = as_int(profile.get("forward_min_messages"), 3)
            if not keep_conclusion_inside:
                if structure_aware:
# D3 结构感知：结构化占比达标、或多段且含代码块/表格才转发；纯寒暄多段直发
                    sig = structure_signals(rounds, reply)
                    structured = (
                        sig["score"] >= STRUCTURE_FORWARD_RATIO
                        or (min_messages and text_segments >= min_messages and (sig["has_code"] or sig["has_table"]))
                    )
                    if not structured:
                        return False
                elif min_messages and text_segments < min_messages:
                    return False
        if not sections:
            return False
        detail_type = "group" if event.is_group_message() else "user"
        if detail_type == "group":
            target_id = str(event.get_group_id() or "")
        else:
            target_id = str(event.get_user_id() or "")
        if not target_id:
            return False
        account = ""
        try:
            account = str(event.get_self_account_id() or "")
        except Exception:
            account = ""
        try:
            user_id, bot_nickname = await self.bot_identity(platform, account=account)
# 会话人格配置了转发显示名（nickname）则覆盖机器人自身昵称
            nickname = bot_nickname
            personas = getattr(self.main, "personas", None)
            if personas is not None:
                try:
                    persona = await personas.aresolve(self._event_chat_key(event))
                    persona_nick = str((persona or {}).get("nickname") or "")
                except Exception:
                    persona_nick = ""
                if persona_nick:
                    nickname = persona_nick
            used = await utils.deliver_forward(adapter, detail_type, target_id, sections, sends,
                                               nickname=nickname, user_id=user_id, account=account)
        except Exception as e:
            self.main.logger.warning(f"forward send failed, fallback to normal reply: {e}")
            return False
        return bool(used)

    def _reply_over_length(self, event, reply: str) -> bool:
        """主回复长度阈值：达到 forward_reply_chars 时整条打包，结论留在卡内。"""
        limit = as_int(self.profile_for(str(event.get_platform() or "")).get("forward_reply_chars"), 0)
        return limit > 0 and len(str(reply or "")) >= limit

    async def _send_plain(self, event, reply: str, quote: bool = False) -> bool:
        """单条发送：方法降级 -> 重试 -> 最终失败入待发队列（D4）。返回是否发送成功。

        quote=True 时引用回复触发消息（event.reply 原生支持，平台无 Reply 修饰自动跳过）。
        """
        used, result, _ = await dispatch_text(
            self.sdk, self.config,
            lambda name, content: event.reply(content, method=name, quote=quote),
            self._reply_methods(event), reply,
            queue=self._event_queue(event), logger=self.main.logger,
        )
        if used:
# H5：记录最近成功发送的 message_id，供撤回使用（各适配器结果结构不一，尽力提取）
            message_id = self._extract_message_id(result)
            if message_id is not None:
                queue = self._event_queue(event) or {}
                self._last_sent[str(queue.get("chat_key") or self._event_chat_key(event))] = {
                    "platform": str(event.get_platform() or ""),
                    "message_id": message_id,
                    "ts": time.time(),
                }
        return bool(used)

    @staticmethod
    def _extract_message_id(result) -> object | None:
        if isinstance(result, dict):
            for key in ("message_id", "messageId"):
                if result.get(key) is not None:
                    return result[key]
            data = result.get("data")
            if isinstance(data, dict) and data.get("message_id") is not None:
                return data["message_id"]
        if isinstance(result, (int, str)) and result:
            return result
        return getattr(result, "message_id", None)

    @contextlib.asynccontextmanager
    async def _sending(self, chat_key: str):
        """回复发送阶段：登记"发送中"并按会话串行化分段发送。

        打断窗口从本条回复自己的首段开始——先清掉此前残留的打断标记，
        保证每条回复至少发出首段（生成期/等待锁期间被打上的标记不作数）。
        """
        lock = self._send_locks.get(chat_key)
        if lock is None:
            if len(self._send_locks) > 1024:
                for key in [k for k, item in self._send_locks.items() if not item.locked()]:
                    self._send_locks.pop(key, None)
            lock = self._send_locks[chat_key] = asyncio.Lock()
        async with lock:
            self._sending_now.add(chat_key)
            try:
                self._interrupted.discard(chat_key)
                yield
            finally:
                self._sending_now.discard(chat_key)

    async def _send_split(self, event, reply: str, quote: bool = False,
                          allow_short_burst: bool = False) -> None:
        profile = self.profile_for(str(event.get_platform() or ""))
        segments = plan_segments(reply, profile, rng=self._rng, allow_short_burst=allow_short_burst)
        if segments and allow_short_burst:
            self._dbg(f"short-line burst: {len(segments)} segments")
        if not segments:
            segments = [(reply, 0.0)]
        segments = await self._emit_deliver_hook(event, segments)
        queue = self._event_queue(event)
        chat_key = str((queue or {}).get("chat_key") or self._event_chat_key(event))
        async with self._sending(chat_key):
            await self._send_split_segments(event, segments, chat_key, queue=queue, quote=quote)

    async def _send_split_segments(self, event, segments, chat_key: str,
                                   queue: dict | None = None, quote: bool = False) -> None:
# H3 响应预算：生成耗时吃掉预算时降级——延迟减半 → 归零 → 全部合并为一条发出
        left = self.budget_left(chat_key)
        if left is not None:
            needed = sum(max(0.0, d) for _, d in segments)
            if left <= 0:
                segments = [("\n\n".join(t for t, _ in segments), 0.0)]
            elif needed > left:
                segments = [(t, d / 2 if d > 0 else 0.0) for t, d in segments]
        for index, (text, delay) in enumerate(segments):
            if delay > 0:
                await self._sleep_interruptible(chat_key, delay)
# H3 硬打断：未发送的段作废（已发出的照发），本轮到此为止；首段必发
            if index and self.take_interrupt(chat_key):
                dropped = "\n".join(t for t, _ in segments[index:])
                self.main.logger.warning(
                    f"reply interrupted, dropped {len(segments) - index} segment(s) "
                    f"({len(dropped)} chars): {utils.truncate(dropped, 120)}"
                )
                break
            if await self._send_plain(event, text, quote=quote and index == 0):
                continue
# D4：分段中途失败——失败段已入队，剩余段一并入队，不中断已发段
            if queue is not None:
                for rest, _ in segments[index + 1:]:
                    entry = dict(queue)
                    entry.update({"text": rest, "ts": time.time()})
                    await enqueue_pending(self.sdk, self.config, queue["chat_key"], entry)
            break

    async def _send_media_reply(self, event, parts, quote: bool = False,
                                allow_short_burst: bool = False) -> None:
        """带内联媒体标记的回复：文本按段切分，媒体按原顺序插入发送。

        媒体回复走闲聊语境，不进转发卡；语音发送失败降级为文字（内容不丢），
        表情失败直接省略——标记本身绝不原样发给用户。
        """
        profile = self.profile_for(str(event.get_platform() or ""))
        queue = self._event_queue(event)
        chat_key = str((queue or {}).get("chat_key") or self._event_chat_key(event))
        async with self._sending(chat_key):
            await self._send_media_reply_parts(event, parts, chat_key, queue=queue,
                                               quote=quote, allow_short_burst=allow_short_burst,
                                               profile=profile)

    async def _send_media_reply_parts(self, event, parts, chat_key: str,
                                      queue: dict | None = None, quote: bool = False,
                                      allow_short_burst: bool = False, profile=None) -> None:
        if profile is None:
            profile = self.profile_for(str(event.get_platform() or ""))
        left = self.budget_left(chat_key)
        first_text = True
        for kind, value in parts:
            if kind != "text":
                sent = await self.media.send(event, kind, value)
                if not sent:
                    if kind == "voice" and str(value).strip():
                        self._dbg("voice marker degraded to text")
                        sent = await self._send_plain(event, value, quote=quote and first_text)
                        first_text = False
                    else:
                        self._dbg(f"{kind} marker skipped (no provider or send failed)")
                continue
            if not str(value).strip():
                continue
            segments = plan_segments(value, profile, rng=self._rng, allow_short_burst=allow_short_burst)
            if not segments:
                segments = [(value, 0.0)]
            segments = await self._emit_deliver_hook(event, segments)
# H3 响应预算与 _send_split 同口径：延迟减半 → 归零 → 合并一条
            if left is not None:
                needed = sum(max(0.0, d) for _, d in segments)
                if left <= 0:
                    segments = [("\n\n".join(t for t, _ in segments), 0.0)]
                elif needed > left:
                    segments = [(t, d / 2 if d > 0 else 0.0) for t, d in segments]
            for index, (text, delay) in enumerate(segments):
                if delay > 0:
                    await self._sleep_interruptible(chat_key, delay)
                if index and self.take_interrupt(chat_key):
                    self.main.logger.warning("reply interrupted, dropped remaining media reply")
                    return
                if await self._send_plain(event, text, quote=quote and first_text):
                    first_text = False
                    continue
# D4：失败段已入队，剩余文本段一并入队（媒体不重放）
                if queue is not None:
                    for rest, _ in segments[index + 1:]:
                        entry = dict(queue)
                        entry.update({"text": rest, "ts": time.time()})
                        await enqueue_pending(self.sdk, self.config, queue["chat_key"], entry)
                return

    async def deliver_reply(self, event, reply: str, tool_trace: list, force: bool | None = None,
                            rounds: list | None = None, origin: str = "chat") -> None:
        try:
            limit = as_int(getattr(self.config, "media_marker_max", 3), 3)
            if bool(getattr(self.config, "media_markers", True)):
                parts = media.split_reply(reply, limit=limit)
                text_reply = reply if not media.has_media(parts) else media.text_of(parts)
            else:
                text_reply = media.strip_markers(reply)
                parts = [("text", text_reply)]
# 只剩被剥掉的标记（或本身为空）：没有可发送内容，避免发出空气泡
            if not media.has_media(parts) and not str(text_reply or "").strip():
                return
            if self._is_recap(text_reply, tool_trace):
                self.main.logger.info("reply suppressed as send recap")
                return
            await self._replay_pending(self._event_chat_key(event))
            quote = self.quote_enabled(event, origin)
# 短行连发：仅闲聊路径（无工具轮次、非任务/面板来源）且人化节奏开启时允许
            allow_burst = (
                not tool_trace
                and str(origin or "chat") in ("chat", "plugin")
                and bool(getattr(self.config, "rhythm_humanize", True))
            )
            if media.has_media(parts):
                await self._send_media_reply(event, parts, quote=quote, allow_short_burst=allow_burst)
                return
            over_length = self._reply_over_length(event, text_reply)
            if await self._try_forward(event, text_reply, tool_trace, force=force, rounds=rounds,
                                       keep_conclusion_inside=over_length):
# 卡外直发结论：转发卡只装过程与中间发言，最终结论以普通消息直发到卡外
# （结论仍在卡内重复时可关闭 forward_external_reply；长度阈值触发的打包结论已在卡内，不再外发）
                if (not over_length) \
                        and bool(getattr(self.config, "forward_external_reply", True)) and str(text_reply or "").strip():
                    profile = self.profile_for(str(event.get_platform() or ""))
                    if force is not True and profile.get("reply_split", "paragraph") == "paragraph":
                        await self._send_split(event, text_reply, quote=quote, allow_short_burst=allow_burst)
                    else:
                        await self._send_plain(event, text_reply, quote=quote)
                return
            profile = self.profile_for(str(event.get_platform() or ""))
            if force is not True and profile.get("reply_split", "paragraph") == "paragraph":
                await self._send_split(event, text_reply, quote=quote, allow_short_burst=allow_burst)
                return
            await self._send_plain(event, text_reply, quote=quote)
        finally:
            self.end_budget(self._event_chat_key(event))

    async def _replay_pending(self, chat_key: str) -> bool:
        """D4 失败重放：顺带尝试重放队首一条；失败保留队列（每个 chat_key 每进程只试一次）。"""
        if not chat_key or chat_key in self._replay_tried:
            return False
        self._replay_tried.add(chat_key)
        try:
            data = await self.sdk.storage.aget(pending_key(chat_key), []) or []
        except Exception:
            return False
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            return False
        entry = data[0]
        platform = str(entry.get("platform") or "")
        detail_type = str(entry.get("detail_type") or "user")
        target_id = str(entry.get("target_id") or "")
        text = str(entry.get("text") or "")
        adapter = self.sdk.adapter.get(platform) if platform else None
        if adapter is None or not target_id or not text:
            return False
        try:
            sends = list(self.sdk.adapter.list_sends(platform))
        except Exception:
            sends = []
        methods = [m for m in utils.REPLY_PREFERENCE if not sends or m in sends]
        if "Text" not in methods:
            methods.append("Text")
        _account = ""
        raw_key = str(entry.get("chat_key") or "")
        if raw_key and "@" in raw_key.rsplit(":", 2)[-1]:
            _account = raw_key.rsplit("@", 1)[1] or ""
        _chain = adapter.Send
        if _account:
            _chain = _chain.Using(_account)
        _chain = _chain.To(detail_type, target_id)
        used, _, last_error = await dispatch_text(
            self.sdk, self.config,
            lambda name, content: getattr(_chain, name)(content),
            methods, text, queue=None, logger=self.main.logger,
        )
        if not used:
            # 不可送达死信（无好友/目标不存在）：留在队列里每次启动都会原样撞墙——直接丢弃
            if is_undeliverable(last_error):
                try:
                    await self.sdk.storage.aset(pending_key(chat_key), data[1:])
                    self.main.logger.warning(
                        f"pending send dropped (undeliverable target {platform}/{detail_type}/{target_id}): {last_error}"
                    )
                except Exception:
                    pass
            return False
        try:
            await self.sdk.storage.aset(pending_key(chat_key), data[1:])
        except Exception:
            pass
        self.main.logger.info(f"replayed pending send for {chat_key}")
        return True

    async def replay_pending(self, chat_key: str) -> bool:
        """公开重放入口（可供电平启动/定时任务调用；不占用"每进程一次"名额）。"""
        self._replay_tried.discard(chat_key)
        return await self._replay_pending(chat_key)

    async def send_segments(self, platform: str, detail_type: str, target_id: str, segments,
                            from_tools: bool = False, chat_key: str = "") -> None:
        adapter = self.sdk.adapter.get(platform)
        if adapter is None:
            self.main.logger.warning(texts.t("adapter_not_found", platform=platform))
            return
        target_type = detail_type if detail_type in ("group", "channel") else "user"
# 多账户后端：会话键带 @账户 后缀时必须绑该账户发送（适配器默认账户会张冠李戴）
        account = ""
        if chat_key and "@" in str(chat_key).rsplit(":", 2)[-1]:
            account = str(chat_key).rsplit("@", 1)[1] or ""
        try:
            sends = list(self.sdk.adapter.list_sends(platform))
        except Exception:
            sends = []
        if self.merges(platform) and from_tools:
            try:
# 转发卡身份：与事件路径 _try_forward 同源——bot uin/nickname + 会话人格 nickname 覆盖。
# 缺了节点 nickname 为空，QQ 客户端回退显示裸 uin（"643319481的聊天记录"的根源）
                user_id, bot_nickname = await self.bot_identity(platform)
                nickname = bot_nickname
                personas = getattr(self.main, "personas", None)
                if personas is not None and chat_key:
                    try:
                        persona = await personas.aresolve(chat_key)
                        persona_nick = str((persona or {}).get("nickname") or "")
                    except Exception:
                        persona_nick = ""
                    if persona_nick:
                        nickname = persona_nick
                used = await utils.deliver_forward(
                    adapter,
                    target_type,
                    target_id,
                    [segment for _, segment in segments],
                    sends,
                    nickname=nickname,
                    user_id=user_id,
                    account=account,
                )
                if used:
                    return
            except Exception as e:
                self.main.logger.warning(f"forward send failed, fallback: {e}")
        methods = [m for m in ("Markdown", "Html", "Text") if not sends or m in sends]
        if "Text" not in methods:
            methods.append("Text")
        queue = {
            "chat_key": chat_key or f"{platform}:{target_type}:{target_id}",
            "platform": platform,
            "detail_type": target_type,
            "target_id": target_id,
        }
        for delay, segment in segments:
            if delay and delay > 0:
                await asyncio.sleep(delay)
            _chain = adapter.Send
            if account:
                _chain = _chain.Using(account)
            _chain = _chain.To(target_type, target_id)
            used, _, _ = await dispatch_text(
                self.sdk, self.config,
                lambda name, content: getattr(_chain, name)(content),
                methods, segment, queue=queue, logger=self.main.logger,
            )
            if not used:
                self.main.logger.warning(f"send to {platform}/{target_type}/{target_id} failed, queued")
                return
