from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QListWidget, QStackedWidget, QLabel, QFrame,
                               QPushButton, QMessageBox, QStyle)

from services.audit_service import log_action
from services.permissions import can
from ui.pages import (ToponymsPage, DashboardPage, TrashPage, AuditPage,
                      UsersPage, NotificationsPage)
from ui.import_page import ImportPage
from ui.api_page import ApiPage

ICONS = Path(__file__).resolve().parent / "icons"

ROLE_NAMES = {
    "admin": "Администратор",
    "manager": "Менеджер",
    "operator": "Оператор",
    "user": "Пользователь",
    "guest": "Гость",
}


class MainWindow(QMainWindow):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.logout_requested = False
        self.setWindowTitle(f"ИС «Коми топонимика» — {user.full_name}")
        self.setMinimumSize(1200, 780)

        central = QWidget()
        central.setObjectName("central")
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        side_box = QWidget()
        side_box.setObjectName("sidebarBox")
        side_box.setFixedWidth(230)
        side_layout = QVBoxLayout(side_box)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(0)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setIconSize(QSize(18, 18))
        side_layout.addWidget(self.sidebar, 1)

        self.btn_logout = QPushButton("Выйти")
        self.btn_logout.setObjectName("logoutBtn")
        self.btn_logout.setCursor(Qt.PointingHandCursor)
        self.btn_logout.clicked.connect(self.do_logout)
        side_layout.addWidget(self.btn_logout)

        root.addWidget(side_box)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(26, 20, 26, 16)
        right_layout.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        self.title_label = QLabel("Топонимы Республики Коми")
        self.title_label.setObjectName("pageTitle")
        self.subtitle_label = QLabel(
            "Справочник географических названий: поиск, редактирование, учёт источников")
        self.subtitle_label.setObjectName("pageSubtitle")
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        header.addLayout(title_box)
        header.addStretch()

        roles = ", ".join(ROLE_NAMES.get(r, r) for r in user.roles) if user.roles else "без роли"
        chip = QLabel(f"{user.full_name}\n{roles}")
        chip.setObjectName("userChip")
        chip.setAlignment(Qt.AlignCenter)
        header.addWidget(chip)
        right_layout.addLayout(header)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setSpacing(12)

        self.stack = QStackedWidget()
        card_layout.addWidget(self.stack)
        right_layout.addWidget(card, 1)

        root.addWidget(right, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Подключено к базе komi_toponymy")

        self.pages = {}
        self.page_keys = []
        self.add_page("Топонимы", "list.svg", "toponyms", ToponymsPage(user))
        self.add_page("Обзор", "chart.svg", "dashboard", DashboardPage(user))
        if can(user, "edit"):
            self.add_page("Импорт данных", "import.svg", "import", ImportPage(user))
        self.add_page("Внешние данные", "api.svg", "api", ApiPage(user))
        if can(user, "trash"):
            self.add_page("Корзина", "trash.svg", "trash", TrashPage(user))
        if can(user, "audit"):
            self.add_page("Журнал аудита", "audit.svg", "audit", AuditPage(user))
        if can(user, "users"):
            self.add_page("Пользователи", "users.svg", "users", UsersPage(user))
        if user.id:
            self.add_page("Уведомления", "bell.svg", "notifications", NotificationsPage(user))

        self.sidebar.currentRowChanged.connect(self.on_page_changed)
        self.sidebar.setCurrentRow(0)

        QShortcut(QKeySequence("Ctrl+F"), self, activated=self.focus_search)

    PAGE_TITLES = {
        "toponyms": ("Топонимы Республики Коми",
                     "Справочник географических названий: поиск, редактирование, учёт источников"),
        "dashboard": ("Обзор", "Сводные показатели по справочнику топонимов"),
        "import": ("Импорт данных",
                   "Загрузка топонимов из CSV: проверка колонок, предпросмотр, отчёт об ошибках"),
        "api": ("Внешние данные",
                "Справочные сведения из Wikidata: запрос, кеш с TTL, запись описания"),
        "trash": ("Корзина",
                  "Удалённые записи: восстановление или окончательное удаление"),
        "audit": ("Журнал аудита", "История действий пользователей системы"),
        "users": ("Пользователи", "Учётные записи, роли и блокировка доступа"),
        "notifications": ("Уведомления", "Служебные сообщения пользователю"),
    }

    def add_page(self, title, icon_name, key, widget):
        icon_path = ICONS / icon_name
        if icon_path.exists():
            icon = QIcon(str(icon_path))
        else:
            icon = self.style().standardIcon(QStyle.SP_FileIcon)
        self.sidebar.addItem(title)
        item = self.sidebar.item(self.sidebar.count() - 1)
        item.setIcon(icon)
        item.setSizeHint(QSize(0, 44))
        self.stack.addWidget(widget)
        self.pages[key] = widget
        self.page_keys.append(key)

    def on_page_changed(self, index):
        self.stack.setCurrentIndex(index)
        key = self.page_keys[index] if 0 <= index < len(self.page_keys) else "toponyms"
        title, subtitle = self.PAGE_TITLES.get(key, self.PAGE_TITLES["toponyms"])
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)

    def focus_search(self):
        page = self.pages.get("toponyms")
        if page is not None:
            self.sidebar.setCurrentRow(0)
            page.search_edit.setFocus()

    def do_logout(self):
        answer = QMessageBox.question(
            self, "Выход из системы",
            "Завершить работу и вернуться к окну входа?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        if self.user.id:
            try:
                log_action(self.user.id, "LOGOUT", "user_account", self.user.id)
            except Exception:
                pass
        self.logout_requested = True
        self.close()