from __future__ import annotations

import asyncio
import inspect
import json
import time
from pathlib import Path

from ..shared import texts, utils
from ..agent.tools import Tool, ToolContext, ToolRegistry

OBJECT_PARAMS = {"type": "object", "properties": {}, "required": []}
REPLY_PREFERENCE = utils.REPLY_PREFERENCE


def _schema(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required}


def _s(**simple) -> dict:
    return simple


def pick_send_method(sends: list) -> str:
    available = set(sends or [])
    for name in REPLY_PREFERENCE:
        if not available or name in available:
            return name
    return "Text"


def _chain_rules(chain, rules: dict | None):
    for key, value in (rules or {}).items():
        name = str(key).lower()
        if not value:
            continue
        if name == "retry":
            chain = chain.Retry(int(value))
        elif name == "timeout":
            chain = chain.Timeout(float(value))
        elif name == "defer":
            chain = chain.Defer(float(value))
        elif name == "priority" and isinstance(value, (list, tuple)) and value:
            drop = bool(value[1]) if len(value) > 1 else False
            chain = chain.Priority(int(value[0]), drop)
    return chain


def _chain_modifies(chain, modifies: list | None):
    for item in modifies or []:
        if isinstance(item, dict) and item:
            name = next(iter(item))
            args = item[name]
            if isinstance(args, list):
                chain = getattr(chain, name)(*args)
            else:
                chain = getattr(chain, name)(args)
        elif isinstance(item, str) and item:
            chain = getattr(chain, item)()
    return chain


def _record_sent(ctx: ToolContext, platform: str, target_type: str, target_id: str) -> None:
    try:
        ctx.sent_log.append((str(platform), str(target_type), str(target_id)))
    except Exception:
        pass


def _required_send_params(chain, method: str) -> list[str]:
    try:
        params = inspect.signature(getattr(chain, method)).parameters.values()
    except Exception:
        return []
    required: list[str] = []
    for param in params:
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD) or param.name == "self":
            continue
        if param.default is param.empty:
            required.append(param.name)
    return required


