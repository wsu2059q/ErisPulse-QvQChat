"""配置元数据辅助
构造配置字段的界面元数据与五语言说明键，供本包各领域模块声明字段时使用。
"""

from __future__ import annotations

from typing import Any

from ErisPulse.Core.Bases import I18nKey

__all__ = ["describe", "translations"]


def describe(
    key: str,
    text: str,
    group: str,
    order: int,
    widget: str = "text",
    options: list | None = None,
    minimum: float | None = None,
    maximum: float | None = None,
    step: float | None = None,
    placeholder: str = "",
    secret: bool = False,
    dangerous: bool = False,
    items: str = "",
) -> dict[str, Any]:
    """构造配置字段的元数据：描述走翻译键 QvQChat.<key>，控件信息归入 ui

    :param key: [str] 配置键名，同时是翻译键 QvQChat.<key> 的后缀
    :param text: [str] 翻译缺失时显示的界面文本
    :param group: [str] 设置页分组标识，取值见 QvQChat.runtime.config.GROUP_META
    :param order: [int] 分组内的显示顺序，数值越小越靠前
    :param widget: [str] 控件类型 (默认: "text")
    :param options: [list | None] 下拉与检查控件的候选值，None 表示不限定 (默认: None)
    :param minimum: [float | None] 数值控件的下限，None 表示不设下限 (默认: None)
    :param maximum: [float | None] 数值控件的上限，None 表示不设上限 (默认: None)
    :param step: [float | None] 滑块控件的步长，None 表示使用控件默认步长 (默认: None)
    :param placeholder: [str] 输入控件的占位提示 (默认: "")
    :param secret: [bool] 是否为敏感值，为 True 时界面按掩码显示 (默认: False)
    :param dangerous: [bool] 是否为高风险项，为 True 时界面标示为危险 (默认: False)
    :param items: [str] 列表控件的成员说明键 (默认: "")
    :return: dict[str, Any] 含 description（翻译键与兜底文本）与 ui（控件信息）两项的元数据
    """
    ui: dict[str, Any] = {"widget": widget, "group": group, "order": order}
    if options is not None:
        ui["options"] = options
    if minimum is not None:
        ui["min"] = minimum
    if maximum is not None:
        ui["max"] = maximum
    if step is not None:
        ui["step"] = step
    if placeholder:
        ui["placeholder"] = placeholder
    if secret:
        ui["secret"] = True
    if dangerous:
        ui["dangerous"] = True
    if items:
        ui["items"] = items
    return {"description": {"i18n": f"QvQChat.{key}", "default": text}, "ui": ui}


def translations(zh: str, tw: str, en: str, ja: str, ru: str) -> I18nKey:
    """构造一个配置说明的五语言翻译键，英文同时作为语言无关的兜底文本

    :param zh: [str] 简体中文文本
    :param tw: [str] 繁体中文文本
    :param en: [str] 英文文本，兼作兜底
    :param ja: [str] 日文文本
    :param ru: [str] 俄文文本
    :return: I18nKey 翻译键声明
    """
    return I18nKey(default=en, zh_CN=zh, zh_TW=tw, en=en, ja=ja, ru=ru)
