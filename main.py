import sys
from pathlib import Path

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from ui.login_dialog import LoginDialog
from ui.main_window import MainWindow

BASE_DIR = Path(__file__).resolve().parent


def apply_style(app: QApplication):
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    qss = BASE_DIR / "ui" / "styles.qss"
    if qss.exists():
        app.setStyleSheet(qss.read_text(encoding="utf-8"))


def main():
    app = QApplication(sys.argv)
    apply_style(app)

    while True:
        login = LoginDialog()
        if not login.exec():
            sys.exit(0)

        window = MainWindow(login.user)
        window.show()
        app.exec()

        if not window.logout_requested:
            sys.exit(0)


if __name__ == "__main__":
    main()