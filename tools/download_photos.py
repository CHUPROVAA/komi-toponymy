import sys
import time
from pathlib import Path

import requests

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from db import fetch_all

PHOTOS = BASE / "photos"
PHOTOS.mkdir(exist_ok=True)

API = "https://commons.wikimedia.org/w/api.php"
HEAD = {"User-Agent": "KomiToponymyCoursework/1.0 (student project)"}

# уточняющие запросы: как искать объект на Викискладе
HINTS = {
    "Сыктывкар": "Syktyvkar city",
    "Ухта": "Ukhta city Komi",
    "Печора": "Pechora river",
    "Маньпупунёр": "Manpupuner rock formations",
    "Ыб": "Syktyvdinsky district village",
}


def search_image(query):
    params = {
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrsearch": "filetype:bitmap " + query,
        "gsrnamespace": 6, "gsrlimit": 1,
        "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 900,
    }
    r = requests.get(API, params=params, headers=HEAD, timeout=30)
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", [])
    if not pages:
        return None
    info = pages[0]["imageinfo"][0]
    return info.get("thumburl") or info.get("url")


def download(url, path):
    r = requests.get(url, headers=HEAD, timeout=60)
    r.raise_for_status()
    path.write_bytes(r.content)


def placeholder(name, path):
    from PySide6.QtCore import Qt, QRect
    from PySide6.QtGui import QImage, QPainter, QColor, QFont, QLinearGradient, QBrush

    w, h = 900, 600
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    grad = QLinearGradient(0, 0, 0, h)
    grad.setColorAt(0, QColor("#1F6F5C"))
    grad.setColorAt(1, QColor("#0F3A30"))
    p.fillRect(0, 0, w, h, QBrush(grad))

    p.setPen(QColor("#E3EDE8"))
    p.setFont(QFont("Segoe UI", 46, QFont.Bold))
    p.drawText(QRect(0, 150, w, 160), Qt.AlignCenter, name)

    p.setPen(QColor("#9FC4B7"))
    p.setFont(QFont("Segoe UI", 22))
    p.drawText(QRect(0, 320, w, 80), Qt.AlignCenter, "Республика Коми")
    p.end()

    img.save(str(path), "JPG", 90)


def main():
    rows = fetch_all("SELECT id, name FROM toponym ORDER BY id")
    print("Топонимов в базе:", len(rows))
    for r in rows:
        name = r["name"]
        path = PHOTOS / (str(r["id"]) + ".jpg")
        if path.exists() and path.stat().st_size > 20000:
            print("уже есть:", name)
            continue

        url = None
        query = HINTS.get(name, name)
        try:
            url = search_image(query)
        except Exception as exc:
            print("поиск не удался:", name, exc)

        ok = False
        if url:
            try:
                download(url, path)
                ok = True
            except Exception as exc:
                print("загрузка не удалась:", name, exc)

        if ok:
            print("фото:", name)
        else:
            placeholder(name, path)
            print("заглушка:", name)
        time.sleep(0.5)

    print("Готово. Файлов в photos:", len(list(PHOTOS.glob('*.jpg'))))


if __name__ == "__main__":
    main()