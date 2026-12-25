from contextlib import contextmanager
import mysql.connector
from mysql.connector import Error

from config import get_db_config

_conn = None


def get_connection():
    global _conn
    if _conn is None or not _conn.is_connected():
        _conn = mysql.connector.connect(**get_db_config())
        _conn.autocommit = False
    return _conn


def fetch_all(sql: str, params=None):
    cur = get_connection().cursor(dictionary=True)
    cur.execute(sql, params or ())
    rows = cur.fetchall()
    cur.close()
    return rows


def fetch_one(sql: str, params=None):
    cur = get_connection().cursor(dictionary=True)
    cur.execute(sql, params or ())
    row = cur.fetchone()
    cur.close()
    return row


def execute(sql: str, params=None, commit: bool = True) -> int:
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(sql, params or ())
        if commit:
            conn.commit()
        return cur.lastrowid
    except Error:
        conn.rollback()
        raise
    finally:
        cur.close()


@contextmanager
def transaction():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise