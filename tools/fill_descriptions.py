import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import fetch_all, execute

DATA = {
    "Сыктывкар": (
        "Столица Республики Коми, крупнейший город региона. Расположен на реке "
        "Сысоле при впадении её в Вычегду. Основан в 1586 году как Усть-Сысольский "
        "погост, статус города получил в 1780 году, современное название носит "
        "с 1930 года.",
        "Из коми Сыктыв («Сысола») + кар («город») — «город на Сысоле». Прежнее "
        "название Усть-Сысольск образовано от гидронима Сысола и слова «устье».",
    ),
    "Ухта": (
        "Город в Республике Коми на реке Ухте. Основан в 1929 году как посёлок "
        "нефтяников, статус города получил в 1943 году. Один из центров "
        "нефтегазодобычи на Европейском Севере России.",
        "Происходит от гидронима Ухта — названия реки, на которой стоит город. "
        "В коми языке «ух» — «корова», поэтому гидроним иногда переводят как "
        "«коровья река».",
    ),
    "Печора": (
        "Город в Республике Коми, порт на реке Печоре. Возник в 1940-е годы как "
        "посёлок при железнодорожной станции, статус города получил в 1949 году. "
        "Крупный транспортный узел Северной железной дороги.",
        "От гидронима Печора: в древнерусских источниках река упоминается как "
        "Печера с XI века. Происхождение названия связывают с ненецким или "
        "коми языками, единой версии нет.",
    ),
    "Маньпупунёр": (
        "Геологический памятник на плато Маньпупунёр в Троицко-Печорском районе "
        "Республики Коми, у границы с Пермским краем. Семь каменных останцев "
        "высотой от 30 до 42 метров — результат выветривания горных пород. "
        "Одно из семи чудес России.",
        "С мансийского Мань-пупу-нёр — «малая гора идолов»: мань — «малый», "
        "пупу — «идол», нёр — «гора».",
    ),
    "Ыб": (
        "Село в Сыктывдинском районе Республики Коми на реке Сысоле, неподалёку "
        "от Сыктывкара. Старинное коми село; здесь создан финно-угорский "
        "этнокультурный парк.",
        "От коми ыб — «возвышенное место, холм»: село расположено на "
        "возвышенности над поймой Сысолы.",
    ),
    "Емва": (
        "Город в Республике Коми, административный центр Княжпогостского района, "
        "на реке Вымь. Возник в 1930-е годы как посёлок при железнодорожной "
        "станции; с 1985 года — город.",
        "От коми гидронима Емва (река Вымь), где ва — «вода, река».",
    ),
}

PREFIXES = {
    "meaning": ("mean", "znach", "знач", "value", "смысл"),
    "etymology": ("etym", "этим"),
    "description": ("desc", "опис"),
    "source": ("sourc", "источн"),
}


def find_column(cols, keys):
    for c in cols:
        low = c.lower()
        if any(k in low for k in keys):
            return c
    return None


def main():
    cols = [list(r.values())[0] for r in fetch_all(
        "SELECT COLUMN_NAME FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name = 'toponym'")]
    print("Столбцы toponym:", ", ".join(cols))

    mapping = {key: find_column(cols, pref) for key, pref in PREFIXES.items()}
    print("Найдено:", {k: v for k, v in mapping.items() if v})

    if not mapping["meaning"] and not mapping["etymology"]:
        print("НЕ НАЙДЕНЫ столбцы для значения/этимологии — пришлите список столбцов выше")
        return

    rows = fetch_all("SELECT id, name FROM toponym WHERE deleted_at IS NULL ORDER BY id")
    for r in rows:
        text = DATA.get(r["name"])
        if not text:
            print("пропуск (нет текста):", r["name"])
            continue

        sets, params = [], []
        if mapping["meaning"]:
            sets.append(f"{mapping['meaning']} = %s")
            params.append(text[0])
        if mapping["etymology"]:
            sets.append(f"{mapping['etymology']} = %s")
            params.append(text[1])
        if mapping["description"]:
            sets.append(f"{mapping['description']} = %s")
            params.append(text[0] + " " + text[1])
        if mapping["source"]:
            sets.append(f"{mapping['source']} = %s")
            params.append("Википедия, свободная энциклопедия")

        params.append(r["id"])
        execute(f"UPDATE toponym SET {', '.join(sets)} WHERE id = %s", tuple(params))
        print("заполнено:", r["name"])

    print("Готово")


if __name__ == "__main__":
    main()