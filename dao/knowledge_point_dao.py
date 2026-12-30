# dao/knowledge_point_dao.py —— 只负责 knowledge_point 表的 SQL
from db import get_connection


def list_all():
    """查出所有知识点，把 subject_id / prerequisite_id 翻译成名字"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT k.id, k.name, s.name, p.name, k.subject_id, k.prerequisite_id
                FROM knowledge_point k
                JOIN subject s ON k.subject_id = s.id
                LEFT JOIN knowledge_point p ON k.prerequisite_id = p.id
                ORDER BY k.subject_id, k.id
            """)
            return cur.fetchall()
    finally:
        conn.close()


def list_by_subject(subject_id, exclude_id=None):
    """某科目下的知识点，供前置知识下拉使用"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if exclude_id is None:
                cur.execute(
                    "SELECT id, name FROM knowledge_point WHERE subject_id = %s ORDER BY id",
                    (subject_id,),
                )
            else:
                cur.execute(
                    "SELECT id, name FROM knowledge_point WHERE subject_id = %s AND id <> %s ORDER BY id",
                    (subject_id, exclude_id),
                )
            return cur.fetchall()
    finally:
        conn.close()


def insert(name, subject_id, prerequisite_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO knowledge_point(name, subject_id, prerequisite_id) VALUES (%s, %s, %s) RETURNING id",
                (name, subject_id, prerequisite_id),
            )
            new_id = cur.fetchone()[0]
        conn.commit()
        return new_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update(point_id, name, subject_id, prerequisite_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE knowledge_point SET name = %s, subject_id = %s, prerequisite_id = %s WHERE id = %s",
                (name, subject_id, prerequisite_id, point_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete(point_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM knowledge_point WHERE id = %s", (point_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_options(subject_id=None):
    """供下拉框/勾选列表使用：传 subject_id 则只返回该科目的知识点"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if subject_id is None:
                cur.execute("SELECT id, name FROM knowledge_point ORDER BY id")
            else:
                cur.execute(
                    "SELECT id, name FROM knowledge_point WHERE subject_id = %s ORDER BY id",
                    (subject_id,),
                )
            return cur.fetchall()
    finally:
        conn.close()
