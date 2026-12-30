from db import get_connection


def list_all():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, created_at FROM subject ORDER BY id")
            return cur.fetchall()
    finally:
        conn.close()


def insert(name):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO subject(name) VALUES (%s) RETURNING id",
                (name,),
            )
            new_id = cur.fetchone()[0]
        conn.commit()  # 不 commit 就不会真正保存！
        return new_id
    except Exception:
        conn.rollback()  # 出错必须回滚
        raise
    finally:
        conn.close()


def update(subject_id, name):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE subject SET name = %s WHERE id = %s",
                (name, subject_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete(subject_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM subject WHERE id = %s", (subject_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
