"""兼容出口：实现已迁移到 ``QvQChat.runtime.state``。"""

import warnings

from .runtime.state import RuntimeState

warnings.warn(
    "QvQChat.runtime_state is deprecated; import QvQChat.runtime.state instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

__all__ = ["RuntimeState"]
