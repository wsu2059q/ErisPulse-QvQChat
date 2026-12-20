"""兼容出口：实现已迁移到 ``QvQChat.runtime.scheduler``。"""

import warnings

from .runtime import scheduler as _impl

warnings.warn(
    "QvQChat.scheduler is deprecated; import QvQChat.runtime.scheduler instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
