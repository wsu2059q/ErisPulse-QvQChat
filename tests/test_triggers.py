from __future__ import annotations

import asyncio

import pytest

from QvQChat.triggers import TriggerManager

from fakes import FakeChatEvent, FakeMain


class FakeCommand:
    def __init__(self):
        self.commands: dict[str, dict] = {}
        self.handlers: dict[str, object] = {}

    def __call__(self, name, aliases=None, help=None):
        def decorator(func):
            self.commands[name] = {"aliases": list(aliases or []), "help": help}
            self.handlers[name] = func
            return func

        return decorator

    def unregister(self, handler):
        for name, registered in list(self.handlers.items()):
            if registered is handler:
                self.handlers.pop(name, None)
                self.commands.pop(name, None)
                return True
        return False


def make_trigger_main():
    main = FakeMain()
    manager = TriggerManager(main)
    main.triggers = manager
    command = FakeCommand()
    manager._command_api = command
    return main, manager, command


async def test_command_trigger_registers_and_runs():
    main, manager, command = make_trigger_main()
    record = await manager.save({
        "name": "hello",
        "kind": "command",
        "command": "hello",
        "aliases": ["hi"],
        "prompt": "打招呼：{args}",
        "context": "触发者 {sender_name}",
    })
    assert "hello" in command.handlers
    await command.handlers["hello"](FakeChatEvent(text="/hello 世界"))
    assert main.prompts
    chat_key, prompt, kwargs = main.prompts[-1]
    assert prompt == "打招呼：世界"
    assert kwargs["extra_system"] == "触发者 群主"
    assert kwargs["persist"] is False
    await manager.delete(record["id"])
    assert "hello" not in command.handlers


async def test_command_trigger_disable_unregisters():
    _, manager, command = make_trigger_main()
    record = await manager.save({
        "name": "daily",
        "kind": "command",
        "command": "daily",
        "prompt": "日报",
    })
    assert "daily" in command.handlers
    await manager.set_enabled(record["id"], False)
    assert "daily" not in command.handlers
    await manager.set_enabled(record["id"], True)
    assert "daily" in command.handlers


async def test_message_trigger_matches_injects_and_cooldown():
    main, manager, _ = make_trigger_main()
    await manager.save({
        "name": "report watch",
        "kind": "message",
        "match": {"keywords": ["日报"]},
        "prompt": "处理：{text}",
        "context": "来自 {chat_key}",
        "cooldown": 60,
    })
    event = FakeChatEvent(text="帮我生成日报")
    handled = await manager.handle_message(event, "onebot11:group:1", "帮我生成日报")
    assert handled is True
    await asyncio.gather(*main.spawned)
    assert main.prompts[-1][1] == "处理：帮我生成日报"
    assert main.prompts[-1][2]["extra_system"] == "来自 onebot11:group:1"
    before = len(main.prompts)
    assert await manager.handle_message(event, "onebot11:group:1", "再来一份日报") is True
    assert len(main.prompts) == before
    runs = await manager.runs()
    assert runs and runs[-1]["status"] == "ok"


async def test_message_trigger_scope_and_permission():
    main, manager, _ = make_trigger_main()
    await manager.save({
        "name": "admin only",
        "kind": "message",
        "match": {"keywords": ["部署"], "chat_keys": ["onebot11:group:*"]},
        "permission": "admin",
        "prompt": "部署",
    })
    main.is_admin = lambda user_id, origin="chat", platform="": False
    assert await manager.handle_message(
        FakeChatEvent(text="部署一下"), "onebot11:group:1", "部署一下"
    ) is False
    assert await manager.handle_message(
        FakeChatEvent(text="部署一下"), "onebot11:private:1", "部署一下"
    ) is False


async def test_replace_external_syncs_and_removes_stale():
    _, manager, _ = make_trigger_main()
    await manager.replace_external({"Demo": [{
        "id": "welcome",
        "name": "welcome",
        "kind": "message",
        "match": {"keywords": ["欢迎"]},
        "prompt": "欢迎",
    }]})
    records = await manager.list()
    assert [item["id"] for item in records] == ["eco.Demo.welcome"]
    await manager.replace_external({"Demo": []})
    assert await manager.list() == []


async def test_invalid_triggers_rejected():
    _, manager, _ = make_trigger_main()
    with pytest.raises(ValueError):
        await manager.save({"name": "x", "kind": "message", "match": {}})
    with pytest.raises(ValueError):
        await manager.save({"name": "x", "kind": "command", "command": "qvq"})
    with pytest.raises(ValueError):
        await manager.save({"name": "x", "kind": "message", "match": {"regex": "("}})
