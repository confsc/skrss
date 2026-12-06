import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)
ui_dir = os.path.join(current_dir, "ui")
if ui_dir not in sys.path:
    sys.path.insert(0, ui_dir)
meipass = getattr(sys, "_MEIPASS", None)
shared_candidates = (
    [os.path.join(meipass, "shared")] if meipass else []
) + [os.path.abspath(os.path.join(current_dir, "..", "shared"))]
for shared_dir in shared_candidates:
    if os.path.isdir(shared_dir) and shared_dir not in sys.path:
        sys.path.insert(0, shared_dir)

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from logic.single_instance import check_single_instance
from styles import GLOBAL_APP_STYLE

if False:
    # PyInstaller static analysis hooks (ensures all dynamic imports are packaged in EXE)
    import PyQt5.QtSvg  # noqa: F401
    import admin_config  # noqa: F401
    import config  # noqa: F401
    import kb_theme  # noqa: F401
    import requests  # noqa: F401
    import ui.learning_window  # noqa: F401
    import ui.quiz_window  # noqa: F401
    import ui.student_form  # noqa: F401
    import ui.waiting_dialog  # noqa: F401
    import ui.quiz_dialog  # noqa: F401
    import ui.photo_quiz_dialog  # noqa: F401
    import ui.result_dialog  # noqa: F401
    import ui.admin_auth_dialog  # noqa: F401
    import ui.admin_editor_dialog  # noqa: F401
    import logic.network  # noqa: F401
    import logic.data_loader  # noqa: F401
    import logic.scoring  # noqa: F401


def resource_path(relative_path):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def main():
    check_single_instance()

    # Включение поддержки High-DPI экранов до создания QApplication
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    from ui.start_screen import StartScreen

    app = QApplication(sys.argv)
    app.setStyleSheet(GLOBAL_APP_STYLE)

    icon_path = resource_path("icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = StartScreen()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
