"""聊天侧宿主契约
Main 提供给 chat 包各 mixin 的属性与跨 mixin 方法的类型声明。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine

    from ..agent.persona import PersonaManager
    from ..agent.runner import AgentRunner
    from ..agent.tools import ToolContext, ToolRegistry
    from ..conversation.delivery import Delivery
    from ..conversation.memory import MemoryStore
    from ..conversation.service import ConversationService
    from ..engine.pool import ModelPool
    from ..runtime.config import QvQConfig
    from ..runtime.scheduler import Scheduler
    from ..runtime.state import RuntimeState
    from .card_ui.model import Card

__all__ = ["ChatHost"]


class ChatHost:
    """聊天侧 mixin 的宿主契约

    {!--< internal-use >!--}
    只含类型声明，运行期不产生任何属性或方法：`Main` 的 MRO 中本类排在提供实现的 mixin 之前，
    任何带方法体的成员都会遮蔽真正的实现。带默认参数的方法以 `Callable[..., T]` 声明。

    :attribute cfg: [QvQConfig] 模块配置，由 BaseModule 的同名属性访问器提供
    :attribute sdk: [Any] 框架 SDK 对象
    :attribute logger: [Any] 模块日志对象
    :attribute rt: [RuntimeState] 进程内瞬态状态
    :attribute sessions: [ConversationService] 会话服务
    :attribute delivery: [Delivery] 投递器
    :attribute runner: [AgentRunner] 智能体循环
    :attribute pool: [ModelPool] 模型池
    :attribute registry: [ToolRegistry] 工具注册表
    :attribute personas: [PersonaManager] 人格管理器
    :attribute memory: [MemoryStore] 长期记忆
    :attribute scheduler: [Scheduler] 定时任务
    :attribute takeover: [dict[str, dict[str, Any]]] 会话接管租约，键为 chat_key
    :attribute spawn: [Callable] 后台任务启动器
    :attribute is_admin: [Callable] 管理员判定，参数为 user_id、origin、platform
    :attribute record_usage: [Callable] 用量入账，参数为 chat_key、usage、model、origin
    :attribute run_prompt: [Callable] 合成上下文运行，返回回复文本
    :attribute diagnose_admin: [Callable] 管理员判定诊断
    """

    if TYPE_CHECKING:

        @property
        def cfg(self) -> QvQConfig: ...

        @cfg.setter
        def cfg(self, value: QvQConfig) -> None: ...

        @property
        def takeover(self) -> dict[str, dict[str, Any]]: ...

    sdk: Any
    logger: Any
    rt: RuntimeState
    sessions: ConversationService
    delivery: Delivery
    runner: AgentRunner
    pool: ModelPool
    registry: ToolRegistry
    personas: PersonaManager
    memory: MemoryStore
    scheduler: Scheduler
    spawn: Callable[[Coroutine[Any, Any, Any]], Any]
    is_admin: Callable[..., bool]
    record_usage: Callable[[str, dict[str, Any], str, str], Awaitable[None]]
    run_prompt: Callable[..., Awaitable[str]]
    diagnose_admin: Callable[..., Any]

    _answers_pending_confirm: Callable[[str, str, str], bool]
    _auto_interrupt_decide: Callable[[str, Any, str], Awaitable[tuple[str, str, str]]]
    _batch_message: Callable[..., None]
    _chat_confirmer: Callable[[ToolContext, str, int], Awaitable[bool]]
    _chat_ctx: Callable[..., ToolContext]
    _chat_key_of: Callable[[Any], str]
    _cmd_handover: Callable[[Any, str, list[str]], Awaitable[None]]
    _cmd_start: Callable[[Any, str, str], Awaitable[None]]
    _cmd_todo: Callable[[Any, str, str, list[str]], Awaitable[None]]
    _command_home: Callable[[Any], Awaitable[None]]
    _command_role: Callable[[Any], str]
    _drain_waiting: Callable[[str], None]
    _dup_delivery_gate: Callable[[Any, str], bool]
    _emit_and_label: Callable[[Any, list[Any], str, bool, str, str], Awaitable[tuple[Any, ...]]]
    _emit_bg: Callable[[str, dict[str, Any]], None]
    _end_handover: Callable[[str, dict[str, Any]], Awaitable[None]]
    _event_self_id: Callable[[Any], str]
    _event_summary: Callable[[Any, str], str]
    _extract_images: Callable[[Any], list[str]]
    _forward_payload: Callable[[Any], tuple[str, list[Any]]]
    _handover_state: Callable[[str], Awaitable[dict[str, Any] | None]]
    _handover_state_invalidate: Callable[[str], None]
    _handle_auto_decision: Callable[..., Awaitable[bool | str]]
    _has_reply_segment: Callable[[Any], bool]
    _ingest_event_files: Callable[[Any, str], Awaitable[str]]
    _is_sibling_bot: Callable[[Any, str], bool]
    _self_identity_ids: Callable[[Any], set[str]]
    _self_identity_parts: Callable[[Any, str], tuple[str, str, str]]
    _self_bot_nickname: Callable[[str, set[str]], str]
    _bot_name: Callable[[str, str], str]
    _mention_ids: Callable[[Any], list[str]]
    _mention_labels: Callable[..., Awaitable[list[str]]]
    _mutes_note: Callable[[str], Awaitable[str]]
    _over_token_limit: Callable[[str], Awaitable[bool]]
    _platform_bots: Callable[[str], set[str]]
    _process_handover: Callable[..., Awaitable[None]]
    _process_locked: Callable[..., Awaitable[None]]
    _profile_user_of: Callable[[Any, str, str], str]
    _quote_content: Callable[..., Awaitable[str]]
    _quote_targets_me: Callable[[Any], Awaitable[bool]]
    _resolve_event_images: Callable[[Any], Awaitable[list[str]]]
    _scene_context: Callable[
        [Any, Any, str, str], Awaitable[tuple[ToolContext, bool, str, str, str] | None]
    ]
    _scene_memo_push: Callable[[str, str], Awaitable[None]]
    _seed_history: Callable[..., Awaitable[list[Any]]]
    _send_card: Callable[[Any, Card], Awaitable[None]]
    _sender_name: Callable[[Any], str]
    _to_model_image: Callable[..., str]
    _trigger_mode_of: Callable[[str], Awaitable[str]]
    _usage_today: Callable[[], Awaitable[dict[str, Any]]]
    _enqueue_waiting: Callable[..., None]
