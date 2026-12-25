from pathlib import Path

from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QPixmap, QPainter, QColor, QFont, QLinearGradient, QBrush
from PySide6.QtWidgets import (QFrame, QVBoxLayout, QLabel, QPushButton,
                               QFileDialog, QMessageBox, QTableWidget)

PHOTOS_DIR = Path(__file__).resolve().parent.parent / "photos"
PHOTOS_DIR.mkdir(exist_ok=True)

IMAGE_W, IMAGE_H = 250, 190


def photo_path(toponym_id):
    return PHOTOS_DIR / f"{toponym_id}.jpg"


def placeholder_pixmap(name):
    img = QPixmap(IMAGE_W, IMAGE_H)
    img.fill(QColor("#EFF3F0"))
    p = QPainter(img)
    grad = QLinearGradient(0, 0, 0, IMAGE_H)
    grad.setColorAt(0, QColor("#2E8B6F"))
    grad.setColorAt(1, QColor("#14493C"))
    p.fillRect(0, 0, IMAGE_W, IMAGE_H, QBrush(grad))
    p.setPen(QColor("#E3EDE8"))
    p.setFont(QFont("Segoe UI", 13, QFont.Bold))
    p.drawText(QRect(10, 18, IMAGE_W - 20, IMAGE_H - 58),
               Qt.AlignCenter | Qt.TextWordWrap, name)
    p.setPen(QColor("#9FC4B7"))
    p.setFont(QFont("Segoe UI", 9))
    p.drawText(QRect(0, IMAGE_H - 32, IMAGE_W, 24), Qt.AlignCenter, "Республика Коми")
    p.end()
    return img


def sync_photo(table, panel):
    row = table.currentRow()
    if row < 0 or table.item(row, 0) is None:
        panel.set_toponym(None)
        return

    def cell(col):
        item = table.item(row, col)
        return item.text() if item else ""

    tid = int(table.item(row, 0).text())
    meta = " · ".join(x for x in (cell(2), cell(3), cell(4)) if x and x != "—")

    description, etymology = "", ""
    try:
        import repositories.toponym_repository as repo
        rec = repo.get(tid)
        if rec:
            description = rec.get("meaning") or rec.get("description") or ""
            etymology = rec.get("etymology") or ""
    except Exception:
        pass

    panel.set_toponym(tid, cell(1), meta, description, etymology)


class PhotoPanel(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("photoCard")
        self.setFixedWidth(300)
        self.toponym_id = None
        self.toponym_name = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        self.title = QLabel("Фотография объекта")
        self.title.setObjectName("pageSubtitle")
        self.title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title)

        self.image = QLabel()
        self.image.setFixedSize(IMAGE_W, IMAGE_H)
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setStyleSheet("border-radius: 10px; background-color: #EFF3F0;")
        layout.addWidget(self.image, 0, Qt.AlignCenter)

        self.name_label = QLabel("")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setWordWrap(True)
        self.name_label.setStyleSheet(
            "font-size: 12pt; font-weight: 600; color: #14493C; background: transparent;")
        layout.addWidget(self.name_label)

        self.meta_label = QLabel("")
        self.meta_label.setAlignment(Qt.AlignCenter)
        self.meta_label.setWordWrap(True)
        self.meta_label.setObjectName("pageSubtitle")
        layout.addWidget(self.meta_label)

        self.desc_label = QLabel("")
        self.desc_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.desc_label.setWordWrap(True)
        self.desc_label.setStyleSheet(
            "font-size: 9.5pt; color: #1E2A26; background: transparent;")
        layout.addWidget(self.desc_label, 1)

        self.etym_label = QLabel("")
        self.etym_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.etym_label.setWordWrap(True)
        self.etym_label.setStyleSheet(
            "font-size: 9pt; color: #6B7A75; background: transparent;")
        layout.addWidget(self.etym_label)

        self.btn_upload = QPushButton("Загрузить фото")
        self.btn_upload.setObjectName("primaryBtn")
        self.btn_upload.clicked.connect(self.upload)
        self.btn_remove = QPushButton("Удалить фото")
        self.btn_remove.clicked.connect(self.remove)
        layout.addWidget(self.btn_upload)
        layout.addWidget(self.btn_remove)

        self.set_toponym(None)

    def set_toponym(self, toponym_id, name="", meta="", description="", etymology=""):
        self.toponym_id = toponym_id
        self.toponym_name = name
        enabled = toponym_id is not None
        self.btn_upload.setEnabled(enabled)
        self.btn_remove.setEnabled(enabled and photo_path(toponym_id).exists())

        if toponym_id is None:
            self.image.setPixmap(QPixmap())
            self.name_label.setText("Запись не выбрана")
            self.meta_label.setText("Выберите строку в таблице")
            self.desc_label.setText("")
            self.etym_label.setText("")
            return

        self.name_label.setText(name)
        self.meta_label.setText(meta)
        self.desc_label.setText(description or "Описание не заполнено")
        self.etym_label.setText(f"Этимология: {etymology}" if etymology else "")

        path = photo_path(toponym_id)
        if path.exists():
            pix = QPixmap(str(path))
            if not pix.isNull():
                self.image.setPixmap(pix.scaled(
                    IMAGE_W, IMAGE_H, Qt.KeepAspectRatioByExpanding,
                    Qt.SmoothTransformation))
                return
        self.image.setPixmap(placeholder_pixmap(name))

    def upload(self):
        if self.toponym_id is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбор изображения", "",
            "Изображения (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            return
        pix = QPixmap(path)
        if pix.isNull():
            QMessageBox.warning(self, "Загрузка фото", "Не удалось прочитать файл")
            return
        pix.save(str(photo_path(self.toponym_id)), "JPG", 92)
        self.set_toponym(self.toponym_id, self.toponym_name,
                         self.meta_label.text(), self.desc_label.text(),
                         self.etym_label.text().replace("Этимология: ", ""))

    def remove(self):
        if self.toponym_id is None:
            return
        path = photo_path(self.toponym_id)
        if path.exists():
            path.unlink()
        self.set_toponym(self.toponym_id, self.toponym_name,
                         self.meta_label.text(), self.desc_label.text(),
                         self.etym_label.text().replace("Этимология: ", ""))