"""授权与管理员判定：框架主人、管理员名单、工具权限。"""

from __future__ import annotations

from ..shared import texts, utils

AUDIT_KEY = "QvQChat:audit"

LOCAL_ORIGINS = ("dashboard", "rpc")


def _master_config_users() -> object:
    try:
        from ErisPulse.runtime.frame_config import get_master_config

        return (get_master_config() or {}).get("users")
    except Exception:
        return None


def _flatten_masters(data) -> tuple[set[str], dict[str, set[str]]]:
    global_ids: set[str] = set()
    platform_ids: dict[str, set[str]] = {}

    def walk(node, platform: str) -> None:
        if isinstance(node, (list, tuple, set)):
            ids = {str(i) for i in node if str(i).strip()}
            if platform in ("", "global"):
                global_ids.update(ids)
            else:
                platform_ids.setdefault(platform, set()).update(ids)
            return
        if not isinstance(node, dict):
            text = str(node).strip()
            if text:
                if platform in ("", "global"):
                    global_ids.add(text)
                else:
                    platform_ids.setdefault(platform, set()).add(text)
            return
        for key, value in node.items():
            name = str(key).strip()
            if name.lower() == "global":
                walk(value, "global")
            elif platform and platform != "global":
                walk(value, platform)
            else:
                walk(value, name)

    walk(data, "")
    return global_ids, platform_ids


def framework_masters() -> tuple[set[str], dict[str, set[str]]]:
    """直接读取框架主人表（不依赖 is_master 的版本行为）。"""
    try:
        from ErisPulse.Core import master as master_manager

        data = master_manager.list()
    except Exception:
        data = None
    if isinstance(data, (dict, list)):
        global_ids, platform_ids = _flatten_masters(data)
        if global_ids or platform_ids:
            return global_ids, platform_ids
    users = _master_config_users()
    if isinstance(users, (list, dict)):
        return _flatten_masters(users)
    return set(), {}


def _platform_matches(config_platform: str, actual_platform: str) -> bool:
    config_platform = str(config_platform or "").strip().lower()
    actual_platform = str(actual_platform or "").strip().lower()
    if not config_platform or not actual_platform:
        return False
    if config_platform == actual_platform:
        return True
    if config_platform.endswith("*") and actual_platform.startswith(config_platform[:-1]):
        return True
    return actual_platform.startswith(config_platform) or config_platform.startswith(actual_platform)


def is_framework_master(user_id: str, platform: str = "") -> bool:
    """是否为框架主人（全局，或本平台的平台主人）。"""
    uid = str(user_id or "")
    if not uid:
        return False
    global_ids, platform_ids = framework_masters()
    if uid in global_ids:
        return True
    for configured, ids in platform_ids.items():
        if uid in ids and _platform_matches(configured, platform):
            return True
    return False


def is_admin_user(
    config, user_id: str, origin: str = "chat", platform: str = "", master_checker=None, logger=None
) -> bool:
    """管理员判定：本地来源 > 框架主人（is_master 或直读主人表）> admins 名单。"""
    if origin in LOCAL_ORIGINS:
        return True
    uid = str(user_id or "")
    if master_checker is not None:
        try:
            if master_checker(platform, uid):
                return True
        except Exception as e:
            _warn_once(logger, f"master_checker failed ({platform}/{uid}): {e}")
    if is_framework_master(uid, platform):
        return True
    admins = [str(a) for a in (getattr(config, "admins", []) or [])]
    return bool(admins) and uid in admins


_WARNED: set[str] = set()


def _warn_once(logger, message: str) -> None:
    key = message[:80]
    if key in _WARNED:
        return
    _WARNED.add(key)
    if logger is not None:
        try:
            logger.warning(message)
        except Exception:
            pass


def _match_tool_rules(name: str, rules) -> bool:
    return utils.match_pattern(name, rules)


def tool_allowed(
    config, tool, user_id: str, origin: str = "chat", platform: str = "", master_checker=None
) -> tuple[bool, str]:
    if is_admin_user(config, user_id, origin, platform, master_checker):
        return True, ""
    deny = (
        False,
        texts.t(
            "tool_permission_denied",
            tool=getattr(tool, "name", str(tool)),
            user_id=str(user_id) or "unknown",
            platform=platform or "unknown",
        ),
    )
    if _match_tool_rules(getattr(tool, "name", str(tool)), getattr(config, "admin_tools", None) or []):
        return deny
    if getattr(tool, "access", "admin") == "safe":
        return True, ""
    if _match_tool_rules(getattr(tool, "name", str(tool)), getattr(config, "safe_tools", []) or []):
        return True, ""
    return deny
