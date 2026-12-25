import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import db

TIMEOUT = 15
TTL_DAYS = 7
UA = "KomiToponymyCoursework/1.0 (student project)"


def _request_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cache_get(key):
    row = db.fetch_one(
        "SELECT payload, fetched_at, expires_at FROM api_cache WHERE cache_key = %s",
        (key,))
    if not row:
        return None, "в кеше нет"
    expires = row["expires_at"]
    if expires and expires < datetime.now():
        return None, f"кеш просрочен ({expires:%d.%m.%Y %H:%M})"
    payload = row["payload"]
    if isinstance(payload, (str, bytes, bytearray)):
        payload = json.loads(payload)
    return payload, f"из кеша, получено {row['fetched_at']:%d.%m.%Y %H:%M}"


def cache_put(key, source, payload):
    now = datetime.now()
    expires = now + timedelta(days=TTL_DAYS)
    db.execute(
        """INSERT INTO api_cache (cache_key, source, payload, fetched_at, expires_at)
           VALUES (%s, %s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE source = VALUES(source), payload = VALUES(payload),
               fetched_at = VALUES(fetched_at), expires_at = VALUES(expires_at)""",
        (key, source, json.dumps(payload, ensure_ascii=False), now, expires))
    return expires


def search_wikidata(name, limit=5):
    key = f"wikidata:search:{name.lower()}"
    cached, note = cache_get(key)
    if cached is not None:
        return cached, note, True

    url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({
        "action": "wbsearchentities", "search": name, "language": "ru",
        "uselang": "ru", "format": "json", "formatversion": 2, "limit": limit})
    data = _request_json(url)
    results = [{"id": s.get("id") or "",
                "label": s.get("label") or "",
                "description": s.get("description") or ""}
               for s in data.get("search", [])]
    payload = {"query": name, "results": results}
    expires = cache_put(key, "wikidata", payload)
    return payload, f"запрос к API выполнен, кеш до {expires:%d.%m.%Y %H:%M}", False


def cache_stats():
    total = db.fetch_one("SELECT COUNT(*) AS c FROM api_cache")
    expired = db.fetch_one(
        "SELECT COUNT(*) AS c FROM api_cache WHERE expires_at < NOW()")
    return {"total": total["c"] if total else 0,
            "expired": expired["c"] if expired else 0}


def cache_clear(only_expired=False):
    if only_expired:
        db.execute("DELETE FROM api_cache WHERE expires_at < NOW()")
    else:
        db.execute("DELETE FROM api_cache")