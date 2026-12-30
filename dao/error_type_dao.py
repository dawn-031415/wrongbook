# dao/error_type_dao.py —— 错因字典只读查询
from db import get_connection


def list_all():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, code, name, is_severe FROM error_type ORDER BY id")
            return cur.fetchall()
    finally:
        conn.close()
