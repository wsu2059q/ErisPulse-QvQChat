"""兼容出口：实现已迁移到 ``QvQChat.runtime.triggers``。"""

import warnings

from .runtime import triggers as _impl

warnings.warn(
    "QvQChat.triggers is deprecated; import QvQChat.runtime.triggers instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
