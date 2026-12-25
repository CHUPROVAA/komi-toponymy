import json
import socket

from db import execute


def get_local_ip() -> str:
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def log_action(user_id, action: str, entity: str, entity_id=None, details=None):
    execute(
        """INSERT INTO audit_log (user_account_id, action, entity_name, entity_id, ip_address, details)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (user_id, action, entity, entity_id, get_local_ip(),
         json.dumps(details, ensure_ascii=False) if details else None),
    )