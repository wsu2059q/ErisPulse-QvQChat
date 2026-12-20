"""技能配置
技能领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .kb import KbConfig, KbI18n
from .meta import describe, translations

__all__ = ["SkillsConfig", "SkillsI18n"]


@dataclass
class SkillsConfig(KbConfig):
    """技能配置字段"""

    skills_dir: str = field(
        default="data/QvQChat/skills",
        metadata=describe(
            "skills_dir", "技能目录（每个 .md 文件一个技能，frontmatter 含 name/description）", "skills", 1
        ),
    )

    skills_disabled: list[str] = field(
        default_factory=list,
        metadata=describe("skills_disabled", "禁用的技能名列表", "skills", 2, "list", items="skills"),
    )

    skill_dev: bool = field(
        default=True,
        metadata=describe(
            "skill_dev",
            "模块开发能力：启用内置 erispulse-dev 技能（开发流程/约定）与 reload_module 热加载工具（仅管理员）",
            "skills",
            3,
            "switch",
        ),
    )


class SkillsI18n(KbI18n):
    """技能配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    skills_dir = translations(
        "技能目录（每个 .md 文件一个技能，frontmatter 含 name/description）",
        "技能目錄（每個 .md 檔案一個技能，frontmatter 含 name/description）",
        "Skills directory (one .md per skill, frontmatter with name/description)",
        "スキルディレクトリ（.md ごとに1スキル）",
        "Каталог навыков (один .md на навык)",
    )

    skills_disabled = translations(
        "禁用的技能名列表",
        "停用的技能名列表",
        "Disabled skill names",
        "無効なスキル名一覧",
        "Список отключённых навыков",
    )

    skill_dev = translations(
        "模块开发能力：启用内置 erispulse-dev 技能（开发流程/约定）与 reload_module 热加载工具（仅管理员）",
        "模組開發能力：啟用內建 erispulse-dev 技能與 reload_module 熱載入工具（僅管理員）",
        "Module development: enables the erispulse-dev skill and the reload_module hot-reload tool (admins only)",
        "モジュール開発：erispulse-dev スキルと reload_module ツールを有効化（管理者のみ）",
        "Разработка модулей: включает навык erispulse-dev и инструмент reload_module (только админы)",
    )
