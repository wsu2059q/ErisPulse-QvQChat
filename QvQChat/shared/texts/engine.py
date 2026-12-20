"""模型层文案
模型池、分派与适配使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "no_vision_model": {
        "zh-CN": "模型池中没有可用的视觉模型：请在配置 task_models.vision 指定一个视觉模型（如 "
        '{"vision": "provider:model"}）',
        "zh-TW": "模型池中沒有可用的視覺模型：請在設定 task_models.vision 指定一個視覺模型",
        "en": "No vision-capable model in the pool: set task_models.vision to a vision model (e.g. "
        '{"vision": "provider:model"})',
        "ja": "プールに視覚モデルがありません：task_models.vision に視覚モデルを指定してください",
        "ru": 'В пуле нет модели со зрением: укажите task_models.vision (например, {"vision": "provider:model"})',
    },
    "vision_unavailable": {
        "zh-CN": "[图片无法识别：视觉模型不可用，请向用户说明你看不到这张图，不要臆测内容]",
        "zh-TW": "[圖片無法識別：視覺模型不可用，請向使用者說明你看不到這張圖]",
        "en": "[Image unavailable: no vision model could read it — tell the user you cannot see it, do not guess]",
        "ja": "[画像を認識できません：視覚モデルが利用できません。見えない旨を伝え、推測しないでください]",
        "ru": "[Изображение недоступно: зрительная модель недоступна — скажите пользователю, что не видите его, не "
        "угадывайте]",
    },
    "provider_base_url_required": {
        "zh-CN": "base_url 不能为空",
        "zh-TW": "base_url 不能為空",
        "en": "base_url is required",
        "ja": "base_url は必須です",
        "ru": "base_url обязателен",
    },
    "provider_no_models": {
        "zh-CN": "没有可用模型：请先在 Dashboard 配置提供商并启用模型",
        "zh-TW": "沒有可用模型：請先在 Dashboard 配置提供商並啟用模型",
        "en": "No models available: configure a provider and enable models in the Dashboard first",
        "ja": "利用可能なモデルなし：先に Dashboard でプロバイダーを設定してください",
        "ru": "Нет доступных моделей: сначала настройте провайдера в Dashboard",
    },
    "fetch_models_failed": {
        "zh-CN": "拉取模型列表失败: {error}",
        "zh-TW": "拉取模型列表失敗: {error}",
        "en": "Failed to fetch model list: {error}",
        "ja": "モデル一覧の取得に失敗: {error}",
        "ru": "Не удалось получить список моделей: {error}",
    },
    "engine_retry_exhausted": {
        "zh-CN": "模型调用失败（{reason}，已重试 {attempt} 次）",
        "zh-TW": "模型呼叫失敗（{reason}，已重試 {attempt} 次）",
        "en": "Model call failed ({reason}, retried {attempt} times)",
        "ja": "モデル呼び出し失敗（{reason}、{attempt} 回再試行）",
        "ru": "Сбой вызова модели ({reason}, попыток: {attempt})",
    },
    "engine_call_failed": {
        "zh-CN": "模型调用失败: {error}",
        "zh-TW": "模型呼叫失敗: {error}",
        "en": "Model call failed: {error}",
        "ja": "モデル呼び出し失敗: {error}",
        "ru": "Сбой вызова модели: {error}",
    },
    "engine_all_failed": {
        "zh-CN": "全部模型调用失败 → {errors}",
        "zh-TW": "全部模型呼叫失敗 → {errors}",
        "en": "All model calls failed → {errors}",
        "ja": "全モデルの呼び出しに失敗 → {errors}",
        "ru": "Все вызовы моделей не удались → {errors}",
    },
    "engine_continue": {
        "zh-CN": "你的上一条回复在长度限制处被截断。从截断处继续输出，不要重复已有内容，直接接着写完。",
        "zh-TW": "你的上一條回覆在長度限制處被截斷。從截斷處繼續輸出，不要重複已有內容，直接接著寫完。",
        "en": "Your previous reply was cut off by the length limit. Continue exactly from where it stopped. Do not "
        "repeat what you already wrote; finish the response.",
        "ja": "前の返答が長さ制限で途切れました。途切れた箇所から続けて出力し、"
        "既に書いた内容を繰り返さずそのまま完結させてください。",
        "ru": "Предыдущий ответ оборван по лимиту длины. Продолжи ровно с места обрыва, не повторяя уже написанное, и "
        "заверши ответ.",
    },
}
