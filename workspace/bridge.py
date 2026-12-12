from __future__ import annotations

import math
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

from core.autostart import set_autostart
from workspace.public_config import EDITABLE, public_config


class WorkspaceBridge(QObject):
    submit_text = Signal(str)
    test_microphone = Signal()
    test_voice = Signal()
    set_assistant_enabled = Signal(bool)
    toggle_voice = Signal()
    toggle_wake_word = Signal()
    clear_memory = Signal()
    reload_config = Signal()

    def __init__(self, orchestrator, config, config_path, publish):
        super().__init__()
        self.orchestrator = orchestrator
        self.config = config
        self.config_path = config_path
        self.app_dir = config_path.parent
        self.publish = publish

        self.submit_text.connect(orchestrator.process_user_text)
        self.test_microphone.connect(orchestrator.test_microphone)
        self.test_voice.connect(orchestrator.test_voice)
        self.set_assistant_enabled.connect(orchestrator.set_enabled)
        self.toggle_voice.connect(orchestrator.toggle_voice)
        self.toggle_wake_word.connect(orchestrator.toggle_wake_word)
        self.clear_memory.connect(orchestrator.clear_conversation_memory)
        self.reload_config.connect(orchestrator.reload_runtime_config)

    @Slot(dict)
    def apply_config_patch(self, patch: dict[str, Any]) -> None:
        changed = False
        for key, value in patch.items():
            if key not in EDITABLE:
                continue
            current = getattr(self.config, key)
            if type(current) is float:
                if type(value) not in (int, float) or not math.isfinite(value):
                    continue
                value = float(value)
            if type(value) is not type(current):
                continue
            if key == 'push_to_talk_key':
                value = value.strip().upper()
                if value not in ('', 'RIGHT ALT', 'SPACE') and not (len(value) == 1 and value in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'):
                    self.publish('log', 'Use Right Alt, a letter or digit with Ctrl+Alt, Space, or leave the shortcut blank.')
                    self.publish('config', public_config(self.config))
                    continue
            if key == "start_with_windows" and value != current:
                ok, message = set_autostart(value, self.app_dir)
                self.publish("log", message)
                if not ok:
                    self.publish("config", public_config(self.config))
                    continue
            setattr(self.config, key, value)
            changed = True
        if changed:
            self.config.save(self.config_path)
            self.orchestrator.reload_runtime_config()
            self.publish("config", public_config(self.config))