def _platform_not_found_msg(ctx: ToolContext, platform: str) -> str:
    try:
        available = [str(n) for n in ctx.sdk.adapter.list_registered()]
    except Exception:
        available = []
    suggest = ""
    if available:
        want = str(platform).lower().replace("-", "").replace("_", "")
        scored = []
        for name in available:
            key = str(name).lower().replace("-", "").replace("_", "")
            if key == want or key.startswith(want) or want.startswith(key) or (len(want) >= 4 and want in key):
                scored.insert(0, name)
        if not scored:
            for name in available:
                key = str(name).lower()
                common = sum(1 for a, b in zip(want, key) if a == b)
                if common >= max(3, len(want) // 2):
                    scored.append(name)
        if scored:
            suggest = texts.t("adapter_suggest", suggestion=scored[0])
    return texts.t(
        "adapter_not_found_suggest",
        platform=platform,
        available=", ".join(available) or "-",
        suggest=suggest,
    )


async def _store_framework_file(ctx: ToolContext, path: str) -> str:
    """把本地文件登记进 ErisPulse 文件后端换取 ep: file_id；后端不可用时回退空串。"""
    file_manager = getattr(getattr(ctx, "sdk", None), "file", None)
    store = getattr(file_manager, "store", None)
    if file_manager is None or not callable(store):
        return ""
    try:
        if not bool(getattr(file_manager, "enabled", True)):
            return ""
        file_id = await store(type="path", name=Path(path).name or "file", path=str(path))
    except Exception as e:
        logger = getattr(getattr(ctx, "main", None), "logger", None)
        if logger is not None:
            logger.debug(f"framework file store failed, fallback to local path: {e}")
        return ""
    return str(file_id or "")


async def send_message(
    ctx: ToolContext,
    platform: str = "",
    target_type: str = "",
    target_id: str = "",
    text: str = "",
    image_url: str = "",
    audio_path: str = "",
    file_path: str = "",
    at: str = "",
    reply_to: str = "",
    method: str = "",
    as_forward: bool = False,
    file_id: str = "",
) -> str:
    file_id = str(file_id or "").strip()
    if not text and not image_url and not audio_path and not file_path and not file_id:
        return texts.t("send_need_content")
    if text:
        text = utils.strip_fake_media_prefix(utils.strip_fake_media_claims(text))
        from ..conversation.media import strip_markers

        text = strip_markers(text)
    resolved_file = ""
    resolved_audio = ""
    if file_path:
        from . import files as file_tools

        try:
            resolved_file = str(file_tools.sandbox_resolve(ctx, file_path, must_exist=True))
        except ValueError as e:
            return f"file_path rejected: {e}"
    if audio_path:
        from . import files as file_tools

        try:
            resolved_audio = str(file_tools.sandbox_resolve(ctx, audio_path, must_exist=True, allow_extra=True))
        except ValueError as e:
            return f"audio_path rejected: {e}"
    if text:
        text = utils.strip_stray_tags(str(text))
    if not platform or not target_type or not target_id:
        cur_platform = str(getattr(ctx, "platform", "") or "")
        cur_target = str(getattr(ctx, "target_id", "") or "")
        cur_type = "group" if str(getattr(ctx, "detail_type", "") or "") == "group" else "user"
        if not cur_platform or not cur_target:
            return texts.t("send_no_session_target")
        platform = platform or cur_platform
        target_type = target_type or cur_type
        target_id = target_id or cur_target
    adapter = ctx.sdk.adapter.get(platform)
    if adapter is None:
        return _platform_not_found_msg(ctx, platform)
    if target_type not in ("user", "group", "channel"):
        return texts.t("target_type_invalid")
    try:
        sends = list(ctx.sdk.adapter.list_sends(platform))
    except Exception:
        sends = []
    if method and sends and method not in sends:
        return texts.t("platform_method_unsupported", platform=platform, method=method, methods=", ".join(sends))

    from ..conversation.delivery import delivery_profile, dispatch_text

    if text and getattr(ctx, "agent_label", "") and bool(getattr(ctx.config, "subagent_label_on", True)):
        label = str(ctx.agent_label)
        if not text.startswith(label):
            text = label + "\n" + text
    profile = delivery_profile(ctx.config, platform)
    threshold = int(profile.get("forward_threshold", 600) or 0)
    forward_attempted = False
    if text and (as_forward or (not method and threshold and len(text) >= threshold)):
        forward_attempted = True
        sections = utils.split_reply_sections(text)
        if sends and "Markdown" not in sends and "Html" not in sends:
            sections = [utils.markdown_to_text(s) for s in sections]
        try:
            fwd_user_id, fwd_nickname = "", ""
            if ctx.main is not None and hasattr(ctx.main.delivery, "bot_identity"):
                try:
                    fwd_user_id, fwd_nickname = await ctx.main.delivery.bot_identity(platform)
                except Exception:
                    pass
            personas = getattr(ctx.main, "personas", None) if ctx.main is not None else None
            if personas is not None:
                try:
                    persona = await personas.aresolve(str(getattr(ctx, "chat_key", "") or ""))
                    persona_nick = str((persona or {}).get("nickname") or "")
                except Exception:
                    persona_nick = ""
                if persona_nick:
                    fwd_nickname = persona_nick
            used = await utils.deliver_forward(
                adapter,
                target_type,
                target_id,
                sections,
                sends,
                nickname=fwd_nickname,
                user_id=fwd_user_id,
                account=str(getattr(ctx, "self_id", "") or ""),
            )
        except Exception as e:
            used = ""
            if ctx.main is not None:
                ctx.main.logger.warning(f"send_message forward failed, fallback: {e}")
        if used:
            _record_sent(ctx, platform, target_type, target_id)
            summary = " / ".join((s2.split("\n", 1)[0] or "…")[:60] for s2 in sections if s2 and s2.strip())
            return texts.t("sent_as_forward", summary=summary[:400])

    chain = adapter.Send
    self_id = str(getattr(ctx, "self_id", "") or "")
    if self_id:
        chain = chain.Using(self_id)
    chain = chain.To(target_type, target_id)
    if reply_to:
        chain = chain.Reply(reply_to)
    if at:
        chain = chain.At(at)

    if method:
        if method not in REPLY_PREFERENCE:
            required = _required_send_params(chain, method)
            if len(required) > 1:
                return texts.t("send_method_needs_params", platform=platform, method=method, params=", ".join(required))
        attempts = [method]
    else:
        attempts = [name for name in REPLY_PREFERENCE if not sends or name in sends]
        if "Text" not in attempts:
            attempts.append("Text")

    used = ""
    result = None
    last_error: Exception | None = None
    undeliverable: Exception | None = None
    if text:
        queue = {
            "chat_key": str(getattr(ctx, "chat_key", "") or f"{platform}:{target_type}:{target_id}"),
            "platform": platform,
            "detail_type": target_type,
            "target_id": target_id,
        }
        logger = ctx.main.logger if ctx.main is not None else None
        used, result, last_error = await dispatch_text(
            ctx.sdk,
            ctx.config,
            lambda name, content: getattr(chain, name)(content),
            attempts,
            text,
            queue=queue,
            logger=logger,
        )
        if last_error is not None:
            from ..conversation.delivery import is_undeliverable

            undeliverable = last_error if is_undeliverable(last_error) else None
    if text and not used:
        detail = str(last_error) if last_error is not None else "send failed"
        if undeliverable is not None:
            return texts.t(
                "send_undeliverable",
                platform=platform,
                target_type=target_type,
                target_id=target_id,
                error=detail[:200],
            )
        return texts.t("tool_error", name="send_message", error=f"{detail}；已转入待发队列")

    if used and text:
        await _persist_sent(ctx, platform, target_type, target_id, text)

    if image_url:
        result = await chain.Image(image_url)
    if resolved_audio:
        audio_ref = await _store_framework_file(ctx, resolved_audio) or resolved_audio
        try:
            result = await chain.Voice(audio_ref)
        except AttributeError:
            return texts.t(
                "platform_method_unsupported", platform=platform, method="Voice", methods=", ".join(sends) or "-"
            )
    if file_id:
        try:
            result = await chain.File(file_id)
        except AttributeError:
            return texts.t(
                "platform_method_unsupported", platform=platform, method="File", methods=", ".join(sends) or "-"
            )
    if resolved_file:
        file_ref = await _store_framework_file(ctx, resolved_file) or resolved_file
        try:
            result = await chain.File(file_ref)
        except AttributeError:
            return texts.t(
                "platform_method_unsupported", platform=platform, method="File", methods=", ".join(sends) or "-"
            )
    if used:
        _record_sent(ctx, platform, target_type, target_id)
    body = utils.to_text(result)
    if used:
        body += "\n" + texts.t("send_method_used", method=used)
    if forward_attempted and used:
        body += "\n" + texts.t("forward_fallback")
    return body


async def send_dsl(
    ctx: ToolContext,
    platform: str,
    target_type: str,
    target_id: str,
    method: str = "Text",
    params: dict | None = None,
    account: str = "",
    modifies: list | None = None,
    rules: dict | None = None,
) -> str:
    adapter = ctx.sdk.adapter.get(platform)
    if adapter is None:
        return _platform_not_found_msg(ctx, platform)
    if target_type not in ("user", "group", "channel"):
        return texts.t("target_type_invalid")
    try:
        chain = adapter.Send
        account = str(account or getattr(ctx, "self_id", "") or "")
        if account:
            chain = chain.Using(account)
        chain = chain.To(target_type, target_id)
        chain = _chain_rules(chain, rules)
        chain = _chain_modifies(chain, modifies)
        result = await getattr(chain, method)(**(params or {}))
    except AttributeError as e:
        return texts.t("senddsl_method_missing", error=str(e))
    except Exception as e:
        return texts.t("senddsl_failed", error=str(e))
    if not utils._send_failed(result):
        _record_sent(ctx, platform, target_type, target_id)
    return utils.to_text(result)


async def _persist_sent(ctx, platform: str, target_type: str, target_id: str, text: str) -> None:
    main = getattr(ctx, "main", None)
    sessions = getattr(main, "sessions", None) if main is not None else None
    if sessions is None:
        return
    origin_key = str(getattr(ctx, "chat_key", "") or "")
    target_key = f"{platform}:{'group' if target_type == 'group' else 'user'}:{target_id}"
    body = "[通过工具发送] " + str(text or "")
    try:
        if origin_key:
            await sessions.append(origin_key, "assistant", body)
        if target_key != origin_key:
            await sessions.append(target_key, "assistant", str(text or ""))
    except Exception:
        pass


async def list_services(ctx, module: str = "") -> str:

    try:
        catalog = ctx.sdk.module.services() or {}
    except Exception as e:
        return f"services unavailable: {e}"
    if module:
        catalog = {str(module): catalog.get(str(module), [])}
    lines: list[str] = []
    for name in sorted(catalog):
        services = catalog[name]
        if not isinstance(services, list):
            continue
        for svc in services:
            if not isinstance(svc, dict):
                continue
            params = svc.get("parameters")
            param_text = ""
            if isinstance(params, dict) and params:
                param_text = ", ".join(str(k) for k in params)
            description = str(svc.get("description") or "")
            lines.append(f"{name}.{svc.get('name')}({param_text}) - {description}")
    return "\n".join(lines) or texts.t("services_none")


async def call_adapter_api(
    ctx: ToolContext, platform: str, endpoint: str, params: dict | None = None, account: str = ""
) -> str:
    adapter = ctx.sdk.adapter.get(platform)
    if adapter is None:
        return texts.t("adapter_not_found", platform=platform)
    kwargs = dict(params or {})
    acct = str(account or getattr(ctx, "self_id", "") or "")
    if acct:
        acct = utils.resolve_account_name(adapter, acct)
        kwarg = utils.account_api_kwarg(adapter)
        try:
            result = await adapter.call_api(endpoint, **{kwarg: acct}, **kwargs)
        except (TypeError, ValueError) as e:
            ctx.main.logger.debug(f"adapter api account bind failed ({platform}.{acct}): {e}")
            result = await adapter.call_api(endpoint, **kwargs)
    else:
        result = await adapter.call_api(endpoint, **kwargs)
    return utils.to_text(result)


async def handle_request(
    ctx: ToolContext,
    platform: str,
    request_id: str,
    action: str = "accept",
    account: str = "",
    sub_type: str = "",
    group_id: str = "",
) -> str:
    adapter = ctx.sdk.adapter.get(platform)
    if adapter is None:
        return texts.t("adapter_not_found", platform=platform)
    action = str(action).lower()
    if action not in ("accept", "reject"):
        return texts.t("request_action_invalid", action=action)
    scope = ctx.request_scope
    if scope and (str(scope.get("platform") or "") != platform or str(scope.get("request_id") or "") != str(request_id)):
        return texts.t("request_failed", error="request is outside this run's scope")
    if scope:
        sub_type = str(scope.get("sub_type") or "")
        group_id = str(scope.get("group_id") or "")
    try:
        account = str(account or getattr(ctx, "self_id", "") or "")
        expected_account = str(scope.get("account") or "")
        if expected_account == "default":
            expected_account = str(ctx.self_id or "")
        if scope:
            account = account or expected_account
        if account:
            account = utils.resolve_account_name(adapter, account)
        if scope:
            expected = utils.resolve_account_name(adapter, expected_account) if expected_account else ""
            if account != expected:
                return texts.t("request_failed", error="account is outside this run's scope")
        request = adapter.Request(str(request_id))
        if account:
            request = request.Using(account)
        extra = await _request_route_kwargs(ctx, account, str(request_id), sub_type, group_id)
        operation = getattr(request, action, None)
        if not callable(operation):
            return texts.t("request_action_invalid", action=action)
        if scope:
            if scope.get("_attempted"):
                return texts.t("request_failed", error="this request already has a handling attempt")
            scope["_attempted"] = True
        result = operation(**extra)
        if inspect.isawaitable(result):
            result = await result
        if utils._send_failed(result):
            return texts.t("request_failed", error="platform rejected the request operation")
        try:
            main = getattr(ctx, "main", None)
            rt = getattr(main, "rt", None)
            tracker = getattr(rt, "request_decisions", None)
            if isinstance(tracker, dict):
                tracker[(str(platform), str(account), str(request_id))] = {
                    "action": action,
                    "run_id": ctx.run_id,
                    "root_run_id": ctx.root_run_id,
                    "sub_type": str(extra.get("sub_type") or ""),
                    "group_id": str(extra.get("group_id") or ""),
                    "at": time.time(),
                }
                if len(tracker) > 100:
                    oldest = sorted(tracker, key=lambda key: float(tracker[key].get("at") or 0))
                    for key in oldest[: len(tracker) - 100]:
                        tracker.pop(key, None)
            recorder = getattr(main, "_record_request_handled", None)
            if callable(recorder):
                await recorder(str(request_id), action, str(account or "default"))
        except Exception as e:
            logger = getattr(getattr(ctx, "main", None), "logger", None)
            if logger is not None:
                logger.debug(f"request decision record failed: {e}")
    except Exception as e:
        return texts.t("request_failed", error=str(e))
    return utils.to_text(result)


async def _request_route_kwargs(
    ctx: ToolContext, account: str, request_id: str, sub_type: str = "", group_id: str = ""
) -> dict:
    forced_group = False
    if not sub_type or not group_id:
        try:
            main = getattr(ctx, "main", None)
            loader = getattr(main, "_inbox_load", None)
            candidates: list = []
            if callable(loader):
                for acct in (account, "default"):
                    if not acct or acct in (c.get("account") for c in candidates):
                        continue
                    candidates.extend(await loader(acct))
            for entry in candidates:
                if str(entry.get("kind") or "") == "request" and str(entry.get("request_id") or "") == request_id:
                    sub_type = sub_type or str(entry.get("sub_type") or "")
                    group_id = group_id or str(entry.get("group_id") or "")
                    forced_group = forced_group or str(entry.get("detail_type") or "") == "group"
                    break
        except Exception:
            pass
    sub_type = str(sub_type or "").lower()
    if not group_id and not forced_group and sub_type not in ("invite", "add"):
        return {}
    extra: dict = {"_request_type": "group"}
    if sub_type:
        extra["sub_type"] = sub_type
    if group_id:
        extra["group_id"] = group_id
    return extra


async def call_module(ctx: ToolContext, module: str, service: str, args: dict | None = None) -> str:
    result = await ctx.sdk.module.call(module, service, **(args or {}))
    return utils.to_text(result)


SEND_SIG_LIMIT = 600


def _send_signatures(adapter, sends: list) -> list[str]:
    out: list[str] = []
    total = 0
    for name in sends:
        label = str(name)
        try:
            named = [
                p.name
                for p in inspect.signature(getattr(adapter.Send, label)).parameters.values()
                if p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD) and p.name != "self"
            ]
            if named:
                label = f"{label}({', '.join(named)})"
        except Exception:
            pass
        total += len(label) + 2
        if total > SEND_SIG_LIMIT:
            break
        out.append(label)
    return out


