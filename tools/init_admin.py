import sys
sys.path.insert(0, ".")

from db import execute, fetch_one
from security import hash_password

LOGIN = "admin"
PASSWORD = "admin123"


def main():
    role = fetch_one("SELECT id FROM role WHERE code = 'admin'")
    if role is None:
        execute("INSERT INTO role (code, name, description) VALUES ('admin','Администратор','Полный доступ')")
        role = fetch_one("SELECT id FROM role WHERE code = 'admin'")

    user = fetch_one("SELECT id FROM user_account WHERE login = %s", (LOGIN,))
    if user is None:
        uid = execute(
            """INSERT INTO user_account (login, password_hash, full_name, email)
               VALUES (%s, %s, %s, %s)""",
            (LOGIN, hash_password(PASSWORD), "Администратор системы", "admin@stek.ru"),
        )
        execute("INSERT INTO user_role (user_account_id, role_id) VALUES (%s, %s)",
                (uid, role["id"]))
        print(f"Создан администратор: {LOGIN} / {PASSWORD}")
    else:
        execute("UPDATE user_account SET password_hash = %s WHERE id = %s",
                (hash_password(PASSWORD), user["id"]))
        print(f"Пароль администратора обновлён: {LOGIN} / {PASSWORD}")


if __name__ == "__main__":
    main()