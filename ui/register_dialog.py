from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QLineEdit,
                               QMessageBox, QVBoxLayout, QLabel)
from PySide6.QtCore import Qt

import services.user_service as user_service


class RegisterDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Регистрация")
        self.setFixedWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(12)

        title = QLabel("Создание учётной записи")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        hint = QLabel("После регистрации вам будет назначена роль «Оператор»:\n"
                      "можно добавлять и редактировать топонимы.")
        hint.setObjectName("pageSubtitle")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("не короче 3 символов")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Иванов Иван Иванович")
        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("user@example.ru")
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("не короче 6 символов")
        self.password2_edit = QLineEdit()
        self.password2_edit.setEchoMode(QLineEdit.Password)

        form = QFormLayout()
        form.setSpacing(10)
        form.addRow("Логин*", self.login_edit)
        form.addRow("ФИО*", self.name_edit)
        form.addRow("Email*", self.email_edit)
        form.addRow("Пароль*", self.password_edit)
        form.addRow("Повтор пароля*", self.password2_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Зарегистрироваться")
        buttons.button(QDialogButtonBox.Save).setObjectName("primaryBtn")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self.do_register)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def do_register(self):
        if self.password_edit.text() != self.password2_edit.text():
            QMessageBox.warning(self, "Проверка данных", "Пароли не совпадают")
            return
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Проверка данных", "Укажите ФИО")
            return
        try:
            user_service.register(
                self.login_edit.text(), self.password_edit.text(),
                self.name_edit.text(), self.email_edit.text())
        except user_service.ServiceError as exc:
            QMessageBox.warning(self, "Регистрация", str(exc))
            return
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка базы данных", str(exc))
            return
        QMessageBox.information(self, "Регистрация",
                                "Учётная запись создана. Войдите под своим логином.")
        self.accept()