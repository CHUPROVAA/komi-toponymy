from db import execute, fetch_all, fetch_one

PAGE_SIZE = 100


def dictionaries() -> dict:
    return {
        "types": fetch_all("SELECT id, name FROM toponym_type ORDER BY name"),
        "districts": fetch_all("SELECT id, name FROM district ORDER BY name"),
        "languages": fetch_all("SELECT id, name FROM language ORDER BY name"),
        "statuses": fetch_all("SELECT id, name FROM toponym_status ORDER BY sort_order"),
    }


def search(text: str = "", status_id=None, page: int = 0):
    sql = """SELECT t.id, t.name, tt.name AS type_name, d.name AS district_name,
                    s.name AS status_name, t.created_at
             FROM toponym t
             JOIN toponym_type tt ON tt.id = t.toponym_type_id
             LEFT JOIN district d ON d.id = t.district_id
             JOIN toponym_status s ON s.id = t.status_id
             WHERE t.is_deleted = 0"""
    params = []
    if text:
        sql += " AND (t.normalized_name LIKE %s OR t.meaning LIKE %s)"
        params += [f"%{text.strip().lower()}%"] * 2
    if status_id:
        sql += " AND t.status_id = %s"
        params.append(status_id)
    sql += " ORDER BY t.name LIMIT %s OFFSET %s"
    params += [PAGE_SIZE, page * PAGE_SIZE]
    return fetch_all(sql, params)


def get(toponym_id: int):
    return fetch_one("SELECT * FROM toponym WHERE id = %s", (toponym_id,))


def create(data: dict, user_id: int) -> int:
    return execute(
        """INSERT INTO toponym (name, normalized_name, toponym_type_id, district_id,
                                language_id, status_id, meaning, etymology,
                                latitude, longitude, created_by)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (data["name"], data["name"].strip().lower(), data["toponym_type_id"],
         data["district_id"], data["language_id"], data["status_id"],
         data["meaning"], data["etymology"], data["latitude"],
         data["longitude"], user_id),
    )


def update(toponym_id: int, data: dict, user_id: int):
    execute(
        """UPDATE toponym
           SET name = %s, normalized_name = %s, toponym_type_id = %s, district_id = %s,
               language_id = %s, status_id = %s, meaning = %s, etymology = %s,
               latitude = %s, longitude = %s, updated_by = %s
           WHERE id = %s""",
        (data["name"], data["name"].strip().lower(), data["toponym_type_id"],
         data["district_id"], data["language_id"], data["status_id"],
         data["meaning"], data["etymology"], data["latitude"],
         data["longitude"], user_id, toponym_id),
    )


def soft_delete(toponym_id: int, user_id: int):
    execute("""UPDATE toponym
               SET is_deleted = 1, deleted_at = NOW(), updated_by = %s
               WHERE id = %s""", (user_id, toponym_id))


def restore(toponym_id: int, user_id: int):
    execute("""UPDATE toponym
               SET is_deleted = 0, deleted_at = NULL, updated_by = %s
               WHERE id = %s""", (user_id, toponym_id))


def deleted_list():
    return fetch_all("""SELECT t.id, t.name, t.deleted_at
                        FROM toponym t
                        WHERE t.is_deleted = 1
                        ORDER BY t.deleted_at DESC""")