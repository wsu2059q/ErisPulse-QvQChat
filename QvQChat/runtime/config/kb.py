"""知识库配置
知识库领域的配置字段与对应的五语言界面说明。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .memory import MemoryConfig, MemoryI18n
from .meta import describe, translations

__all__ = ["KbConfig", "KbI18n"]


@dataclass
class KbConfig(MemoryConfig):
    """知识库配置字段"""

    kb_auto_inject: bool = field(
        default=True, metadata=describe("kb_auto_inject", "对话时自动检索知识库相关片段注入系统提示", "kb", 1, "switch")
    )

    kb_top_k: int = field(default=2, metadata=describe("kb_top_k", "自动注入的知识库片段数上限", "kb", 2, "number"))

    kb_chunk_size: int = field(
        default=400, metadata=describe("kb_chunk_size", "知识库条目检索分块的目标字符数", "kb", 3, "number")
    )

    kb_chunk_overlap: int = field(
        default=50, metadata=describe("kb_chunk_overlap", "知识库相邻分块的重叠字符数", "kb", 4, "number")
    )

    kb_triggers_enabled: bool = field(
        default=True,
        metadata=describe(
            "kb_triggers_enabled",
            "世界书触发注入：条目配置 triggers 关键词后，最近对话命中即注入该条目（SillyTavern World Info 模式，"
            "与检索注入并存）",
            "kb",
            5,
            "switch",
        ),
    )

    kb_trigger_window: int = field(
        default=5,
        metadata=describe("kb_trigger_window", "世界书触发扫描的最近消息条数（含本次消息）", "kb", 6, "number"),
    )

    kb_cooldown_min: int = field(
        default=30,
        metadata=describe(
            "kb_cooldown_min",
            "世界书条目新添加时的默认触发冷却分钟数（冷却期内不再注入，条目级 cooldown_min 可覆盖；0 不冷却）",
            "kb",
            7,
            "number",
        ),
    )

    embedding_enabled: bool = field(
        default=False,
        metadata=describe(
            "embedding_enabled", "语义检索：向量层可用时按余弦相似度检索；不可用自动回退词面打分", "kb", 8, "switch"
        ),
    )

    embedding_model: str = field(
        default="",
        metadata=describe(
            "embedding_model", "向量模型名（如 text-embedding-3-small；留空用 provider 内 model）", "kb", 9, "text"
        ),
    )

    embedding_provider: dict = field(
        default_factory=dict,
        metadata=describe(
            "embedding_provider",
            "向量服务配置（JSON：base_url / api_key / model；OpenAI 兼容 /v1/embeddings）",
            "kb",
            10,
            "json",
            secret=True,
        ),
    )


class KbI18n(MemoryI18n):
    """知识库配置字段的五语言说明，键路径为 QvQChat.<字段名>"""

    kb_auto_inject = translations(
        "对话时自动检索知识库相关片段注入系统提示",
        "对话时自動檢索知識庫相关片段注入系统提示",
        "Auto-inject relevant knowledge base entries into the system prompt",
        "会話時に知識ベースの関連断片を自動検索してシステムプロンプトへ注入",
        "Автоматически искать релевантные фрагменты базы знаний при диалоге и внедрять в системный промпт",
    )

    kb_top_k = translations(
        "自动注入的知识库片段数上限",
        "自動注入的知識庫片段数上限",
        "Max semantic-search hits injected per turn",
        "自動注入する知識ベース断片数の上限",
        "Лимит внедряемых за ход фрагментов базы знаний",
    )

    kb_chunk_size = translations(
        "知识库条目检索分块的目标字符数",
        "知識庫條目檢索分塊的目标字符数",
        "Knowledge base chunk size in characters",
        "知識ベース項目検索分割の目標文字数",
        "Целевое число символов чанка при поиске по базе знаний",
    )

    kb_chunk_overlap = translations(
        "知识库相邻分块的重叠字符数",
        "知識庫相邻分塊的重疊字符数",
        "Overlap between adjacent chunks in characters",
        "知識ベースの隣接チャンク間の重複文字数",
        "Число символов перекрытия соседних чанков базы знаний",
    )

    kb_triggers_enabled = translations(
        "世界书触发注入：条目配置 triggers 关键词后，最近对话命中即注入该条目（SillyTavern World Info 模式，"
        "与检索注入并存）",
        "世界书觸發注入：條目設定 triggers 关键词后，最近对话命中即注入该條目（SillyTavern World Info 模式，"
        "与檢索注入并存）",
        "Lorebook trigger injection: entries with triggers keywords are injected when recent chat hits them "
        "(SillyTavern World Info mode; coexists with retrieval injection)",
        "ワールドブックトリガー注入：項目に triggers キーワードを設定すると、最近の会話で命中した時点でその項目を注入"
        "（SillyTavern World Info 方式、検索注入と併存）",
        "Триггерное внедрение лорбука: записи с заданными ключевыми словами triggers внедряются при совпадении в "
        "недавнем диалоге (режим SillyTavern World Info, сосуществует с поисковым внедрением)",
    )

    kb_trigger_window = translations(
        "世界书触发扫描的最近消息条数（含本次消息）",
        "世界书觸發扫描的最近訊息条数（含本次訊息）",
        "Recent messages scanned for lorebook triggers",
        "ワールドブックトリガー走査の最近メッセージ数（今回のメッセージを含む）",
        "Сколько последних сообщений (включая текущее) сканируется на триггеры лорбука",
    )

    kb_cooldown_min = translations(
        "世界书条目新添加时的默认触发冷却分钟数（冷却期内不再注入，条目级 cooldown_min 可覆盖；0 不冷却）",
        "世界书條目新添加时的預設觸發冷卻分钟数（冷卻期内不再注入，條目级 cooldown_min 可覆盖；0 不冷卻）",
        "Default trigger cooldown in minutes for newly added lorebook entries (no injection while cooling; per-entry "
        "cooldown_min overrides; 0 = no cooldown)",
        "ワールドブック項目の新規追加時の既定トリガークールダウン（分）。クールダウン中は再注入しない。"
        "項目単位の cooldown_min で上書き可。0 でクールダウンなし",
        "Кулдаун триггера по умолчанию (минуты) для новых записей лорбука (во время кулдауна повторно не внедряется; "
        "cooldown_min записи переопределяет; 0 — без кулдауна)",
    )

    embedding_enabled = translations(
        "语义检索：向量层可用时按余弦相似度检索；不可用自动回退词面打分",
        "語意檢索：向量層可用時按餘弦相似度檢索；不可用自動回退詞面打分",
        "Semantic retrieval via embeddings; falls back to keyword scoring when unavailable",
        "意味検索：ベクトル層が使えるときはコサイン類似度、使えないときは語句スコアに自動フォールバック",
        "Семантический поиск по эмбеддингам; при недоступности — откат к поиску по словам",
    )

    embedding_model = translations(
        "向量模型名，如 text-embedding-3-small；留空用向量服务配置里的 model",
        "向量模型名稱，如 text-embedding-3-small；留空使用向量服務設定裡的 model",
        "Embedding model, e.g. text-embedding-3-small; empty = the model in provider config",
        "埋め込みモデル名（例 text-embedding-3-small）。空欄なら vector 設定の model を使用",
        "Модель эмбеддингов, напр. text-embedding-3-small; пусто — model из конфигурации провайдера",
    )

    embedding_provider = translations(
        "向量服务配置 JSON：base_url / api_key / model，OpenAI 兼容 /v1/embeddings",
        "向量服務設定 JSON：base_url / api_key / model，OpenAI 相容 /v1/embeddings",
        "Embedding provider JSON: base_url / api_key / model, OpenAI-compatible /v1/embeddings",
        "ベクトルサービスの JSON 設定：base_url / api_key / model、OpenAI 互換 /v1/embeddings",
        "JSON конфигурации эмбеддингов: base_url / api_key / model, OpenAI-совместимый /v1/embeddings",
    )
