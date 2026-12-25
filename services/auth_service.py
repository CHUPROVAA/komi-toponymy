from dataclasses import dataclass, field

from db import execute, fetch_all, fetch_one
from security import verify_password
from services.audit_service import log_action

MAX_FAILED_ATTEMPTS = 5


class AuthError(Exception):
    pass


@dataclass
class SessionUser:
    id: int
    login: str
    full_name: str
    roles: list = field(default_factory=list)

    def has_role(self, *codes: str) -> bool:
        return any(code in self.roles for code in codes)


def authenticate(login: str, password: str) -> SessionUser:
    row = fetch_one(
        """SELECT id, login, password_hash, full_name, is_blocked, failed_attempts
           FROM user_account WHERE login = %s""",
        (login.strip(),),
    )

    if row is None:
        log_action(None, "LOGIN_FAIL", "user_account", None, {"login": login})
        raise AuthError("Неверный логин или пароль")

    if row["is_blocked"]:
        log_action(row["id"], "LOGIN_BLOCKED", "user_account", row["id"])
        raise AuthError("Учётная запись заблокирована. Обратитесь к администратору")

    if not verify_password(password, row["password_hash"]):
        attempts = row["failed_attempts"] + 1
        execute("UPDATE user_account SET failed_attempts = %s WHERE id = %s",
                (attempts, row["id"]))
        if attempts >= MAX_FAILED_ATTEMPTS:
            execute("UPDATE user_account SET is_blocked = 1 WHERE id = %s", (row["id"],))
            log_action(row["id"], "USER_BLOCKED", "user_account", row["id"])
            raise AuthError("Превышено число попыток входа. Учётная запись заблокирована")
        log_action(row["id"], "LOGIN_FAIL", "user_account", row["id"])
        raise AuthError(f"Неверный логин или пароль. Осталось попыток: {MAX_FAILED_ATTEMPTS - attempts}")

    execute("""UPDATE user_account
               SET failed_attempts = 0, last_login_at = NOW()
               WHERE id = %s""", (row["id"],))

    roles = [r["code"] for r in fetch_all(
        """SELECT r.code FROM user_role ur
           JOIN role r ON r.id = ur.role_id
           WHERE ur.user_account_id = %s""", (row["id"],))]

    log_action(row["id"], "LOGIN", "user_account", row["id"], {"result": "success"})
    return SessionUser(id=row["id"], login=row["login"],
                       full_name=row["full_name"], roles=roles)