import csv

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QMessageBox,
                               QLabel, QHeaderView, QInputDialog, QFrame, QFileDialog,
                               QGridLayout)

import db
import repositories.toponym_repository as repo
import services.user_service as user_service
from services.audit_service import log_action
from services.permissions import can
from ui.toponym_form import ToponymForm
from ui.photo_panel import PhotoPanel, sync_photo

STATUS_COLORS = {
    "Новый": ("#EDEFF1", "#3C4F49"),
    "В работе": ("#FBF0D9", "#8A6412"),
    "Завершён": ("#DCEAE3", "#1F6F5C"),
    "Архив": ("#EFEADE", "#6B7A75"),
}

NOTIFY_TYPES = {
    "info": "Информация",
    "success": "Успешно",
    "warning": "Предупреждение",
    "error": "Ошибка",
}


def dict_names(table):
    try:
        return [r["name"] for r in db.fetch_all(
            f"SELECT name FROM {table} ORDER BY name")]
    except Exception:
        return []


def make_table(headers, stretch_column=None):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.setSelectionMode(QTableWidget.SingleSelection)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(36)
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    header.setHighlightSections(False)
    header.setSectionsClickable(True)
    if stretch_column is not None:
        header.setSectionResizeMode(stretch_column, QHeaderView.Stretch)
    else:
        header.setSectionResizeMode(QHeaderView.Stretch)
    return table


def row_id(table):
    row = table.currentRow()
    if row < 0:
        QMessageBox.information(None, "Выбор записи", "Выберите строку в таблице")
        return None
    return int(table.item(row, 0).text())


class ToponymsPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        self.sort_col = 1
        self.sort_reverse = False
        self.rows = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по наименованию или значению (Ctrl+F)")
        self.status_combo = QComboBox()
        self.status_combo.addItem("Все статусы", None)
        for s in repo.dictionaries()["statuses"]:
            self.status_combo.addItem(s["name"], s["id"])
        self.type_combo = QComboBox()
        self.type_combo.addItem("Все типы", None)
        for name in dict_names("toponym_type"):
            self.type_combo.addItem(name, name)
        self.district_combo = QComboBox()
        self.district_combo.addItem("Все районы", None)
        for name in dict_names("district"):
            self.district_combo.addItem(name, name)
        self.btn_export = QPushButton("Экспорт CSV")
        self.btn_refresh = QPushButton("Обновить")
        top.addWidget(self.search_edit, 1)
        top.addWidget(self.type_combo)
        top.addWidget(self.district_combo)
        top.addWidget(self.status_combo)
        top.addWidget(self.btn_export)
        top.addWidget(self.btn_refresh)
        layout.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(14)

        self.table = make_table(
            ["ID", "Наименование", "Тип", "Район", "Статус"], stretch_column=1)
        self.table.setColumnWidth(0, 45)
        self.table.setColumnWidth(2, 95)
        self.table.setColumnWidth(3, 150)
        self.table.setColumnWidth(4, 95)
        body.addWidget(self.table, 1)

        self.photo_panel = PhotoPanel()
        body.addWidget(self.photo_panel)
        layout.addLayout(body, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.btn_add = QPushButton("Добавить")
        self.btn_add.setObjectName("primaryBtn")
        self.btn_edit = QPushButton("Изменить")
        self.btn_delete = QPushButton("Удалить")
        self.btn_delete.setObjectName("dangerBtn")
        self.lbl_count = QLabel()
        self.lbl_count.setObjectName("pageSubtitle")
        bottom.addWidget(self.btn_add)
        bottom.addWidget(self.btn_edit)
        bottom.addWidget(self.btn_delete)
        bottom.addStretch()
        bottom.addWidget(self.lbl_count)
        layout.addLayout(bottom)

        editable = can(user, "edit")
        self.btn_add.setVisible(editable)
        self.btn_edit.setVisible(editable)
        self.btn_delete.setVisible(can(user, "delete"))
        if not editable:
            self.photo_panel.btn_upload.setVisible(False)
            self.photo_panel.btn_remove.setVisible(False)

        self.search_edit.textChanged.connect(self.load_data)
        self.status_combo.currentIndexChanged.connect(self.load_data)
        self.type_combo.currentIndexChanged.connect(self.load_data)
        self.district_combo.currentIndexChanged.connect(self.load_data)
        self.btn_refresh.clicked.connect(self.load_data)
        self.btn_export.clicked.connect(self.on_export)
        self.btn_add.clicked.connect(self.on_add)
        self.btn_edit.clicked.connect(self.on_edit)
        self.btn_delete.clicked.connect(self.on_delete)
        self.table.doubleClicked.connect(self.on_edit)
        self.table.itemSelectionChanged.connect(
            lambda: sync_photo(self.table, self.photo_panel))
        self.table.horizontalHeader().sectionClicked.connect(self.on_header_clicked)

        self.load_data()

    def on_header_clicked(self, col):
        if col == self.sort_col:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = col
            self.sort_reverse = False
        self.fill_table()

    def sort_key(self, r):
        col = self.sort_col
        if col == 0:
            return int(r["id"])
        if col == 1:
            return (r["name"] or "").lower()
        if col == 2:
            return (r["type_name"] or "").lower()
        if col == 3:
            return (r["district_name"] or "").lower()
        return (r["status_name"] or "").lower()

    def filtered_rows(self):
        rows = repo.search(self.search_edit.text(), self.status_combo.currentData())
        type_name = self.type_combo.currentData()
        district_name = self.district_combo.currentData()
        if type_name:
            rows = [r for r in rows if r["type_name"] == type_name]
        if district_name:
            rows = [r for r in rows if r["district_name"] == district_name]
        return rows

    def load_data(self):
        self.rows = self.filtered_rows()
        self.fill_table()

    def fill_table(self):
        rows = sorted(self.rows, key=self.sort_key, reverse=self.sort_reverse)
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = [r["id"], r["name"], r["type_name"],
                      r["district_name"] or "—", r["status_name"]]
            for j, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                if j == 4:
                    bg, fg = STATUS_COLORS.get(r["status_name"], ("#FFFFFF", "#1E2A26"))
                    item.setBackground(QColor(bg))
                    item.setForeground(QColor(fg))
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, item)
        self.table.blockSignals(False)

        arrow = "▼" if self.sort_reverse else "▲"
        self.table.horizontalHeader().setSortIndicatorShown(True)
        self.table.horizontalHeader().setSortIndicator(self.sort_col, Qt.AscendingOrder)

        self.lbl_count.setText(
            f"Найдено записей: {len(rows)} · сортировка: "
            f"{self.table.horizontalHeaderItem(self.sort_col).text()} {arrow}")
        if rows:
            self.table.selectRow(0)
            sync_photo(self.table, self.photo_panel)
        else:
            self.photo_panel.set_toponym(None)

    def current_id(self):
        return row_id(self.table)

    def on_add(self):
        dlg = ToponymForm(self.user, parent=self)
        if dlg.exec():
            self.load_data()

    def on_edit(self):
        if not can(self.user, "edit"):
            return
        tid = self.current_id()
        if tid is None:
            return
        dlg = ToponymForm(self.user, repo.get(tid), parent=self)
        if dlg.exec():
            self.load_data()

    def on_delete(self):
        tid = self.current_id()
        if tid is None:
            return
        if QMessageBox.question(self, "Удаление записи",
                                "Переместить запись в корзину?") != QMessageBox.Yes:
            return
        repo.soft_delete(tid, self.user.id)
        log_action(self.user.id, "DELETE", "toponym", tid)
        self.load_data()

    def on_export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт справочника", "toponyms.csv", "CSV (*.csv)")
        if not path:
            return
        rows = sorted(self.rows, key=self.sort_key, reverse=self.sort_reverse)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter=";")
            writer.writerow(["ID", "Наименование", "Тип", "Район", "Статус"])
            for r in rows:
                writer.writerow([r["id"], r["name"], r["type_name"],
                                 r["district_name"] or "", r["status_name"]])
        QMessageBox.information(self, "Экспорт",
                                f"Сохранено записей: {len(rows)}\n{path}")


class DashboardPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        grid = QGridLayout()
        grid.setSpacing(14)
        self.cards = {}
        specs = [
            ("total", "Всего топонимов"),
            ("work", "В работе"),
            ("done", "Завершено"),
            ("new", "Новых"),
            ("trash", "В корзине"),
            ("types", "Типов объектов"),
        ]
        for i, (key, caption) in enumerate(specs):
            card, value_label = self._make_card(caption)
            self.cards[key] = value_label
            grid.addWidget(card, i // 3, i % 3)
        layout.addLayout(grid)

        self.hint = QLabel()
        self.hint.setObjectName("pageSubtitle")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)

        self.btn_refresh = QPushButton("Обновить сводку")
        self.btn_refresh.clicked.connect(self.load_data)
        layout.addWidget(self.btn_refresh, 0, Qt.AlignLeft)
        layout.addStretch()

        self.load_data()

    def _make_card(self, caption):
        card = QFrame()
        card.setObjectName("statCard")
        v = QVBoxLayout(card)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(4)
        value = QLabel("0")
        value.setObjectName("statValue")
        cap = QLabel(caption)
        cap.setObjectName("statCaption")
        v.addWidget(value)
        v.addWidget(cap)
        return card, value

    def load_data(self):
        rows = repo.search("", None)
        by_status = {}
        types = set()
        for r in rows:
            by_status[r["status_name"]] = by_status.get(r["status_name"], 0) + 1
            if r["type_name"]:
                types.add(r["type_name"])
        self.cards["total"].setText(str(len(rows)))
        self.cards["work"].setText(str(by_status.get("В работе", 0)))
        self.cards["done"].setText(str(by_status.get("Завершён", 0)))
        self.cards["new"].setText(str(by_status.get("Новый", 0)))
        self.cards["trash"].setText(str(len(repo.deleted_list())))
        self.cards["types"].setText(str(len(types)))

        parts = [f"{name}: {count}" for name, count in sorted(by_status.items())]
        self.hint.setText("Распределение по статусам — " + "; ".join(parts)
                          if parts else "Записей пока нет")


class TrashPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.table = make_table(["ID", "Наименование", "Удалён"], stretch_column=1)
        self.table.setColumnWidth(0, 60)
        self.table.setColumnWidth(2, 170)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.btn_restore = QPushButton("Восстановить")
        self.btn_restore.setObjectName("primaryBtn")
        self.btn_refresh = QPushButton("Обновить")
        self.lbl_count = QLabel()
        self.lbl_count.setObjectName("pageSubtitle")
        bottom.addWidget(self.btn_restore)
        bottom.addWidget(self.btn_refresh)
        bottom.addStretch()
        bottom.addWidget(self.lbl_count)
        layout.addLayout(bottom)

        self.btn_restore.clicked.connect(self.on_restore)
        self.btn_refresh.clicked.connect(self.load_data)
        self.load_data()

    def load_data(self):
        rows = repo.deleted_list()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate([r["id"], r["name"], str(r["deleted_at"])]):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, item)
        self.lbl_count.setText(f"Записей в корзине: {len(rows)}")

    def on_restore(self):
        tid = row_id(self.table)
        if tid is None:
            return
        repo.restore(tid, self.user.id)
        log_action(self.user.id, "RESTORE", "toponym", tid)
        self.load_data()


class AuditPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.table = make_table(
            ["Дата", "Пользователь", "Действие", "Объект", "ID", "IP", "Детали"],
            stretch_column=6)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 110)
        self.table.setColumnWidth(3, 120)
        self.table.setColumnWidth(4, 55)
        self.table.setColumnWidth(5, 110)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.btn_refresh = QPushButton("Обновить")
        self.lbl_count = QLabel()
        self.lbl_count.setObjectName("pageSubtitle")
        bottom.addWidget(self.btn_refresh)
        bottom.addStretch()
        bottom.addWidget(self.lbl_count)
        layout.addLayout(bottom)

        self.btn_refresh.clicked.connect(self.load_data)
        self.load_data()

    def load_data(self):
        rows = user_service.list_audit()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = [str(r["created_at"]), r["login"] or "—", r["action"],
                      r["entity_name"], r["entity_id"] or "—",
                      r["ip_address"], r["details"] or ""]
            for j, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                if j == 4:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, item)
        self.lbl_count.setText(f"Записей в журнале: {len(rows)}")


class UsersPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.table = make_table(
            ["ID", "Логин", "ФИО", "Email", "Роли", "Статус", "Последний вход"],
            stretch_column=2)
        self.table.setColumnWidth(0, 55)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(3, 165)
        self.table.setColumnWidth(4, 130)
        self.table.setColumnWidth(5, 110)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.btn_block = QPushButton("Заблокировать / разблокировать")
        self.btn_role = QPushButton("Сменить роль")
        self.btn_refresh = QPushButton("Обновить")
        self.lbl_count = QLabel()
        self.lbl_count.setObjectName("pageSubtitle")
        bottom.addWidget(self.btn_block)
        bottom.addWidget(self.btn_role)
        bottom.addWidget(self.btn_refresh)
        bottom.addStretch()
        bottom.addWidget(self.lbl_count)
        layout.addLayout(bottom)

        self.btn_block.clicked.connect(self.on_block)
        self.btn_role.clicked.connect(self.on_role)
        self.btn_refresh.clicked.connect(self.load_data)
        self.load_data()

    def load_data(self):
        rows = user_service.list_users()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = [r["id"], r["login"], r["full_name"], r["email"],
                      r["roles"] or "—",
                      "Заблокирован" if r["is_blocked"] else "Активен",
                      str(r["last_login_at"] or "—")]
            for j, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                if j == 5:
                    item.setTextAlignment(Qt.AlignCenter)
                    if r["is_blocked"]:
                        item.setBackground(QColor("#FBEDEA"))
                        item.setForeground(QColor("#A63A2E"))
                    else:
                        item.setBackground(QColor("#DCEAE3"))
                        item.setForeground(QColor("#1F6F5C"))
                self.table.setItem(i, j, item)
        self.lbl_count.setText(f"Пользователей: {len(rows)}")

    def on_block(self):
        uid = row_id(self.table)
        if uid is None:
            return
        if uid == self.user.id:
            QMessageBox.information(self, "Блокировка", "Нельзя заблокировать самого себя")
            return
        blocked = self.table.item(self.table.currentRow(), 5).text() == "Заблокирован"
        user_service.set_blocked(uid, not blocked, self.user.id)
        self.load_data()

    def on_role(self):
        uid = row_id(self.table)
        if uid is None:
            return
        roles = user_service.list_roles()
        names = [r["name"] for r in roles]
        name, ok = QInputDialog.getItem(self, "Смена роли", "Роль пользователя:",
                                        names, 0, False)
        if not ok:
            return
        code = next(r["code"] for r in roles if r["name"] == name)
        user_service.set_role(uid, code, self.user.id)
        self.load_data()


class NotificationsPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.table = make_table(
            ["ID", "Тип", "Сообщение", "Прочитано", "Дата"], stretch_column=2)
        self.table.setColumnWidth(0, 55)
        self.table.setColumnWidth(1, 130)
        self.table.setColumnWidth(3, 105)
        self.table.setColumnWidth(4, 160)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.btn_read = QPushButton("Отметить прочитанным")
        self.btn_refresh = QPushButton("Обновить")
        self.lbl_count = QLabel()
        self.lbl_count.setObjectName("pageSubtitle")
        bottom.addWidget(self.btn_read)
        bottom.addWidget(self.btn_refresh)
        bottom.addStretch()
        bottom.addWidget(self.lbl_count)
        layout.addLayout(bottom)

        self.btn_read.clicked.connect(self.on_read)
        self.btn_refresh.clicked.connect(self.load_data)
        self.load_data()

    def load_data(self):
        rows = user_service.list_notifications(self.user.id)
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            kind = NOTIFY_TYPES.get(r["notification_type"], r["notification_type"])
            values = [r["id"], kind, r["message"],
                      "да" if r["is_read"] else "нет", str(r["created_at"])]
            for j, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                if j == 3:
                    item.setTextAlignment(Qt.AlignCenter)
                    if r["is_read"]:
                        item.setForeground(QColor("#6B7A75"))
                self.table.setItem(i, j, item)
        self.lbl_count.setText(f"Уведомлений: {len(rows)}")

    def on_read(self):
        nid = row_id(self.table)
        if nid is None:
            return
        user_service.mark_read(nid, self.user.id)
        self.load_data()