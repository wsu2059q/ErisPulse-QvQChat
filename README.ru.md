<div align="center">

[简体中文](README.md) | [繁體中文](README.zh-TW.md) | [English](README.en.md) | [日本語](README.ja.md) | Русский

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="120" alt="ErisPulse" />

# ErisPulse-QvQChat

Модуль агента ErisPulse для диалогов, инструментов расширений, памяти, фоновых задач и наблюдения за выполнением.

[![PyPI](https://img.shields.io/pypi/v/ErisPulse-QvQChat)](https://pypi.org/project/ErisPulse-QvQChat/) [![Python](https://img.shields.io/badge/Python-3.11%2B-FFD43B)](pyproject.toml) [![CI](https://img.shields.io/github/actions/workflow/status/wsu2059q/ErisPulse-QvQChat/ci.yml)](https://github.com/wsu2059q/ErisPulse-QvQChat/actions/workflows/ci.yml) [![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

## Как это работает

После проверки триггеров и прав модель выбирает инструменты модулей и расширений ErisPulse с учётом контекста диалога. Уведомления и запросы поступают во входящие или запускают настроенную обработку. Ответами и памятью управляют общие службы выполнения.

Длинные задачи можно делегировать субагентам с отдельными диалогами, которые возвращают результат в исходный диалог. Консоль показывает связи запусков, временную шкалу, расход, аудит и резервные копии. Обмен контекстом и действия экономии токенов настраиваются отдельно.

```text
Сообщение / запрос -> Триггеры и права -> Контекст -> Модель и инструменты -> Ответ и память
                                                        |
                                                        +-> Подзадача -> Отчёт в исходный диалог
```

## Установка

Нужны Python 3.11+, ErisPulse 2.12.1+, адаптер платформы и OpenAI-совместимая модель.

```bash
epsdk install ErisPulse-QvQChat
# или
pip install ErisPulse-QvQChat
```

## Использование

1. Откройте QvQChat через Dashboard или `/QvQChat/view`. При отдельном запуске токен доступа указан в журнале старта.
2. Добавьте провайдера, API Key и модель, затем настройте персону и права инструментов.
3. Укажите администраторов чата:

```toml
[QvQChat]
admins = ["123456"]
```

4. Напишите боту лично или упомяните его в группе. `/qvq` показывает команды; задачи и диалоги доступны в консоли.

Личные данные по умолчанию не попадают в ответы группе. Настройки диалога управляют источниками, границами аккаунтов и добавлением долговременной памяти. Экономия токенов показывает действующие действия, а не только общий переключатель.

## Интерфейс

[Онлайн-демо с тестовыми данными](https://qvqdemo.erisdev.com)

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/chat-ru.png" width="860" alt="Диалог" />

<img src="https://raw.githubusercontent.com/wsu2059q/ErisPulse-QvQChat/v5/.github/assets/overview-ru.png" width="860" alt="Обзор" />

## Расширения и документация

Модули ErisPulse могут предоставлять сервисы, персоны, знания и навыки с проверкой прав. Инструменты также доступны через MCP-серверы.

- [Установка](INSTALL.md)
- [Архитектура](ARCHITECTURE.md) · [Разработка расширений](docs/extensions.md) · [История изменений](CHANGELOG.md)
- Дополнительные модули: [QvQStalker](https://github.com/wsu2059q/ErisPulse-QvQStalker) · [QvQMemes](https://github.com/wsu2059q/ErisPulse-QvQMemes) · [QvQComputer](https://github.com/wsu2059q/ErisPulse-QvQComputer)

[MIT](LICENSE)
