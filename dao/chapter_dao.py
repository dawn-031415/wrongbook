# dao/chapter_dao.py —— 只负责 chapter 表的 SQL
from db import get_connection


def list_all():
    """查出所有章节，并把 subject_id / parent_id 翻译成名字"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT c.id, c.name, s.name, p.name, c.subject_id, c.parent_id
                FROM chapter c
                JOIN subject s ON c.subject_id = s.id -- ① 内连接：拿科目名
                LEFT JOIN chapter p ON c.parent_id = p.id -- ② 左连接：拿父章节名
                ORDER BY c.subject_id, c.id
            """)
            return cur.fetchall()
    finally:
        conn.close()


def list_by_subject(subject_id, exclude_id=None):
    """某科目下的章节，供父章节下拉使用；修改时可排除自己"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if exclude_id is None:  # 新增章节时，exclude_id 传 None,防止无限循环
                cur.execute(
                    "SELECT id, name FROM chapter WHERE subject_id = %s ORDER BY id",
                    (subject_id,),
                )
            else:
                cur.execute(
                    "SELECT id, name FROM chapter WHERE subject_id = %s AND id <> %s ORDER BY id",
                    (subject_id, exclude_id),
                )
            return cur.fetchall()
    finally:
        conn.close()


def insert(name, subject_id, parent_id):
    """新增章节；parent_id 传 None 即写入 SQL 的 NULL（顶级章节）"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO chapter(name, subject_id, parent_id) VALUES (%s, %s, %s) RETURNING id",
                (name, subject_id, parent_id),
            )
            new_id = cur.fetchone()[
                0
            ]  # fetchone() 必须在 with 块内执行——游标一出块就关了，关了再取就报错。而 commit() 在块外，保证"取到 ID 且没异常"才提交。
        conn.commit()
        return new_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update(chapter_id, name, subject_id, parent_id):
    """修改章节"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE chapter SET name = %s, subject_id = %s, parent_id = %s WHERE id = %s",
                (name, subject_id, parent_id, chapter_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete(chapter_id):
    """删除章节"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM chapter WHERE id = %s", (chapter_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
