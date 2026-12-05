"""Local startup diagnostics shared by the desktop and Device Bus worker."""

import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path


def state_directory():
    path = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Jarvis"
    path.mkdir(parents=True, exist_ok=True)
    return path


def startup_log(component):
    logger = logging.getLogger("jarvis.startup." + component)
    if not logger.handlers:
        handler = RotatingFileHandler(state_directory() / (component + "-startup.log"),
                                      maxBytes=256_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
