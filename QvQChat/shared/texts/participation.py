"""群聊参与文案
群聊参与决策使用的界面文案。
"""

from __future__ import annotations

__all__ = ["STRINGS"]

STRINGS: dict[str, dict[str, str]] = {
    "participate_budget_hourly": {
        "zh-CN": "本群本小时主动发言已达上限（{limit} 条）",
        "zh-TW": "本群本小時主動發言已達上限（{limit} 條）",
        "en": "Hourly speech limit reached for this chat ({limit} per hour)",
        "ja": "このチャットの1時間あたり発言上限に達しました（{limit} 件）",
        "ru": "Достигнут часовой лимит сообщений для этого чата ({limit} в час)",
    },
    "participate_quiet_hours": {
        "zh-CN": "深夜静默时段（{window}）——这个点不该主动说话，安心睡觉",
        "zh-TW": "深夜靜默時段（{window}）——這個點不該主動說話，安心睡覺",
        "en": "Quiet hours ({window}) — no proactive speaking at this hour",
        "ja": "夜間サイレントタイム（{window}）——この時間は自発的に話さない",
        "ru": "Тихие часы ({window}) — в это время не говорим без запроса",
    },
    "participate_budget_cooldown": {
        "zh-CN": "发言冷却中（剩余约 {seconds} 秒）",
        "zh-TW": "發言冷卻中（剩餘約 {seconds} 秒）",
        "en": "Speech cooldown in progress (about {seconds}s remaining)",
        "ja": "発言クールダウン中（残り約 {seconds} 秒）",
        "ru": "Идёт пауза между сообщениями (осталось около {seconds} с)",
    },
    "participate_budget_daily": {
        "zh-CN": "今日全局主动发言上限已达（{limit} 条）",
        "zh-TW": "今日全局主動發言上限已達（{limit} 條）",
        "en": "Daily global proactive speech limit reached ({limit} per day)",
        "ja": "本日のグローバル能動発言上限に達しました（{limit} 件）",
        "ru": "Достигнут дневной лимит инициативных сообщений ({limit} в день)",
    },
    "participate_provider_timeout": {
        "zh-CN": "提供者 {provider} 决策超时，视为沉默",
        "zh-TW": "提供者 {provider} 決策逾時，視為沉默",
        "en": "Provider {provider} timed out deciding; treated as silent",
        "ja": "プロバイダ {provider} の判定がタイムアウトし、沈黙として扱います",
        "ru": "Поставщик {provider} не ответил вовремя; считается молчанием",
    },
    "participate_provider_error": {
        "zh-CN": "提供者 {provider} 决策异常: {error}",
        "zh-TW": "提供者 {provider} 決策異常: {error}",
        "en": "Provider {provider} decision error: {error}",
        "ja": "プロバイダ {provider} の判定エラー: {error}",
        "ru": "Ошибка решения поставщика {provider}: {error}",
    },
    "participate_score_below": {
        "zh-CN": "最高分 {score} 未达阈值 {threshold}，保持沉默",
        "zh-TW": "最高分 {score} 未達閾值 {threshold}，保持沉默",
        "en": "Best score {score} below threshold {threshold}; staying silent",
        "ja": "最高スコア {score} が閾値 {threshold} 未満のため沈黙を維持します",
        "ru": "Лучший балл {score} ниже порога {threshold}; остаюсь в тишине",
    },
    "participate_providers_updated": {
        "zh-CN": "参与决策提供者已刷新：新增 [{added}]，移除 [{removed}]",
        "zh-TW": "參與決策提供者已刷新：新增 [{added}]，移除 [{removed}]",
        "en": "Participation providers refreshed: added [{added}], removed [{removed}]",
        "ja": "参加判断プロバイダを更新しました：追加 [{added}]、削除 [{removed}]",
        "ru": "Поставщики решений участия обновлены: добавлены [{added}], удалены [{removed}]",
    },
}
