from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RuntimeState:
    """进程内瞬态状态（Main.state）。"""

    msg_claims: dict = field(default_factory=dict)
    bot_chain: dict = field(default_factory=dict)
    chat_locks: dict = field(default_factory=dict)
    pending: dict = field(default_factory=dict)
    waiting: dict = field(default_factory=dict)
    merge_timers: dict = field(default_factory=dict)
    last_reply_ts: dict = field(default_factory=dict)
    proactive_recent: dict = field(default_factory=dict)
    interrupted_notes: dict = field(default_factory=dict)
    rate_window: dict = field(default_factory=dict)
    rate_notice_shown: dict = field(default_factory=dict)
    handover_cache: dict = field(default_factory=dict)
    event_inbox: dict = field(default_factory=dict)
    notice_rate: dict = field(default_factory=dict)
    join_buffer: dict = field(default_factory=dict)
    recent_friend_greeted: dict = field(default_factory=dict)
    recent_join_greeted: dict = field(default_factory=dict)
    burst_last: dict = field(default_factory=dict)
    takeover: dict = field(default_factory=dict)
    plugin_settings_catalog: dict = field(default_factory=dict)
    pending_confirms: set = field(default_factory=set)
    request_decisions: dict = field(default_factory=dict)
    self_join_reports: dict = field(default_factory=dict)
