"""会话 API：分享。"""

from __future__ import annotations

from pathlib import Path

from ..host import DashboardHost
from ...shared import texts, utils
from ...engine.base import ChatRequest
from ...chat.events import EVENT_INBOX_KEY
from ...conversation.service import parse_chat_key, strip_account, strip_isolation
from ...tools_builtin import agent as agent_tools
from ..api_common import ApiError, api_handler, read_json, sget
from .common import SHARES_KEY, TEMPLATES, UI_DEFAULTS_KEY, _sub_decoration


class SharesApiMixin(DashboardHost):
    async def _shares(self) -> dict:
        shares = await self.sdk.storage.aget(SHARES_KEY, {})
        return shares if isinstance(shares, dict) else {}

    async def _share_token(self, token: str) -> dict | None:
        share = (await self._shares()).get(token)
        if not isinstance(share, dict) or not share.get("enabled", True):
            return None
        expires = float(share.get("expires", 0) or 0)
        if expires and utils.now_ts() > expires:
            return None
        return share

    async def _share_contexts(self, share: dict) -> list:

        contexts = await self.main.sessions.get_contexts(str(share.get("chat_key") or ""))
        budget = int(share.get("max_tokens", 4000) or 4000) * 2
        picked: list = []
        used = 0
        for message in reversed(contexts):
            if not isinstance(message, dict):
                continue
            size = len(utils.content_text(message.get("content")))
            if picked and used + size > budget:
                break
            picked.append(message)
            used += size
        return list(reversed(picked))

    async def session_share(self, request):
        import secrets as _secrets

        body = await request.json()
        chat_key = str((body or {}).get("chat_key") or "")
        if not chat_key:
            return ({"error": "chat_key required"}, 400)
        try:
            hours = min(24 * 30, max(1, int((body or {}).get("expires_hours", 24))))
        except (TypeError, ValueError):
            hours = 24
        try:
            max_tokens = min(200_000, max(200, int((body or {}).get("max_tokens", 4000))))
        except (TypeError, ValueError):
            max_tokens = 4000
        try:
            rounds = min(200, max(0, int((body or {}).get("rounds", 0))))
        except (TypeError, ValueError):
            rounds = 0
        try:
            chat_tokens = min(500_000, max(500, int((body or {}).get("chat_tokens", 20000))))
        except (TypeError, ValueError):
            chat_tokens = 20000
        token = _secrets.token_urlsafe(18)
        created: dict = {}

        def _add(shares) -> dict:
            if not isinstance(shares, dict):
                shares = {}
            shares[token] = {
                "chat_key": chat_key,
                "created": utils.now_ts(),
                "expires": utils.now_ts() + hours * 3600,
                "max_tokens": max_tokens,
                "rounds": rounds,
                "chat_tokens": chat_tokens,
                "rounds_used": 0,
                "tokens_used": 0,
                "cont": [],
                "enabled": True,
            }
            created["rec"] = shares[token]
            return shares

        await utils.storage_aupdate(self.sdk, SHARES_KEY, _add, {})
        rec = created["rec"]
        return {
            "ok": True,
            "token": token,
            "url": f"/QvQChat/share?token={token}",
            "expires": rec["expires"],
            "max_tokens": max_tokens,
        }

    async def session_share_revoke(self, request):
        body = await request.json()
        token = str((body or {}).get("token") or "")
        found: list = []

        def _drop(shares) -> dict:
            if not isinstance(shares, dict):
                shares = {}
            if token in shares:
                shares.pop(token)
                found.append(True)
            return shares

        await utils.storage_aupdate(self.sdk, SHARES_KEY, _drop, {})
        if found:
            return {"ok": True}
        return ({"error": "not found"}, 404)

    async def share_messages(self, request):
        token = self._query(request, "token")
        share = await self._share_token(token) if token else None
        if share is None:
            return ({"error": "invalid or expired share"}, 403)
        try:
            return await self._share_payload(share)
        except Exception as e:
            self.main.logger.warning(f"share_messages failed: {e}")
            return ({"error": f"{type(e).__name__}: {e}"}, 500)

    async def _share_payload(self, share: dict) -> dict:
        contexts = await self._share_contexts(share)
        chat_key = str(share.get("chat_key") or "")
        summary = await self.main.sessions.summary_of(chat_key)
        rounds = int(share.get("rounds") or 0)
        return {
            "chat_key": share.get("chat_key"),
            "summary": summary,
            "bot_name": await self._share_bot_name(chat_key),
            "messages": contexts,
            "expires": share.get("expires"),
            "rounds": rounds,
            "rounds_left": max(0, rounds - int(share.get("rounds_used") or 0)),
            "tokens_left": max(0, int(share.get("chat_tokens") or 0) - int(share.get("tokens_used") or 0)),
            "continuation": share.get("cont") if isinstance(share.get("cont"), list) else [],
        }

    async def _share_bot_name(self, chat_key: str) -> str:
        try:
            state = await self.sdk.storage.aget("QvQChat:conv:" + chat_key, None)
            persona_id = str(state.get("persona") or "") if isinstance(state, dict) else ""
            if persona_id:
                personas = await self.sdk.storage.aget("QvQChat:personas", {}) or {}
                persona = personas.get(persona_id)
                if isinstance(persona, dict):
                    return str(persona.get("name") or persona_id)
                return persona_id
        except Exception:
            pass
        return "AI"

    async def share_chat(self, request):
        """分享续聊：访问者凭 token 继续对话；纯文本、无工具、非管理员权限。"""
        body = await request.json()
        token = str((body or {}).get("token") or "")
        text = str((body or {}).get("text") or "").strip()
        share = await self._share_token(token) if token else None
        if share is None:
            return ({"error": "invalid or expired share"}, 403)
        if not text:
            return ({"error": "empty text"}, 400)
        rounds = int(share.get("rounds") or 0)
        used = int(share.get("rounds_used") or 0)
        if rounds <= 0 or used >= rounds:
            return ({"error": "rounds exhausted"}, 429)
        budget = int(share.get("chat_tokens") or 0)
        spent = int(share.get("tokens_used") or 0)
        if budget > 0 and spent >= budget:
            return ({"error": "token budget exhausted"}, 429)
        messages: list = [{"role": "system", "content": texts.t("share_chat_system")}]
        for message in await self._share_contexts(share):
            role = str(message.get("role") or "user")
            if role not in ("user", "assistant"):
                continue
            messages.append({"role": role, "content": self._share_plain_text(message.get("content"))})
        for message in share.get("cont") or []:
            if isinstance(message, dict) and message.get("role") in ("user", "assistant"):
                messages.append({"role": str(message["role"]), "content": str(message.get("content") or "")})
        messages.append({"role": "user", "content": text})
        try:
            async def invoke():
                return await self.main.pool.chat(ChatRequest(messages=messages, max_tokens=1000, temperature=0.7))

            execution = getattr(self.main, "execution", None)
            if execution is not None:
                response = await execution.run_auxiliary(
                    invoke,
                    origin="share",
                    chat_key=str(share.get("chat_key") or ""),
                    text=text,
                    user_id="share",
                )
            else:
                response = await invoke()
        except Exception as e:
            return ({"error": str(e)}, 502)
        reply = (response.content or "").strip() or texts.t("no_reply_content")
        cost = int(response.usage.get("total_tokens", 0) or 0)

        def _apply(shares) -> dict:
            if not isinstance(shares, dict):
                shares = {}
            record = shares.get(token)
            if not isinstance(record, dict):
                record = dict(share)
            cont = record.get("cont") if isinstance(record.get("cont"), list) else []
            record["cont"] = (cont + [{"role": "user", "content": text}, {"role": "assistant", "content": reply}])[-40:]
            record["rounds_used"] = int(record.get("rounds_used") or 0) + 1
            record["tokens_used"] = int(record.get("tokens_used") or 0) + cost
            shares[token] = record
            return shares

        await utils.storage_aupdate(self.sdk, SHARES_KEY, _apply, {})
        return {
            "ok": True,
            "reply": reply,
            "rounds_left": max(0, rounds - share["rounds_used"]),
            "tokens_left": max(0, budget - share["tokens_used"]),
        }

    @staticmethod
    def _share_plain_text(content) -> str:
        text = utils.content_text(content)
        return text.strip() if isinstance(content, list) else text

    async def share_page(self, request):
        from starlette.responses import HTMLResponse

        token = request.query_params.get("token") if request.query_params else ""
        token = "".join(ch for ch in str(token or "") if ch.isalnum() or ch in "-_")[:128]
        html = (TEMPLATES / "share.html").read_text(encoding="utf-8")
        return HTMLResponse(
            html.replace("__TOKEN__", token),
            headers={
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
            },
        )
