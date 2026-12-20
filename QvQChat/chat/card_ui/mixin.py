"""卡片发送通道：Takumi 渲染，失败时回退纯文本。"""

from __future__ import annotations

from ..host import ChatHost
from .model import Card
from .renderer import CardRenderer

__all__ = ["CardMixin"]


class CardMixin(ChatHost):
    """通过 Takumi 发送卡片；渲染失败时发送同一卡片的纯文本。"""

    async def _render_card(self, html: str) -> bytes | None:
        try:
            if "Takumi" not in self.sdk.module:
                return None
            result = await self.sdk.module.call(
                "Takumi",
                "render_card",
                html=html,
                width=640,
                height=0,
                image_format="png",
            )
            path = result.get("path") if isinstance(result, dict) else None
            if not path:
                return None
            from pathlib import Path

            data = Path(str(path)).read_bytes()
            return data if data else None
        except Exception as e:
            self.logger.debug(f"card render failed, fallback text: {e}")
            return None

    async def _send_card(self, event, card: Card) -> None:
        renderer = CardRenderer()
        image = await self._render_card(renderer.render(card))
        if image is not None:
            await event.reply(image, method="Image")
            return
        await event.reply(renderer.text(card))
