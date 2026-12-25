from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QFormLayout, QLineEdit, QMessageBox,
                               QVBoxLayout, QLabel, QPushButton, QHBoxLayout)

from services.auth_service import AuthError, SessionUser, authenticate
from ui.register_dialog import RegisterDialog

ICONS = Path(__file__).resolve().parent / "icons"


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход в систему")
        self.setFixedWidth(430)
        self.user = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(12)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo_path = ICONS / "logo.svg"
        if logo_path.exists():
            logo.setPixmap(QPixmap(str(logo_path)).scaled(
                72, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(logo)

        title = QLabel("Коми топонимика")
        title.setObjectName("pageTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Информационная система учёта топонимов\nРеспублики Коми")
        subtitle.setObjectName("pageSubtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)
        layout.addSpacing(6)

        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("Логин")
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("Пароль")
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.returnPressed.connect(self.do_login)

        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Логин", self.login_edit)
        form.addRow("Пароль", self.password_edit)
        layout.addLayout(form)

        btn_login = QPushButton("Войти")
        btn_login.setObjectName("primaryBtn")
        btn_login.setDefault(True)
        btn_login.clicked.connect(self.do_login)
        layout.addWidget(btn_login)

        row = QHBoxLayout()
        btn_guest = QPushButton("Войти как гость")
        btn_guest.clicked.connect(self.login_as_guest)
        btn_register = QPushButton("Регистрация")
        btn_register.clicked.connect(self.open_register)
        row.addWidget(btn_guest)
        row.addWidget(btn_register)
        layout.addLayout(row)

        btn_exit = QPushButton("Выход")
        btn_exit.clicked.connect(self.reject)
        layout.addWidget(btn_exit)

        self.login_edit.setFocus()

    def do_login(self):
        try:
            self.user = authenticate(self.login_edit.text(), self.password_edit.text())
        except AuthError as exc:
            QMessageBox.warning(self, "Ошибка входа", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка подключения", str(exc))
            return
        self.accept()

    def login_as_guest(self):
        self.user = SessionUser(id=None, login="guest",
                                full_name="Гость (демонстрационный доступ)",
                                roles=["guest"])
        self.accept()

    def open_register(self):
        dlg = RegisterDialog(self)
        if dlg.exec():
            self.login_edit.setText(dlg.login_edit.text())
            self.password_edit.setFocus()