"""兼容出口：实现已迁移到 ``QvQChat.shared.version``。"""

import warnings

from .shared.version import __version__

warnings.warn(
    "QvQChat.version is deprecated; import QvQChat.shared.version instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

__all__ = ["__version__"]
