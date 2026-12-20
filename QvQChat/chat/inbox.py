"""消息入口域：组合触发、场景、轮次与让渡 mixin。"""

from __future__ import annotations

from .inbox_parts import common as _common
from .inbox_parts.context import ContextMixin
from .inbox_parts.handover import HandoverMixin
from .inbox_parts.media import MediaMixin
from .inbox_parts.routing import RoutingMixin
from .inbox_parts.turn import TurnMixin
from .recovery import RecoveryMixin
from .inbox_parts.common import _int_or_none, _num_or_none

globals().update({name: value for name, value in vars(_common).items() if not name.startswith("__")})
del _common


class InboxMixin(MediaMixin, ContextMixin, RoutingMixin, TurnMixin, HandoverMixin, RecoveryMixin):
    """消息入口 mixin 组合。"""


INBOX_BOUND_METHODS = tuple(
    name
    for name in dir(InboxMixin)
    if name.startswith("_") and not name.startswith("__") and callable(getattr(InboxMixin, name, None))
)
