from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QComboBox,
                               QPushButton, QLabel, QTableWidget, QTableWidgetItem,
                               QMessageBox, QHeaderView)

import db
import repositories.toponym_repository as repo
from services.api_service import search_wikidata, cache_stats, cache_clear
from services.audit_service import log_action
from services.permissions import can


class ApiPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        self.results = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.combo = QComboBox()
        self.combo.setMinimumWidth(230)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Запрос к Wikidata, например: Сыктывкар")
        self.btn_search = QPushButton("Найти")
        self.btn_search.setObjectName("primaryBtn")
        top.addWidget(QLabel("Топоним:"))
        top.addWidget(self.combo)
        top.addWidget(self.edit, 1)
        top.addWidget(self.btn_search)
        layout.addLayout(top)

        self.status = QLabel("")
        self.status.setObjectName("pageSubtitle")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Код Wikidata", "Название", "Описание из Wikidata"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 120)
        self.table.setColumnWidth(1, 180)
        layout.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.btn_apply = QPushButton("Записать описание в карточку")
        self.btn_clear_expired = QPushButton("Удалить устаревший кеш")
        self.btn_clear = QPushButton("Очистить кеш")
        self.lbl_cache = QLabel("")
        self.lbl_cache.setObjectName("pageSubtitle")
        bottom.addWidget(self.btn_apply)
        bottom.addWidget(self.btn_clear_expired)
        bottom.addWidget(self.btn_clear)
        bottom.addStretch()
        bottom.addWidget(self.lbl_cache)
        layout.addLayout(bottom)

        self.btn_apply.setVisible(can(user, "edit"))

        self.combo.currentIndexChanged.connect(self.on_toponym_changed)
        self.btn_search.clicked.connect(self.on_search)
        self.btn_apply.clicked.connect(self.on_apply)
        self.btn_clear_expired.clicked.connect(lambda: self.clear_cache(True))
        self.btn_clear.clicked.connect(lambda: self.clear_cache(False))

        self.load_toponyms()
        self.refresh_cache()

    def load_toponyms(self):
        self.combo.blockSignals(True)
        self.combo.clear()
        try:
            rows = repo.search("", None)
        except Exception:
            rows = []
        for r in rows:
            self.combo.addItem(r["name"], r["id"])
        self.combo.blockSignals(False)
        if self.combo.count():
            self.edit.setText(self.combo.currentText())

    def on_toponym_changed(self):
        if self.combo.currentText():
            self.edit.setText(self.combo.currentText())

    def on_search(self):
        query = self.edit.text().strip()
        if not query:
            QMessageBox.information(self, "Внешние данные", "Введите запрос")
            return
        try:
            payload, note, from_cache = search_wikidata(query)
        except Exception as exc:
            self.status.setText(
                f"<b style='color:#A63A2E'>API недоступно</b> — показан кеш, если он есть. "
                f"Ошибка: {exc}")
            return

        self.results = payload.get("results", [])
        self.table.setRowCount(len(self.results))
        for i, item in enumerate(self.results):
            self.table.setItem(i, 0, QTableWidgetItem(item["id"]))
            self.table.setItem(i, 1, QTableWidgetItem(item["label"]))
            self.table.setItem(i, 2, QTableWidgetItem(item["description"]))
        if self.results:
            self.table.selectRow(0)

        source = "кеш" if from_cache else "внешний API (GET)"
        self.status.setText(
            f"Запрос «{query}»: найдено {len(self.results)} · источник: {source} · {note}")
        self.refresh_cache()

    def on_apply(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Внешние данные", "Выберите строку результата")
            return
        tid = self.combo.currentData()
        if not tid:
            QMessageBox.information(self, "Внешние данные", "Выберите топоним в списке слева")
            return
        description = self.table.item(row, 2).text().strip()
        if not description:
            QMessageBox.information(self, "Внешние данные", "У выбранного объекта нет описания")
            return

        rec = repo.get(tid)
        current = (rec.get("meaning") or "").strip() if rec else ""
        if description in current:
            QMessageBox.information(self, "Внешние данные", "Это описание уже записано")
            return
        new_value = (current + " " + description).strip() if current else description
        db.execute("UPDATE toponym SET meaning = %s WHERE id = %s", (new_value, tid))
        try:
            log_action(self.user.id, "UPDATE", "toponym", tid)
        except Exception:
            pass
        QMessageBox.information(self, "Внешние данные", "Описание записано в карточку")

    def clear_cache(self, only_expired):
        cache_clear(only_expired)
        self.refresh_cache()

    def refresh_cache(self):
        stats = cache_stats()
        self.lbl_cache.setText(
            f"Записей в кеше: {stats['total']} · устаревших: {stats['expired']} · "
            f"TTL 7 дней")