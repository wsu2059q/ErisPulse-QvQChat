"""声明式命令树的路由、权限与帮助。"""

from __future__ import annotations

import difflib

from ..host import ChatHost
from ...shared import texts
from ..card_ui import CardItem, CardRow, CardViews
from ..cli_parts.common import command_args_text
from .registry import COMMANDS, GROUPS
from .spec import Access, CommandGroup, CommandSpec

__all__ = ["CommandRouterMixin"]


class CommandRouterMixin(ChatHost):
    """把 /qvq 根命令路由到命令树叶子。"""

    async def _cmd_agent(self, event) -> None:
        """聊天命令入口。"""
        try:
            event.done()
            tokens = command_args_text(event.get_command_args()).split()
            if not tokens:
                await self._command_home(event)
                return
            if tokens[0] in ("help", "?"):
                await self._command_help(event, tokens[1:])
                return
            spec, args = self._command_resolve(tokens)
            if spec is None:
                group = next((item for item in GROUPS if item.key == tokens[0]), None)
                if group is not None and len(tokens) == 1:
                    await self._command_group(event, group)
                else:
                    await self._command_unknown(event, tokens, group)
                return
            if not self._command_allowed(spec, event):
                await event.reply(texts.t("needs_master" if spec.access is Access.MASTER else "needs_admin"))
                return
            await getattr(self, spec.handler)(event, list(args))
        except Exception as e:
            self.logger.warning(f"agent command failed: {e}")

    def _command_resolve(self, tokens: list[str]) -> tuple[CommandSpec | None, list[str]]:
        by_path = {spec.path: spec for spec in COMMANDS}
        max_depth = max(len(spec.path) for spec in COMMANDS)
        for size in range(min(max_depth, len(tokens)), 0, -1):
            spec = by_path.get(tuple(tokens[:size]))
            if spec is not None:
                return spec, tokens[size:]
        return None, []

    def _command_allowed(self, spec: CommandSpec, event) -> bool:
        if spec.access is Access.MEMBER:
            return True
        user_id = str(event.get_user_id() or "")
        platform = str(event.get_platform() or "")
        if spec.access is Access.ADMIN:
            return bool(self.is_admin(user_id, platform=platform))
        from ...runtime.authorization import is_framework_master

        return bool(is_framework_master(user_id, platform))

    def _command_visible(self, spec: CommandSpec, event) -> bool:
        return not spec.hidden and self._command_allowed(spec, event)

    def _command_role(self, event) -> str:
        user_id = str(event.get_user_id() or "")
        platform = str(event.get_platform() or "")
        from ...runtime.authorization import is_framework_master

        if is_framework_master(user_id, platform):
            return texts.t("cmd_role_master")
        if self.is_admin(user_id, platform=platform):
            return texts.t("cmd_menu_admin")
        return texts.t("cmd_role_member")

    async def _command_home(self, event) -> None:
        groups = []
        for group in GROUPS:
            specs = [spec for spec in COMMANDS if spec.group == group.key and self._command_visible(spec, event)]
            if specs:
                groups.append((group.key, texts.t(group.title_key), texts.t(group.desc_key), len(specs)))
        await self._send_card(event, CardViews.home(groups, self._command_role(event)))

    async def _command_group(self, event, group: CommandGroup, extra: list[str] | None = None) -> None:
        specs = [spec for spec in COMMANDS if spec.group == group.key and self._command_visible(spec, event)]
        items = []
        for spec in specs:
            badge = ""
            badge_tone = "neutral"
            if spec.access is Access.ADMIN:
                badge = texts.t("cmd_menu_admin")
                badge_tone = "accent"
            elif spec.access is Access.MASTER:
                badge = texts.t("cmd_role_master")
                badge_tone = "warn"
            meta = f"/qvq {spec.usage}" if spec.usage and spec.usage != " ".join(spec.path) else ""
            items.append(
                CardItem(
                    title=spec.name,
                    body=texts.t(spec.desc_key),
                    meta=meta,
                    badge=badge,
                    badge_tone=badge_tone,
                    mono=True,
                )
            )
        await self._send_card(
            event,
            CardViews.group(texts.t(group.title_key), texts.t(group.desc_key), tuple(items)),
        )

    async def _command_help(self, event, args: list[str]) -> None:
        if not args:
            await self._command_home(event)
            return
        group = next((item for item in GROUPS if item.key == args[0]), None)
        if group is not None and len(args) == 1:
            await self._command_group(event, group)
            return
        spec, _ = self._command_resolve(args)
        if spec is not None and self._command_visible(spec, event):
            await self._command_detail(event, spec)
            return
        if group is not None:
            await self._command_group(event, group, args[1:])
            return
        await self._command_unknown(event, args, None)

    async def _command_detail(self, event, spec: CommandSpec) -> None:
        rows: tuple[CardRow, ...] = ()
        if spec.usage:
            rows = (CardRow(texts.t("cmd_help_usage"), f"/qvq {spec.usage}", mono=True),)
        if spec.access is Access.MASTER:
            badge_tone = "warn"
        elif spec.access is Access.ADMIN:
            badge_tone = "accent"
        else:
            badge_tone = "neutral"
        await self._send_card(
            event,
            CardViews.detail(
                eyebrow=texts.t("cmd_help_group_eyebrow"),
                title=spec.name,
                subtitle=texts.t(spec.desc_key),
                rows=rows,
                badge=self._command_access_label(spec.access),
                badge_tone=badge_tone,
                footer=texts.t("cmd_help_command_footer"),
            ),
        )

    async def _command_unknown(self, event, tokens: list[str], group: CommandGroup | None) -> None:
        names = [spec.name for spec in COMMANDS if self._command_visible(spec, event)]
        matches = difflib.get_close_matches("/qvq " + " ".join(tokens), names, n=3, cutoff=0.45)
        lines = [texts.t("cmd_unknown_body")]
        if matches:
            lines.append(texts.t("cmd_unknown_suggest") + " " + " · ".join(matches))
        if group is not None:
            lines.append(texts.t("cmd_unknown_group") + f" /qvq help {group.key}")
        await self._send_card(event, CardViews.result(texts.t("cmd_unknown_title"), "\n".join(lines), tone="warn"))

    @staticmethod
    def _command_access_label(access: Access) -> str:
        if access is Access.MASTER:
            return texts.t("cmd_role_master")
        if access is Access.ADMIN:
            return texts.t("cmd_menu_admin")
        return texts.t("cmd_role_member")
