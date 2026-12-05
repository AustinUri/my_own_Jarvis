"""Local startup diagnostics shared by the desktop and Device Bus worker."""

import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import subprocess
import sys
import time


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


def supervise(component):
    module = {"desktop": "main", "worker": "cloud_client.windows_device"}[component]
    root = Path(__file__).resolve().parents[1]
    log = startup_log(component + "-supervisor")
    log.info("Supervisor started (pid %s).", os.getpid())
    while True:
        try:
            child = subprocess.Popen([sys.executable, "-m", module], cwd=root)
        except OSError as error:
            log.error("Unable to launch %s (error %s).", component, error.errno)
            return 1
        log.info("Started %s launcher (pid %s).", component, child.pid)
        status = child.wait()
        if status == 0:
            log.info("%s exited normally.", component)
            return 0
        log.warning("%s exited with status %s. Restarting in 10 seconds.", component, status)
        time.sleep(10)


if __name__ == "__main__":
    raise SystemExit(supervise(sys.argv[1]))