async def list_platforms(ctx: ToolContext) -> str:
    platforms: list[dict] = []
    try:
        names = ctx.sdk.adapter.list_registered()
    except Exception:
        names = []
    for name in names:
        info: dict = {"platform": name}
        try:
            sends = list(ctx.sdk.adapter.list_sends(name))
        except Exception:
            sends = []
        info["sends"] = _send_signatures(ctx.sdk.adapter.get(name), sends)
        platforms.append(info)
    return utils.to_text(platforms)


async def takeover_session(ctx: ToolContext, duration_minutes: int = 10) -> str:
    main = ctx.main
    if not main.is_admin(ctx.user_id, ctx.origin, ctx.platform):
        return texts.t("needs_admin")
    chat_key = ctx.chat_key
    if chat_key in main.takeover:
        return texts.t("takeover_already")
    lease = None
    if ctx.event is not None:
        try:
            lease = ctx.sdk.interaction.acquire(ctx.event, owner="QvQChat", ttl=duration_minutes * 60)
        except Exception:
            lease = None
        if lease is None:
            return texts.t("takeover_busy")
    main.takeover[chat_key] = {"lease": lease, "until": time.time() + duration_minutes * 60}
    return texts.t("takeover_done", chat_key=chat_key, minutes=duration_minutes)


