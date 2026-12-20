"""兼容出口：实现已迁移到 ``QvQChat.runtime.live``。"""

from ..runtime import live as _impl

globals().update({name: value for name, value in vars(_impl).items() if not name.startswith("__")})
del _impl
