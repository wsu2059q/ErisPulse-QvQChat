"""兼容出口：实现已迁移到 ``QvQChat.shared.constants``。"""

import warnings

from .shared import constants as _impl

warnings.warn(
    "QvQChat.constants is deprecated; import QvQChat.shared.constants instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