async def release_takeover(ctx: ToolContext) -> str:
    main = ctx.main
    entry = main.takeover.pop(ctx.chat_key, None)
    if entry is None:
        return texts.t("takeover_not_active")
    lease = entry.get("lease")
    if lease is not None:
        try:
            lease.release()
        except Exception:
            pass
    return texts.t("takeover_released", chat_key=ctx.chat_key)


async def list_takeovers(ctx: ToolContext) -> str:
    main = ctx.main
    now = time.time()
    active = [key for key, entry in main.takeover.items() if entry.get("until", 0) > now]
    return utils.to_text({"active": active})


async def get_current_event(ctx: ToolContext) -> str:
    """读取当前触发消息的完整原始内容：全文、各段（含引用目标 id、图片、@）、发送者等。"""
    event = getattr(ctx, "event", None)
    if event is None:
        return texts.t("event_unavailable")
    ev_type = ""
    try:
        ev_type = str(event.get_type() or "")
    except Exception:
        ev_type = ""
    if ev_type and ev_type != "message":
        summary = ""
        try:
            summary = ctx.main._event_summary(event, ev_type)
        except Exception:
            summary = ""
        raw = ""
        try:
            platform = str(event.get_platform() or "")
            raw_obj = event.get(f"{platform}_raw") if hasattr(event, "get") else None
            raw = json.dumps(raw_obj, ensure_ascii=False, default=str)[:1500] if raw_obj else ""
        except Exception:
            raw = ""
        return utils.to_text({"event_type": ev_type, "summary": summary, "raw": raw})
    payload: dict = {
        "platform": str(event.get_platform() or ""),
        "message_id": str(event.get("message_id") or "") if hasattr(event, "get") else "",
        "text": str(event.get_alt_message() or ""),
        "sender_id": str(event.get_user_id() or ""),
        "sender_name": str(event.get_user_nickname() or ""),
    }
    try:
        if event.is_group_message():
            payload["group_id"] = str(event.get_group_id() or "")
    except Exception:
        pass
    segments = []
    try:
        for seg in event.get_message() or []:
            if not isinstance(seg, dict):
                continue
            stype = str(seg.get("type") or "")
            data = seg.get("data") or {}
            entry: dict = {"type": stype}
            if stype == "reply":
                entry["quoted_message_id"] = str(data.get("id") or data.get("message_id") or "")
                if data.get("text"):
                    entry["quoted_text"] = str(data.get("text"))[:200]
            elif stype == "at":
                entry["at"] = str(data.get("qq") or "")
            elif stype == "image":
                entry["url"] = str(data.get("url") or data.get("file") or "")[:200]
            elif data.get("text"):
                entry["text"] = str(data.get("text"))[:200]
            segments.append(entry)
    except Exception:
        pass
    payload["segments"] = segments
    return utils.to_text(payload)


