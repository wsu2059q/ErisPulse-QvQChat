"""模型层基础类型
模型调用请求、响应、任务分派规格与模型层异常。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..core.errors import QvQChatError

__all__ = ["ChatRequest", "ChatResponse", "EngineError", "TaskSpec", "ToolCall"]


@dataclass
class ToolCall:
    """模型发出的一次工具调用

    :attribute call_id: [str] 模型给出的调用标识，工具结果据此关联回该调用
    :attribute name: [str] 工具名
    :attribute arguments: [dict[str, Any]] 工具参数；参数不是 JSON 对象时为空字典
    """

    call_id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ChatRequest:
    """一次模型调用请求

    :attribute messages: [list[dict[str, Any]]] OpenAI 消息格式的对话列表，含系统消息
    :attribute tools: [list[dict[str, Any]] | None] 工具的 JSON Schema 列表，None 表示不携带工具 (默认: None)
    :attribute model: [str | None] 指定的模型池 id，None 表示由分派器选择 (默认: None)
    :attribute temperature: [float | None] 采样温度，None 表示沿用模型配置 (默认: None)
    :attribute max_tokens: [int | None] 单次生成的最大 token 数，None 表示不限制 (默认: None)
    :attribute output_budget: [int] 本次请求的输出 token 预算，0 表示不设预算 (默认: 0)
    :attribute needs: [list[str] | None] 模型须具备的能力，如 vision、tool_call (默认: None)
    :attribute reasoning_effort: [str] 推理强度：off、low、medium、high，空串表示沿用模型配置 (默认: "")
    """

    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    output_budget: int = 0
    needs: list[str] | None = None
    reasoning_effort: str = ""


@dataclass
class TaskSpec:
    """任务分派规格：按任务类别、能力与偏好选择模型

    :attribute kind: [str] 任务类别：chat、compact、title、announce、vision、tool_heavy、toolselect (默认: "chat")
    :attribute needs: [list[str] | None] 模型须具备的能力 (默认: None)
    :attribute prefer: [str] 模型偏好，cheap 表示优先低成本模型 (默认: "")
    :attribute model: [str | None] 指定的模型池 id (默认: None)
    :attribute chat_key: [str] 发起任务的会话键，用于按会话类型选模型 (默认: "")
    :attribute priority: [int] 并发排队优先级，数值越小越先获得并发名额 (默认: 0)
    """

    kind: str = "chat"
    needs: list[str] | None = None
    prefer: str = ""
    model: str | None = None
    chat_key: str = ""
    priority: int = 0


@dataclass
class ChatResponse:
    """一次模型调用的结果

    :attribute content: [str | None] 回复正文，模型只给出工具调用时为 None (默认: None)
    :attribute tool_calls: [list[ToolCall]] 模型发出的工具调用 (默认: 空列表)
    :attribute model: [str] 实际应答的模型池 id (默认: "")
    :attribute usage: [dict[str, Any]] 用量，含 prompt_tokens、completion_tokens、total_tokens (默认: 空字典)
    :attribute images_stripped: [bool] 模型不接受图片、已去掉图片重试时为 True (默认: False)
    :attribute stripped_image_urls: [list[str]] 被去掉的图片地址 (默认: 空列表)
    """

    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    model: str = ""
    usage: dict[str, Any] = field(default_factory=dict)
    images_stripped: bool = False
    stripped_image_urls: list[str] = field(default_factory=list)


class EngineError(QvQChatError):
    """模型调用失败：鉴权、限流、连接、服务端错误或响应无法解析"""
