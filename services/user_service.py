from db import execute, fetch_all, fetch_one
from security import hash_password
from services.audit_service import log_action


class ServiceError(Exception):
    pass


def register(login, password, full_name, email, role_code="operator"):
    login = login.strip()
    email = email.strip()
    if len(login) < 3:
        raise ServiceError("Логин должен быть не короче 3 символов")
    if len(password) < 6:
        raise ServiceError("Пароль должен быть не короче 6 символов")
    if "@" not in email:
        raise ServiceError("Укажите корректный email")
    if fetch_one("SELECT id FROM user_account WHERE login = %s", (login,)):
        raise ServiceError("Такой логин уже занят")
    if fetch_one("SELECT id FROM user_account WHERE email = %s", (email,)):
        raise ServiceError("Такой email уже зарегистрирован")

    uid = execute(
        """INSERT INTO user_account (login, password_hash, full_name, email)
           VALUES (%s, %s, %s, %s)""",
        (login, hash_password(password), full_name.strip(), email),
    )
    role = fetch_one("SELECT id FROM role WHERE code = %s", (role_code,))
    if role:
        execute("INSERT INTO user_role (user_account_id, role_id) VALUES (%s, %s)",
                (uid, role["id"]))
    log_action(uid, "REGISTER", "user_account", uid, {"login": login})

    for admin in fetch_all(
        """SELECT u.id FROM user_account u
           JOIN user_role ur ON ur.user_account_id = u.id
           JOIN role r ON r.id = ur.role_id
           WHERE r.code = 'admin'"""
    ):
        execute(
            """INSERT INTO notification (user_account_id, notification_type, message)
               VALUES (%s, 'info', %s)""",
            (admin["id"], f"Зарегистрирован новый пользователь: {login}"),
        )
    return uid


def list_users():
    return fetch_all(
        """SELECT u.id, u.login, u.full_name, u.email, u.is_blocked, u.last_login_at,
                  GROUP_CONCAT(r.name SEPARATOR ', ') AS roles
           FROM user_account u
           LEFT JOIN user_role ur ON ur.user_account_id = u.id
           LEFT JOIN role r ON r.id = ur.role_id
           GROUP BY u.id
           ORDER BY u.id"""
    )


def set_blocked(user_id, blocked, actor_id):
    execute("UPDATE user_account SET is_blocked = %s WHERE id = %s",
            (1 if blocked else 0, user_id))
    log_action(actor_id, "BLOCK" if blocked else "UNBLOCK", "user_account", user_id)


def set_role(user_id, role_code, actor_id):
    role = fetch_one("SELECT id FROM role WHERE code = %s", (role_code,))
    if role is None:
        raise ServiceError("Роль не найдена")
    execute("DELETE FROM user_role WHERE user_account_id = %s", (user_id,))
    execute("INSERT INTO user_role (user_account_id, role_id) VALUES (%s, %s)",
            (user_id, role["id"]))
    log_action(actor_id, "SET_ROLE", "user_account", user_id, {"role": role_code})


def list_roles():
    return fetch_all("SELECT code, name FROM role ORDER BY id")


def list_audit(limit=200):
    return fetch_all(
        """SELECT a.created_at, a.action, a.entity_name, a.entity_id,
                  a.ip_address, a.details, u.login
           FROM audit_log a
           LEFT JOIN user_account u ON u.id = a.user_account_id
           ORDER BY a.id DESC
           LIMIT %s""",
        (limit,),
    )


def list_notifications(user_id, limit=100):
    if not user_id:
        return []
    return fetch_all(
        """SELECT id, notification_type, message, is_read, created_at
           FROM notification
           WHERE user_account_id = %s
           ORDER BY id DESC
           LIMIT %s""",
        (user_id, limit),
    )


def mark_read(notification_id, user_id):
    execute("UPDATE notification SET is_read = 1 WHERE id = %s AND user_account_id = %s",
            (notification_id, user_id))