async def list_events(ctx: ToolContext, kind: str = "", limit: int = 20) -> str:
    """查看本账户的事件收件箱：平台通知与请求（含平台私有拓展的原始字段）。"""
    main = ctx.main
    account = str(getattr(ctx, "self_id", "") or "") or "default"
    entries = await main._inbox_load(account)
    want = str(kind or "").strip().lower()
    picked: list = []
    for entry in reversed(entries):
        if want and str(entry.get("kind") or "") != want:
            continue
        picked.append(entry)
        if len(picked) >= max(1, min(int(limit or 20), 100)):
            break
    for entry in picked:
        entry["read"] = True
    if picked:
        await main._inbox_save(account)
    return utils.to_text({"events": picked, "total": len(entries)})


async def recall_message(ctx: ToolContext) -> str:
    """撤回本会话机器人最近一条消息：模型发错内容后的自纠通道。"""
    delivery = getattr(ctx.main, "delivery", None)
    recall = getattr(delivery, "recall_last", None)
    if not callable(recall):
        return utils.to_text({"ok": False, "error": "recall unavailable on this deployment"})
    ok = await recall(str(ctx.chat_key or ""))
    if ok:
        return utils.to_text({"ok": True, "recalled": "last message"})
    return utils.to_text(
        {
            "ok": False,
            "error": "recall failed: nothing recallable (no message sent in this chat within the last ~2 minutes, or platform lacks delete_msg)",
        }
    )


