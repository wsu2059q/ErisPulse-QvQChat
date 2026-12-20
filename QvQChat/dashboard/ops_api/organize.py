"""运维 API：知识库/技能 AI 整理。"""

from __future__ import annotations

import json

from ..host import DashboardHost
from ...shared import texts, utils
from .common import AUDIT_STORAGE_KEY


class OrganizeApiMixin(DashboardHost):
    def _organize_ask(self):
        from ...engine.base import ChatRequest, TaskSpec

        async def _ask(system, user):
            request = ChatRequest(
                messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                tools=None,
                temperature=0.2,
                max_tokens=3000,
            )
            async def invoke():
                response = await self.main.pool.dispatch(TaskSpec(kind="compact", prefer="cheap"), request)
                return response.content or ""

            execution = getattr(self.main, "execution", None)
            if execution is not None:
                return await execution.run_auxiliary(
                    invoke,
                    origin="dashboard",
                    kind="organize",
                    text="AI 整理知识库/技能",
                )
            return await invoke()

        return _ask

    @staticmethod
    def _extract_json_array(text):
        import re

        match = re.search(r"\[[\s\S]*\]", text or "")
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, list) else None
        except Exception:
            return None

    async def kb_organize(self, request):
        """AI 整理知识库：合并重复/补触发词/改标题，直接应用并返回报告。"""
        entries = await self.main.knowledge.list()
        if not entries:
            return {"ok": True, "report": "empty", "actions": 0}
        listing = []
        newline = chr(10)
        for i, e in enumerate(entries[:60]):
            trig = ",".join(e.get("triggers") or [])
            listing.append(
                f"[{i}] id={e.get('id')} title={e.get('title')} triggers={trig}"
                + newline
                + str(e.get("content") or "")[:300]
            )
        system = (
            "You are a knowledge-base curator. Given numbered entries, output ONLY a JSON array of actions: "
            '[{"op":"merge","ids":["a","b"],"title":"...","content":"...","triggers":["..."]}, '
            '{"op":"update","id":"a","title":"...","triggers":["..."]}, '
            '{"op":"delete","id":"a","reason":"..."}]. '
            "Merge only true duplicates/overlaps; keep merged content concise; never invent facts. "
            "If everything is already tidy, output []."
        )
        user = newline.join(listing)
        try:
            raw = await self._organize_ask()(system, user)
        except Exception as e:
            return ({"error": str(e)}, 502)
        actions = self._extract_json_array(raw)
        if not actions:
            return {"ok": True, "report": "noop", "actions": 0}
        applied = 0
        deleted = merged = updated = 0
        for act in actions[:30]:
            if not isinstance(act, dict):
                continue
            op = str(act.get("op") or "")
            try:
                if op == "delete":
                    if await self.main.knowledge.delete(str(act.get("id") or "")):
                        applied += 1
                        deleted += 1
                elif op == "update":
                    entry = await self.main.knowledge.update(
                        str(act.get("id") or ""),
                        title=str(act.get("title") or "") or None,
                        triggers=act.get("triggers"),
                    )
                    if entry:
                        applied += 1
                        updated += 1
                elif op == "merge":
                    ids = [str(x) for x in (act.get("ids") or []) if x]
                    if len(ids) >= 2 and str(act.get("content") or "").strip():
                        first = await self.main.knowledge.update(
                            ids[0],
                            title=str(act.get("title") or "") or None,
                            content=str(act.get("content")),
                            triggers=[str(t) for t in (act.get("triggers") or [])] or None,
                        )
                        if first:
                            applied += 1
                            merged += 1
                            for extra in ids[1:]:
                                await self.main.knowledge.delete(extra)
            except Exception:
                continue
        return {"ok": True, "report": f"删除 {deleted}，合并 {merged}，更新 {updated}", "actions": applied}

    async def skills_organize(self, request):
        """AI 整理技能：合并近似技能/修描述/删陈旧，仅动 dashboard 来源的技能。"""
        skills = [s for s in await self.main.skills.list_skills() if s.get("source") == "dashboard"]
        if not skills:
            return {"ok": True, "report": "empty", "actions": 0}
        listing = []
        newline = chr(10)
        for i, sk in enumerate(skills[:50]):
            listing.append(
                f"[{i}] name={sk.get('name')} desc={sk.get('description')}" + newline + str(sk.get("body") or "")[:240]
            )
        system = (
            "You are a skill-library curator. Given numbered skills, output ONLY a JSON array: "
            '{"op":"delete","name":"...","reason":"obsolete"}, '
            '{"op":"merge","names":["a","b"],"name":"kept-name","description":"...","body":"numbered steps"}, '
            '{"op":"update","name":"a","description":"better one-liner"} wrapped in a JSON array. '
            "Only merge skills that clearly overlap; keep bodies actionable and short. If tidy, output []."
        )
        user = newline.join(listing)
        try:
            raw = await self._organize_ask()(system, user)
        except Exception as e:
            return ({"error": str(e)}, 502)
        actions = self._extract_json_array(raw)
        if not actions:
            return {"ok": True, "report": "noop", "actions": 0}
        applied = 0
        for act in actions[:30]:
            if not isinstance(act, dict):
                continue
            op = str(act.get("op") or "")
            try:
                if op == "delete":
                    if await self.main.skills.delete_skill(str(act.get("name") or "")):
                        applied += 1
                elif op == "merge":
                    names = [str(x) for x in (act.get("names") or []) if x]
                    if len(names) >= 2 and str(act.get("body") or "").strip():
                        keep = str(act.get("name") or names[0])
                        await self.main.skills.save_skill(keep, str(act.get("description") or ""), str(act.get("body")))
                        applied += 1
                        for extra in names:
                            if extra != keep:
                                await self.main.skills.delete_skill(extra)
                elif op == "update":
                    sk = await self.main.skills.get_skill(str(act.get("name") or ""))
                    if sk and sk.get("source") == "dashboard":
                        await self.main.skills.save_skill(
                            sk["name"],
                            str(act.get("description") or sk.get("description") or ""),
                            sk.get("body") or "",
                        )
                        applied += 1
            except Exception:
                continue
        return {"ok": True, "report": f"{applied} 项调整", "actions": applied}
