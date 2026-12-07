from __future__ import annotations

import sys
import os
import traceback


def main() -> int:
    if "--private-ai" in sys.argv:
        from pathlib import Path
        from PySide6.QtWidgets import QApplication
        from agent.private_brain import PrivateBrain
        from core.config import AppConfig
        from workspace.branding import apply_branding, set_windows_app_id
        from workspace.private_ai_dialog import open_private_ai

        set_windows_app_id()
        app = QApplication([sys.argv[0]])
        apply_branding(app)
        config = AppConfig.load(Path(__file__).resolve().with_name("config.json"))
        dialog = open_private_ai(lambda: PrivateBrain(config=config))
        if dialog is None:
            return 1
        return app.exec()
    if "--legacy" in sys.argv:
        sys.argv = [arg for arg in sys.argv if arg != "--legacy"]
        from legacy_main import main as legacy_main
        return legacy_main()
    log = None
    if os.name == "nt":
        from core.windows_startup import startup_log
        log = startup_log("desktop")
        log.info("Desktop launch requested (pid %s).", os.getpid())
    try:
        from workspace.launcher import main as workspace_main
        return workspace_main()
    except Exception as error:
        if log:
            frame = traceback.extract_tb(error.__traceback__)[-1]
            log.error("Desktop failed: %s in %s:%s", type(error).__name__,
                      os.path.basename(frame.filename), frame.lineno)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
