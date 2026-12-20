"""兼容出口：实现已迁移到 ``QvQChat.shared.utils``。"""

import warnings

from .shared import utils as _impl

warnings.warn(
    "QvQChat.utils is deprecated; import QvQChat.shared.utils instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
