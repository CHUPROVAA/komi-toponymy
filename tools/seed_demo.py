import sys
sys.path.insert(0, ".")

from db import execute, fetch_all, fetch_one


def lookup(sql, params=None):
    row = fetch_one(sql, params or ())
    return row["id"] if row else None


def main():
    admin_id = lookup("SELECT id FROM user_account WHERE login = %s", ("admin",))
    if admin_id is None:
        print("Сначала выполните: python tools/init_admin.py")
        return

    types = {r["code"]: r["id"] for r in fetch_all("SELECT id, code FROM toponym_type")}
    langs = {r["code"]: r["id"] for r in fetch_all("SELECT id, code FROM language")}
    statuses = {r["code"]: r["id"] for r in fetch_all("SELECT id, code FROM toponym_status")}
    districts = {r["code"]: r["id"] for r in fetch_all("SELECT id, code FROM district")}

    if not types or not statuses:
        print("Справочники пусты. Выполните INSERT-скрипт из phpMyAdmin.")
        return

    if fetch_one("SELECT COUNT(*) AS c FROM source")["c"] == 0:
        execute("""INSERT INTO source (title, author, year, source_type, publisher) VALUES
            ('Коми АССР. Административно-территориальное деление','-',1978,'Книга','Коми книжное издательство'),
            ('Топонимический словарь Коми АССР','Туркин А. И.',1986,'Словарь','Коми книжное издательство'),
            ('Где ты живёшь?','Жеребцов И. Л.',2010,'Книга','Коми книжное издательство'),
            ('Атлас Республики Коми','-',2015,'Карта','ДиК')""")

    records = [
        ("Сыктывкар", "ojk", "11701", "komi", "done", "город у устья реки Сысола",
         "от гидронима Сысола", 61.668800, 50.836000, 0, None),
        ("Ухта", "hydr", "11801", "komi", "done", "река, приток Ижмы",
         "финно-угорское, от «ухта» — волок", 63.567100, 53.703300, 0, None),
        ("Печора", "hydr", "11901", "komi", "work", "река на северо-востоке республики",
         "от древнего «печера» — пещера", 65.148100, 57.224500, 0, None),
        ("Маньпупунёр", "oro", "11901", "komi", "new", "гора, «маленький идол»",
         "от коми «мань» — маленький, «пупыг» — идол", 62.244400, 59.304200, 0, None),
        ("Ыб", "ojk", "11201", "komi", "work", "село в Сыктывдинском районе",
         "коми «ыб» — возвышенность", 61.540000, 50.720000, 0, None),
        ("Емва", "ojk", "11801", "komi", "archive", "город в Усть-Вымском районе",
         "от реки Емва", 62.590000, 50.870000, 1, "2026-01-10 12:00:00"),
    ]

    inserted = 0
    for (name, tcode, dcode, lcode, scode, meaning, etymology,
         lat, lon, deleted, deleted_at) in records:
        if lookup("SELECT id FROM toponym WHERE name = %s", (name,)):
            continue
        execute(
            """INSERT INTO toponym (name, normalized_name, toponym_type_id, district_id,
                                    language_id, status_id, meaning, etymology,
                                    latitude, longitude, is_deleted, deleted_at, created_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (name, name.lower(), types.get(tcode), districts.get(dcode), langs.get(lcode),
             statuses.get(scode), meaning, etymology, lat, lon, deleted, deleted_at, admin_id))
        inserted += 1
    print(f"Топонимы добавлено: {inserted}")

    variants = [
        ("Сыктывкар", "Сыктывдин", "диалектный", 0),
        ("Ухта", "Ухва", "диалектный", 0),
        ("Печора", "Печера", "диалектный", 1),
        ("Маньпупунёр", "Мань-Пупыг-Нёр", "исторический", 0),
    ]
    for tname, vname, vtype, hist in variants:
        tid = lookup("SELECT id FROM toponym WHERE name = %s", (tname,))
        if tid and not lookup("SELECT id FROM toponym_variant WHERE toponym_id = %s AND variant_name = %s",
                              (tid, vname)):
            execute("""INSERT INTO toponym_variant (toponym_id, variant_name, variant_type, is_historical)
                       VALUES (%s,%s,%s,%s)""", (tid, vname, vtype, hist))

    sources = fetch_all("SELECT id FROM source ORDER BY id")
    if sources:
        for idx, tname in enumerate(["Сыктывкар", "Ухта", "Печора", "Маньпупунёр", "Ыб"]):
            tid = lookup("SELECT id FROM toponym WHERE name = %s", (tname,))
            sid = sources[min(idx, len(sources) - 1)]["id"]
            if tid and not lookup("SELECT id FROM toponym_source WHERE toponym_id = %s AND source_id = %s",
                                  (tid, sid)):
                execute("""INSERT INTO toponym_source (toponym_id, source_id, page)
                           VALUES (%s,%s,%s)""", (tid, sid, str(10 + idx * 12)))

    if fetch_one("SELECT COUNT(*) AS c FROM audit_log")["c"] == 0:
        execute("""INSERT INTO audit_log (user_account_id, action, entity_name, entity_id, ip_address, details) VALUES
            (%s,'LOGIN','user_account',%s,'192.168.1.10','{"result":"success"}'),
            (%s,'CREATE','toponym',1,'192.168.1.10','{"name":"Сыктывкар"}'),
            (%s,'UPDATE','toponym',3,'192.168.1.10','{"field":"status_id"}'),
            (%s,'DELETE','toponym',6,'192.168.1.11','{"name":"Емва"}'),
            (%s,'EXPORT','toponym',NULL,'192.168.1.11','{"format":"csv","rows":5}')""",
            (admin_id,) * 6)

    if fetch_one("SELECT COUNT(*) AS c FROM api_cache")["c"] == 0:
        execute("""INSERT INTO api_cache (cache_key, endpoint, response_body, http_status,
                                          ttl_seconds, fetched_at, expires_at, status) VALUES
            ('wikidata_syktyvkar','https://query.wikidata.org/sparql','{"results":[]}',200,86400,
             '2026-01-15 10:00:00','2026-01-16 10:00:00','fresh'),
            ('osm_ukhta','https://nominatim.openstreetmap.org/search','{"items":[]}',200,86400,
             '2026-01-15 10:05:00','2026-01-16 10:05:00','stale')""")

    if fetch_one("SELECT COUNT(*) AS c FROM api_log")["c"] == 0:
        execute("""INSERT INTO api_log (endpoint, method, http_status, duration_ms) VALUES
            ('https://query.wikidata.org/sparql','GET',200,430),
            ('https://nominatim.openstreetmap.org/search','GET',200,210),
            ('https://query.wikidata.org/sparql','GET',504,10000)""")

    if fetch_one("SELECT COUNT(*) AS c FROM import_batch")["c"] == 0:
        execute("""INSERT INTO import_batch (file_name, file_format, total_rows, success_rows,
                                             error_rows, status, user_account_id) VALUES
            ('toponyms_2026_01.csv','csv',120,118,2,'done',%s),
            ('sources.xlsx','xlsx',40,40,0,'done',%s)""", (admin_id, admin_id))

    if fetch_one("SELECT COUNT(*) AS c FROM notification")["c"] == 0:
        execute("""INSERT INTO notification (user_account_id, notification_type, message) VALUES
            (%s,'success','Импорт завершён: 118 из 120 строк'),
            (%s,'warning','API недоступен, данные взяты из кеша'),
            (%s,'info','Запись «Маньпупунёр» создана')""", (admin_id,) * 3)

    if fetch_one("SELECT COUNT(*) AS c FROM app_setting")["c"] == 0:
        execute("""INSERT INTO app_setting (setting_key, setting_value, is_secret) VALUES
            ('api.wikidata.url','https://query.wikidata.org/sparql',0),
            ('api.timeout_seconds','10',0),
            ('api.cache_ttl_seconds','86400',0)""")

    print("Демо-данные загружены.")
    for t in fetch_all("SELECT t.name, tt.name AS type_name, s.name AS status_name "
                       "FROM toponym t JOIN toponym_type tt ON tt.id = t.toponym_type_id "
                       "JOIN toponym_status s ON s.id = t.status_id ORDER BY t.id"):
        print(f"  {t['name']} — {t['type_name']} — {t['status_name']}")


if __name__ == "__main__":
    main()