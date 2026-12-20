"""运行期 mixin 的宿主属性契约（类型检查用，不包含运行逻辑）。"""

from __future__ import annotations

from typing import Any


class RuntimeHost:
    """Main 提供给 runtime mixin 的属性与方法面的类型占位。"""

    cfg: Any
    sdk: Any
    logger: Any
    rt: Any
    sessions: Any
    conversations: Any
    personas: Any
    registry: Any
    pool: Any
    runner: Any
    scheduler: Any
    skills: Any
    mcp: Any
    knowledge: Any
    memory: Any
    extensions: Any
    delivery: Any
    eco: Any
    docs: Any
    triggers: Any
    flows: Any
    participation: Any
    takeover: Any
    spawn: Any
    is_admin: Any
    record_usage: Any
    run_prompt: Any
    run_data_migrations: Any
    _cmd_agent: Any
    _digest_subagent: Any
    _end_handover: Any
    _handover_state_invalidate: Any
    _health_probe_loop: Any
    _health_probe_once: Any
    _inbox_notice: Any
    _lock_for: Any
    _master_checker: Any
    _on_load_locked: Any
    _on_message: Any
    _on_notice: Any
    _on_request: Any
    _on_subagent_done: Any
    _register_builtin_tools: Any
    _register_dashboard: Any
    _register_handlers: Any
    _register_home_entry: Any
    _register_subagent_listener: Any
    _start_health_probe: Any
    _startup: Any
