"""Application identity shared by the native workspace and standalone window."""

import os
from pathlib import Path

from PySide6.QtGui import QIcon


ASSETS = Path(__file__).with_name('assets')


def set_windows_app_id():
    if os.name == 'nt':
        import ctypes

        app_id = (ASSETS / 'app-id.txt').read_text(encoding='ascii').strip()
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(app_id))


def apply_branding(app):
    app.setApplicationName('JARVIS')
    app.setWindowIcon(QIcon(str(ASSETS / 'jarvis.ico')))
