import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from db import fetch_all

PHOTOS = BASE / "photos"
PHOTOS.mkdir(exist_ok=True)

HEAD = {"User-Agent": "KomiToponymyCoursework/1.0 (student project; contact: student@example.ru)"}

# варианты названий статей Википедии и поисковых запросов для каждого топонима
CANDIDATES = {
    "Сыктывкар": ["Сыктывкар", "Syktyvkar"],
    "Ухта": ["Ухта", "Ukhta"],
    "Печора": ["Печора (город)", "Печора", "Pechora"],
    "Маньпупунёр": ["Маньпупунёр", "Manpupuner"],
    "Ыб": ["Ыб (Коми)", "Ыб", "Yb Komi"],
}

COMMONS_QUERIES = {
    "Сыктывкар": ["Syktyvkar", "Syktyvkar city view"],
    "Ухта": ["Ukhta", "Ukhta Komi Republic"],
    "Печора": ["Pechora river", "Pechora Komi town"],
    "Маньпупунёр": ["Manpupuner", "Manpupuner rock formations"],
    "Ыб": ["Yb Syktyvdinsky", "Syktyvdinsky district village Komi"],
}


def fetch(url, timeout=40):
    req = urllib.request.Request(url, headers=HEAD)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def wiki_page_image(title, lang="ru"):
    params = {
        "action": "query", "format": "json", "formatversion": 2,
        "titles": title, "redirects": 1,
        "prop": "pageimages", "piprop": "thumbnail|original",
        "pithumbsize": 1200,
    }
    url = f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    data = json.loads(fetch(url).decode("utf-8"))
    pages = data.get("query", {}).get("pages", [])
    if not pages or pages[0].get("missing"):
        return None
    thumb = pages[0].get("thumbnail", {}).get("source")
    orig = pages[0].get("original", {}).get("source")
    return thumb or orig


def commons_search(query):
    params = {
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrsearch": "filetype:bitmap " + query,
        "gsrnamespace": 6, "gsrlimit": 1,
        "prop": "imageinfo", "iiprop": "url|size", "iiurlwidth": 1200,
    }
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    data = json.loads(fetch(url).decode("utf-8"))
    pages = data.get("query", {}).get("pages", [])
    if not pages:
        return None
    info = pages[0]["imageinfo"][0]
    return info.get("thumburl") or info.get("url")


def looks_like_image(data):
    return len(data) > 20000 and (
        data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"
        or data[:4] == b"RIFF")


def draw_card(path, name, kind, district):
    from PySide6.QtCore import Qt, QRect
    from PySide6.QtGui import (QGuiApplication, QImage, QPainter, QColor,
                               QFont, QLinearGradient, QBrush)

    QGuiApplication.instance() or QGuiApplication(sys.argv)
    w, h = 1000, 660
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    grad = QLinearGradient(0, 0, 0, h)
    grad.setColorAt(0, QColor("#2E8B6F"))
    grad.setColorAt(1, QColor("#14493C"))
    p.fillRect(0, 0, w, h, QBrush(grad))
    p.setPen(QColor("#FFFFFF"))
    p.setFont(QFont("Segoe UI", 56, QFont.Bold))
    p.drawText(QRect(40, 190, w - 80, 140), Qt.AlignCenter, name)
    p.setPen(QColor("#CFE3DA"))
    p.setFont(QFont("Segoe UI", 24))
    sub = " · ".join(x for x in (kind, district) if x)
    p.drawText(QRect(40, 340, w - 80, 60), Qt.AlignCenter, sub)
    p.setPen(QColor("#9FC4B7"))
    p.setFont(QFont("Segoe UI", 20))
    p.drawText(QRect(40, h - 90, w - 80, 40), Qt.AlignCenter,
               "Республика Коми · справочник топонимов")
    p.end()
    img.save(str(path), "JPG", 92)


def try_download(url, path):
    try:
        data = fetch(url, timeout=60)
    except Exception as exc:
        print("    сеть:", exc)
        return False
    if not looks_like_image(data):
        print("    файл не похож на изображение, пропуск")
        return False
    path.write_bytes(data)
    return True


def main():
    rows = fetch_all(
        """SELECT t.id, t.name,
                  (SELECT name FROM toponym_type tt WHERE tt.id = t.toponym_type_id) AS kind,
                  (SELECT name FROM district d WHERE d.id = t.district_id) AS district
           FROM toponym t
           ORDER BY t.id"""
    )
    print("Топонимов в базе:", len(rows))

    for r in rows:
        name = r["name"]
        path = PHOTOS / (str(r["id"]) + ".jpg")

        # если файл уже настоящая фотография — не трогаем
        if path.exists() and path.stat().st_size > 20000:
            print("уже есть:", name)
            continue

        print("ищу:", name)
        ok = False

        for title in CANDIDATES.get(name, [name]):
            for lang in ("ru", "en"):
                try:
                    url = wiki_page_image(title, lang)
                except Exception as exc:
                    print("    вики:", exc)
                    url = None
                if url:
                    print("    статья:", lang, title)
                    if try_download(url, path):
                        ok = True
                        break
            if ok:
                break

        if not ok:
            for query in COMMONS_QUERIES.get(name, [name]):
                try:
                    url = commons_search(query)
                except Exception as exc:
                    print("    склад:", exc)
                    url = None
                if url:
                    print("    склад:", query)
                    if try_download(url, path):
                        ok = True
                        break

        if ok:
            print("  ФОТО:", name)
        else:
            draw_card(path, name, r["kind"], r["district"])
            print("  карточка:", name)
        time.sleep(0.4)

    print("Файлов в photos:", len(list(PHOTOS.glob("*.jpg"))))


if __name__ == "__main__":
    main()