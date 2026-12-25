import csv

import db

FIELD_ALIASES = {
    "наименование": ("наименование", "название", "name", "топоним"),
    "тип": ("тип", "тип топонима", "type"),
    "район": ("район", "муниципальный район", "district"),
    "статус": ("статус", "status"),
    "значение": ("значение", "описание", "meaning"),
    "этимология": ("этимология", "etymology"),
}

REQUIRED = ("наименование", "тип")


def _norm(text):
    return (text or "").strip().strip('"').lower()


def detect_encoding(path):
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            with open(path, "r", encoding=enc) as f:
                f.read(4096)
            return enc
        except UnicodeDecodeError:
            continue
    return "cp1251"


def detect_delimiter(path, encoding):
    with open(path, "r", encoding=encoding, newline="") as f:
        sample = f.read(4096)
    try:
        return csv.Sniffer().sniff(sample, delimiters=";,\t").delimiter
    except csv.Error:
        return ";" if sample.count(";") >= sample.count(",") else ","


def read_csv(path):
    encoding = detect_encoding(path)
    delimiter = detect_delimiter(path, encoding)
    with open(path, "r", encoding=encoding, newline="") as f:
        data = [r for r in csv.reader(f, delimiter=delimiter)
                if any((c or "").strip() for c in r)]
    if not data:
        return {"headers": [], "rows": [], "encoding": encoding, "delimiter": delimiter}
    return {"headers": [h.strip() for h in data[0]],
            "rows": data[1:], "encoding": encoding, "delimiter": delimiter}


def map_columns(headers):
    mapping = {}
    normalized = [_norm(h) for h in headers]
    for field, aliases in FIELD_ALIASES.items():
        for i, h in enumerate(normalized):
            if h in aliases:
                mapping[field] = i
                break
    return mapping


def _get_or_create(table, name):
    row = db.fetch_one(f"SELECT id FROM {table} WHERE name = %s", (name,))
    if row:
        return row["id"], False
    db.execute(f"INSERT INTO {table} (name) VALUES (%s)", (name,))
    row = db.fetch_one(f"SELECT id FROM {table} WHERE name = %s", (name,))
    return (row["id"] if row else None), True


def import_rows(rows, mapping, user_id=None):
    report = {"created": 0, "skipped": 0, "errors": [], "dict_created": []}

    for number, row in enumerate(rows, start=2):
        def cell(field):
            i = mapping.get(field)
            if i is None or i >= len(row):
                return ""
            return (row[i] or "").strip()

        name = cell("наименование")
        type_name = cell("тип")

        if not name:
            report["errors"].append(f"Строка {number}: пустое наименование")
            continue
        if not type_name:
            report["errors"].append(f"Строка {number}: не указан тип")
            continue
        if db.fetch_one(
                "SELECT id FROM toponym WHERE name = %s AND deleted_at IS NULL", (name,)):
            report["skipped"] += 1
            continue

        try:
            type_id, created = _get_or_create("toponym_type", type_name)
            if created:
                report["dict_created"].append(f"тип «{type_name}»")

            district_id = None
            district_name = cell("район")
            if district_name:
                district_id, created = _get_or_create("district", district_name)
                if created:
                    report["dict_created"].append(f"район «{district_name}»")

            status_name = cell("статус") or "Новый"
            status_id, created = _get_or_create("status", status_name)
            if created:
                report["dict_created"].append(f"статус «{status_name}»")

            db.execute(
                """INSERT INTO toponym (name, toponym_type_id, district_id, status_id,
                                        meaning, etymology, created_by)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (name, type_id, district_id, status_id,
                 cell("значение") or None, cell("этимология") or None, user_id))
            report["created"] += 1
        except Exception as exc:
            report["errors"].append(f"Строка {number} ({name}): {exc}")

    return report