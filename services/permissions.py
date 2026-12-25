PERMISSIONS = {
    "edit": ("operator", "manager", "admin"),
    "delete": ("manager", "admin"),
    "trash": ("manager", "admin"),
    "audit": ("manager", "admin"),
    "users": ("admin",),
    "settings": ("admin",),
}


def can(user, action: str) -> bool:
    return any(role in PERMISSIONS.get(action, ()) for role in user.roles)