"""QvQChat 命令树。"""

from __future__ import annotations

from .spec import Access, CommandGroup, CommandSpec

__all__ = ["COMMANDS", "GROUPS"]

GROUPS: tuple[CommandGroup, ...] = (
    CommandGroup("session", "cmd_menu_g_session", "cmd_group_session_desc"),
    CommandGroup("agent", "cmd_menu_g_agent", "cmd_group_agent_desc"),
    CommandGroup("automation", "cmd_menu_g_run", "cmd_group_automation_desc"),
    CommandGroup("system", "cmd_menu_g_sys", "cmd_group_system_desc"),
)

COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec(("help",), "_h_help", Access.MEMBER, "menu_help", "help [group|command]", "system"),
    CommandSpec(("session", "status"), "_h_session_status", Access.MEMBER, "menu_session_status", group="session"),
    CommandSpec(("session", "reset"), "_h_session_reset", Access.ADMIN, "menu_reset", group="session"),
    CommandSpec(("session", "compact"), "_h_session_compact", Access.ADMIN, "menu_compact", group="session"),
    CommandSpec(
        ("session", "rewind"), "_h_session_rewind", Access.MEMBER, "menu_rewind", "session rewind [n]", "session"
    ),
    CommandSpec(
        ("session", "takeover"),
        "_h_session_takeover",
        Access.ADMIN,
        "menu_takeover",
        "session takeover [minutes]",
        "session",
    ),
    CommandSpec(("session", "release"), "_h_session_release", Access.ADMIN, "menu_release", group="session"),
    CommandSpec(("session", "mute"), "_h_session_mute", Access.ADMIN, "cmd_desc_mute", group="session"),
    CommandSpec(("session", "unmute"), "_h_session_unmute", Access.ADMIN, "cmd_desc_unmute", group="session"),
    CommandSpec(("persona",), "_h_persona", Access.MEMBER, "menu_persona", group="agent"),
    CommandSpec(("persona", "set"), "_h_persona_set", Access.ADMIN, "menu_persona_set", "persona set <id>", "agent"),
    CommandSpec(("persona", "start"), "_h_persona_start", Access.ADMIN, "menu_start", group="agent"),
    CommandSpec(("memory",), "_h_memory", Access.MEMBER, "menu_memories", group="agent"),
    CommandSpec(
        ("memory", "clear"),
        "_h_memory_clear_usage",
        Access.ADMIN,
        "menu_memories_clear",
        "memory clear <profile|facts|chat>",
        "agent",
    ),
    CommandSpec(
        ("memory", "clear", "profile"),
        "_h_memory_clear_profile",
        Access.MASTER,
        "menu_memory_clear_profile",
        "memory clear profile confirm",
        "agent",
    ),
    CommandSpec(
        ("memory", "clear", "facts"),
        "_h_memory_clear_facts",
        Access.MASTER,
        "menu_memory_clear_facts",
        "memory clear facts confirm",
        "agent",
    ),
    CommandSpec(
        ("memory", "clear", "chat"),
        "_h_memory_clear_chat",
        Access.ADMIN,
        "menu_memory_clear_chat",
        "memory clear chat confirm",
        "agent",
    ),
    CommandSpec(("todo",), "_h_todo", Access.MEMBER, "menu_todo", group="agent"),
    CommandSpec(("todo", "done"), "_h_todo_done", Access.MEMBER, "menu_todo_done", "todo done <id>", "agent"),
    CommandSpec(("todo", "clear"), "_h_todo_clear", Access.MASTER, "menu_todo_clear", "todo clear confirm", "agent"),
    CommandSpec(("usage",), "_h_usage", Access.MEMBER, "menu_usage", group="agent"),
    CommandSpec(("task",), "_h_task", Access.MEMBER, "menu_tasks", "task [all]", "automation"),
    CommandSpec(("task", "run"), "_h_task_run", Access.ADMIN, "menu_task_run", "task run <id>", "automation"),
    CommandSpec(("trigger",), "_h_trigger", Access.MEMBER, "menu_trigger", group="automation"),
    CommandSpec(("policy",), "_h_policy", Access.MEMBER, "cmd_desc_policy", group="automation"),
    CommandSpec(
        ("policy", "priority"),
        "_h_policy_priority",
        Access.ADMIN,
        "cmd_desc_policy",
        "policy priority high|normal|low",
        "automation",
    ),
    CommandSpec(
        ("policy", "lowtoken"),
        "_h_policy_lowtoken",
        Access.ADMIN,
        "cmd_desc_lowtoken",
        "policy lowtoken on|off",
        "automation",
    ),
    CommandSpec(
        ("policy", "budget"),
        "_h_policy_budget",
        Access.ADMIN,
        "cmd_desc_budget",
        "policy budget <tokens>",
        "automation",
    ),
    CommandSpec(
        ("trigger", "set"), "_h_trigger_set", Access.ADMIN, "menu_trigger_set", "trigger set <mode>", "automation"
    ),
    CommandSpec(("listen",), "_h_listen", Access.ADMIN, "menu_listen", "listen <on|off>", "automation"),
    CommandSpec(
        ("handover", "start"),
        "_h_handover_start",
        Access.ADMIN,
        "menu_handover_start",
        "handover start <setup>",
        "automation",
    ),
    CommandSpec(("handover", "status"), "_h_handover_status", Access.ADMIN, "menu_handover_status", group="automation"),
    CommandSpec(("handover", "off"), "_h_handover_off", Access.ADMIN, "menu_handover_off", group="automation"),
    CommandSpec(("status",), "_h_status", Access.MEMBER, "menu_status", group="system"),
    CommandSpec(("whoami",), "_h_whoami", Access.MEMBER, "menu_whoami", group="system"),
    CommandSpec(("quota",), "_h_quota", Access.MEMBER, "menu_quota", group="system"),
    CommandSpec(("health",), "_h_health", Access.ADMIN, "menu_health", group="system"),
    CommandSpec(("jobs",), "_h_jobs", Access.ADMIN, "menu_subjobs", group="system"),
    CommandSpec(("jobs", "cancel"), "_h_jobs_cancel", Access.ADMIN, "menu_jobs_cancel", "jobs cancel <key>", "system"),
)
