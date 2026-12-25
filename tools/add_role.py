import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db import execute, fetch_one

if fetch_one("SELECT id FROM role WHERE code = 'user'"):
    print("роль 'user' уже есть")
else:
    execute("INSERT INTO role (code, name) VALUES ('user', 'Пользователь')")
    print("роль 'user' добавлена")

print(fetch_all_roles() if False else "готово")