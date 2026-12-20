"""兼容出口：实现已迁移到 ``QvQChat.runtime.migrations``。"""

import warnings

from .runtime import migrations as _impl

warnings.warn(
    "QvQChat.migrations is deprecated; import QvQChat.runtime.migrations instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
