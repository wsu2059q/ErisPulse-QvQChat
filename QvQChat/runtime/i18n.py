"""模块配置文案
QvQI18n 聚合 runtime/config 包各领域模块声明的五语言配置说明。
"""

from .config.humanize import HumanizeI18n

__all__ = ["QvQI18n"]


class QvQI18n(HumanizeI18n):
    """模块配置说明的翻译键集合，框架按 <模块名>.<属性名> 注册"""
