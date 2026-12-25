from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QComboBox,
                               QLineEdit, QPlainTextEdit, QMessageBox, QDoubleSpinBox)

import repositories.toponym_repository as repo
from services.audit_service import log_action


class ToponymForm(QDialog):
    def __init__(self, user, toponym=None, parent=None):
        super().__init__(parent)
        self.user = user
        self.toponym = toponym
        self.setWindowTitle("Карточка топонима" if toponym else "Новый топоним")
        self.setMinimumWidth(520)

        self.dicts = repo.dictionaries()
        self.name_edit = QLineEdit()
        self.type_combo = QComboBox()
        self.district_combo = QComboBox()
        self.language_combo = QComboBox()
        self.status_combo = QComboBox()
        self.meaning_edit = QPlainTextEdit()
        self.etymology_edit = QPlainTextEdit()
        self.lat_spin = QDoubleSpinBox()
        self.lon_spin = QDoubleSpinBox()

        for d in self.dicts["types"]:
            self.type_combo.addItem(d["name"], d["id"])
        self.district_combo.addItem("— не указан —", None)
        for d in self.dicts["districts"]:
            self.district_combo.addItem(d["name"], d["id"])
        self.language_combo.addItem("— не указан —", None)
        for d in self.dicts["languages"]:
            self.language_combo.addItem(d["name"], d["id"])
        for d in self.dicts["statuses"]:
            self.status_combo.addItem(d["name"], d["id"])

        self.lat_spin.setRange(-90, 90)
        self.lat_spin.setDecimals(6)
        self.lon_spin.setRange(-180, 180)
        self.lon_spin.setDecimals(6)

        form = QFormLayout(self)
        form.addRow("Наименование*", self.name_edit)
        form.addRow("Тип*", self.type_combo)
        form.addRow("Район", self.district_combo)
        form.addRow("Язык происхождения", self.language_combo)
        form.addRow("Статус*", self.status_combo)
        form.addRow("Значение", self.meaning_edit)
        form.addRow("Этимология", self.etymology_edit)
        form.addRow("Широта", self.lat_spin)
        form.addRow("Долгота", self.lon_spin)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.Save).setObjectName("primaryBtn")
        buttons.button(QDialogButtonBox.Cancel).setText("Отмена")
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        if toponym:
            self.fill(toponym)

    def fill(self, t):
        self.name_edit.setText(t["name"])
        for combo, key in ((self.type_combo, "toponym_type_id"),
                           (self.district_combo, "district_id"),
                           (self.language_combo, "language_id"),
                           (self.status_combo, "status_id")):
            idx = combo.findData(t[key])
            if idx >= 0:
                combo.setCurrentIndex(idx)
        self.meaning_edit.setPlainText(t["meaning"] or "")
        self.etymology_edit.setPlainText(t["etymology"] or "")
        self.lat_spin.setValue(float(t["latitude"] or 0))
        self.lon_spin.setValue(float(t["longitude"] or 0))

    def save(self):
        name = self.name_edit.text().strip()
        if len(name) < 2:
            QMessageBox.warning(self, "Проверка данных",
                                "Наименование должно содержать не менее 2 символов")
            return
        data = {
            "name": name,
            "toponym_type_id": self.type_combo.currentData(),
            "district_id": self.district_combo.currentData(),
            "language_id": self.language_combo.currentData(),
            "status_id": self.status_combo.currentData(),
            "meaning": self.meaning_edit.toPlainText().strip() or None,
            "etymology": self.etymology_edit.toPlainText().strip() or None,
            "latitude": self.lat_spin.value() or None,
            "longitude": self.lon_spin.value() or None,
        }
        try:
            if self.toponym:
                repo.update(self.toponym["id"], data, self.user.id)
                log_action(self.user.id, "UPDATE", "toponym", self.toponym["id"], {"name": name})
            else:
                new_id = repo.create(data, self.user.id)
                log_action(self.user.id, "CREATE", "toponym", new_id, {"name": name})
        except Exception as exc:
            QMessageBox.critical(self, "Ошибка сохранения", str(exc))
            return
        self.accept()