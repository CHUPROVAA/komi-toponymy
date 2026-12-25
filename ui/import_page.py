from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                               QFileDialog, QTableWidget, QTableWidgetItem, QMessageBox,
                               QPlainTextEdit, QFrame, QHeaderView)

from services.audit_service import log_action
from services.import_service import (read_csv, map_columns, import_rows, REQUIRED)


class ImportPage(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        self.data = None
        self.mapping = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.btn_file = QPushButton("Выбрать файл CSV")
        self.btn_file.setObjectName("primaryBtn")
        self.btn_import = QPushButton("Импортировать")
        self.btn_import.setEnabled(False)
        self.lbl_info = QLabel("Файл не выбран")
        self.lbl_info.setObjectName("pageSubtitle")
        top.addWidget(self.btn_file)
        top.addWidget(self.btn_import)
        top.addWidget(self.lbl_info, 1)
        layout.addLayout(top)

        self.lbl_map = QLabel("")
        self.lbl_map.setWordWrap(True)
        layout.addWidget(self.lbl_map)

        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 2)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Здесь появится отчёт об импорте")
        layout.addWidget(self.log, 1)

        self.btn_file.clicked.connect(self.on_file)
        self.btn_import.clicked.connect(self.on_import)

    def on_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбор файла CSV", "", "CSV (*.csv);;Все файлы (*.*)")
        if not path:
            return
        try:
            self.data = read_csv(path)
        except Exception as exc:
            QMessageBox.warning(self, "Импорт", f"Не удалось прочитать файл:\n{exc}")
            return

        self.mapping = map_columns(self.data["headers"])
        self.lbl_info.setText(
            f"Файл: {path.split('/')[-1].split(chr(92))[-1]} · "
            f"кодировка {self.data['encoding']} · разделитель «{self.data['delimiter']}» · "
            f"строк {len(self.data['rows'])}")

        missing = [f for f in REQUIRED if f not in self.mapping]
        found = ", ".join(sorted(self.mapping.keys())) or "ничего"
        if missing:
            self.lbl_map.setText(
                f"<b style='color:#A63A2E'>Не найдены обязательные колонки: "
                f"{', '.join(missing)}</b>. Распознано: {found}")
            self.btn_import.setEnabled(False)
        else:
            self.lbl_map.setText(f"Распознанные колонки: {found}")
            self.btn_import.setEnabled(bool(self.data["rows"]))

        self.fill_preview()

    def fill_preview(self):
        headers = self.data["headers"]
        rows = self.data["rows"][:10]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j in range(len(headers)):
                value = row[j] if j < len(row) else ""
                self.table.setItem(i, j, QTableWidgetItem(str(value)))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

    def on_import(self):
        if not self.data:
            return
        if QMessageBox.question(
                self, "Импорт данных",
                f"Загрузить {len(self.data['rows'])} строк из файла?") != QMessageBox.Yes:
            return

        report = import_rows(self.data["rows"], self.mapping, self.user.id)
        lines = [f"Добавлено записей: {report['created']}",
                 f"Пропущено (уже есть): {report['skipped']}",
                 f"Ошибок: {len(report['errors'])}"]
        if report["dict_created"]:
            lines.append("Созданы значения справочников: " +
                         ", ".join(report["dict_created"]))
        lines.extend(report["errors"])

        self.log.setPlainText("\n".join(lines))
        try:
            log_action(self.user.id, "IMPORT", "toponym", None)
        except Exception:
            pass
        QMessageBox.information(
            self, "Импорт завершён",
            f"Добавлено: {report['created']}, пропущено: {report['skipped']}, "
            f"ошибок: {len(report['errors'])}")