def register(registry: ToolRegistry, main) -> None:
    registry.register(
        Tool(
            name="recall_message",
            access="safe",
            dedupe_success=True,
            description="Recall (delete) the bot's own most recent message in the CURRENT chat — the self-correction channel after sending something wrong. Takes no parameters. Only works within ~2 minutes of that message and on platforms supporting delete_msg; failures are reported honestly. NEVER write your own recall syntax (like [recall] <id>) into reply text — that is not a real protocol; call this tool instead.",
            parameters=_schema({}, []),
            handler=recall_message,
        )
    )
    registry.register(
        Tool(
            name="send_message",
            access="safe",
            dedupe_success=True,
            description="Send a message to a user/group on ANY platform (cross-platform outreach). The send method is chosen by platform capability automatically (Markdown > Html > Text, with plain-text fallback); pass method to force one. DEFAULT TARGET = the CURRENT session: omit platform/target_type/target_id entirely to reply here. Fill them ONLY for a different destination — the platform name MUST be the exact 'platform' value returned by list_platforms, never guessed from the user's wording (a user mentioning a website name still needs the registered platform name). If the user asks to reach someone elsewhere but the exact platform/id is unclear, ASK the user instead of guessing. Forced methods are signature-checked before sending: a method needing extra parameters is rejected up-front with its required list (nothing is sent or queued) — check list_platforms for signatures.",
            parameters=_schema(
                {
                    "platform": _s(
                        type="string",
                        description="Exact platform name as returned by list_platforms; see list_platforms for valid values. OMIT to use the current session's platform. Not the website name the user mentioned — verify with list_platforms when unsure.",
                    ),
                    "target_type": _s(
                        type="string", description="user / group / channel. OMIT to use the current session's type."
                    ),
                    "target_id": _s(type="string", description="Target id. OMIT to use the current session's id."),
                    "text": _s(
                        type="string",
                        description="Text content (markdown allowed; downgraded to plain text automatically when the platform only supports Text)",
                    ),
                    "image_url": _s(
                        type="string", description="Image URL, local path, or framework file id (ep:...)"
                    ),
                    "audio_path": _s(
                        type="string",
                        description="Path to an EXISTING audio file (output of a speech-synthesis tool) to deliver as a voice message. The file must live in this chat's sandbox workspace or a file_extra_dirs whitelist directory.",
                    ),
                    "file_path": _s(
                        type="string",
                        description="Send a local file as a document. MUST be a path inside this chat's work sandbox (list_files to browse; write_file/download_file/zip_files to produce one). Paths outside the sandbox are rejected.",
                    ),
                    "file_id": _s(
                        type="string",
                        description="Send a document by ErisPulse file id: framework ep:... ids or the platform file_id from the same account/target. Prefer the file_id shown in attachment notes.",
                    ),
                    "at": _s(type="string", description="User id to mention"),
                    "reply_to": _s(type="string", description="Message id to quote"),
                    "method": _s(
                        type="string",
                        description="Force a specific send method (e.g. Markdown, EmojiFace); empty for auto. Single-text methods only — methods needing extra parameters are rejected before sending, with the required params listed in the result",
                    ),
                    "as_forward": _s(
                        type="boolean",
                        description="Send as a merged-forward card (only on platforms that support MergeForward; see list_platforms); long text converts automatically anyway",
                    ),
                },
                [],
            ),
            handler=send_message,
        )
    )
    registry.register(
        Tool(
            name="send_dsl",
            access="safe",
            dedupe_success=True,
            description="Full SendDSL power: build a complete send chain — Using(account), rules (retry/timeout/defer/priority), modifiers (Reply/At/AtAll/...), then any send method the platform supports. Inspect list_platforms for available methods.",
            parameters=_schema(
                {
                    "platform": _s(type="string", description="Platform name"),
                    "target_type": _s(type="string", description="user / group / channel"),
                    "target_id": _s(type="string", description="Target id"),
                    "method": _s(type="string", description="Send method name, e.g. Text / Markdown / Image"),
                    "params": _s(type="object", description="Keyword arguments for the send method"),
                    "account": _s(type="string", description="Bot account to send with (Using)"),
                    "modifies": _s(
                        type="array",
                        description="Modifier chain before the send, e.g. [{'Reply': 'msg_id'}, {'At': 'uid'}, 'AtAll']",
                    ),
                    "rules": _s(
                        type="object",
                        description="Send rules, e.g. {'retry': 2, 'timeout': 10, 'defer': 5, 'priority': [3, false]}",
                    ),
                },
                ["platform", "target_type", "target_id"],
            ),
            handler=send_dsl,
        )
    )
    registry.register(
        Tool(
            name="list_services",
            access="safe",
            description="List ErisPulse module services as module.service(params) - description lines. "
            "Use it to discover capabilities, then invoke them via call_module "
            "(covers modules whose services are not bridged as eco_* tools).",
            parameters=_schema({"module": _s(type="string", description="Optional module name filter")}, []),
            handler=list_services,
        )
    )
    registry.register(
        Tool(
            name="call_adapter_api",
            access="admin",
            description=(
                "Call a platform adapter's native API directly — this is how platform-specific abilities are reached "
                "(e.g. social feeds, media search, account-scoped actions). Endpoint names and params are whatever "
                "the installed adapter exposes — discover them from the adapter's docs or its self-declared usage "
                "hints (installed adapters may inject their own capability notes); the call is bound to this "
                "session's bot account by default."
            ),
            parameters=_schema(
                {
                    "platform": _s(type="string", description="Platform name"),
                    "endpoint": _s(type="string", description="API endpoint name"),
                    "params": _s(type="object", description="API parameters"),
                    "account": _s(type="string", description="Bot account to act as (default: this session's account)"),
                },
                ["platform", "endpoint"],
            ),
            handler=call_adapter_api,
        )
    )
    registry.register(
        Tool(
            name="handle_request",
            access="admin",
            description="Handle a friend/group request event via Request DSL: accept or reject it by request id.",
            parameters=_schema(
                {
                    "platform": _s(type="string", description="Platform name"),
                    "request_id": _s(type="string", description="Request event id"),
                    "action": _s(type="string", description="accept or reject"),
                    "account": _s(type="string", description="Bot account, optional"),
                },
                ["platform", "request_id"],
            ),
            handler=handle_request,
        )
    )
    registry.register(
        Tool(
            name="list_events",
            access="safe",
            description="List platform events (notices & requests) waiting in this bot account's event inbox - pokes, recalls, member changes, friend/group requests AND platform-specific extended event types, with their raw payload fields preserved. Events land here even when they did not trigger a chat reply. Reading marks entries as read. Multi-account: each bot account has its OWN inbox (events for account B are not visible from account A's session); to handle a request that arrived on another account, pass that account id to handle_request.",
            parameters=_schema(
                {
                    "kind": _s(type="string", description="Optional filter: notice / request. Empty for all."),
                    "limit": _s(type="integer", description="Max entries to return (default 20, newest first)"),
                },
                [],
            ),
            handler=list_events,
        )
    )
    registry.register(
        Tool(
            name="call_module",
            access="admin",
            description="Call another ErisPulse module's service (also works for modules not in the ecosystem bridge).",
            parameters=_schema(
                {
                    "module": _s(type="string", description="Module name"),
                    "service": _s(type="string", description="Service method name"),
                    "args": _s(type="object", description="Arguments dict"),
                },
                ["module", "service"],
            ),
            handler=call_module,
        )
    )
    registry.register(
        Tool(
            name="list_platforms",
            access="safe",
            description="List online platform adapters and their supported send methods (with signatures, e.g. SendMethod(param1, param2), so you can see which methods need extra parameters and cannot be used via send_message).",
            parameters=OBJECT_PARAMS,
            handler=list_platforms,
        )
    )
    registry.register(
        Tool(
            name="takeover_session",
            access="admin",
            description="Take over the current session: every incoming message is handled by the agent first and claimed. Dangerous, admin only.",
            parameters=_schema(
                {"duration_minutes": _s(type="integer", description="Duration in minutes", default=10)},
                [],
            ),
            handler=takeover_session,
            danger=True,
        )
    )
    registry.register(
        Tool(
            name="release_takeover",
            access="admin",
            description="Release the takeover of the current session.",
            parameters=OBJECT_PARAMS,
            handler=release_takeover,
        )
    )
    registry.register(
        Tool(
            name="list_takeovers",
            access="safe",
            description="List sessions currently taken over.",
            parameters=OBJECT_PARAMS,
            handler=list_takeovers,
        )
    )
    registry.register(
        Tool(
            name="get_current_event",
            access="safe",
            description=(
                "Read the FULL raw content of the message that triggered this turn: complete text, "
                "all segments (reply/quote target message id, images with urls, @mentions), sender, "
                "group id. Use it when the auto-injected context seems truncated or a quoted message's "
                "content is missing. Returns a notice if there is no live event (dashboard/tasks)."
            ),
            parameters=OBJECT_PARAMS,
            handler=get_current_event,
        )
    )
