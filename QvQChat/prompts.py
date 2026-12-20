"""兼容出口：实现已迁移到 ``QvQChat.agent.prompts``。"""

import warnings

from .agent import prompts as _impl

warnings.warn(
    "QvQChat.prompts is deprecated; import QvQChat.agent.prompts instead (will be removed in 5.1).",
    DeprecationWarning,
    stacklevel=2,
)

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
