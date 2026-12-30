# dao/wrong_question_dao.py —— 错题与知识点标签的数据访问
from dao import mastery_dao
from db import get_connection


def list_all():
    """错题列表；标签不在此处 JOIN，避免多对多导致行重复"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT w.id, c.name, w.title, e.name, w.status, w.occurred_at,
                       w.chapter_id, w.error_type_id, w.my_answer, w.correct_answer,
                       w.source, w.image_path, w.review_count
                FROM wrong_question w
                JOIN chapter c ON w.chapter_id = c.id
                LEFT JOIN error_type e ON w.error_type_id = e.id
                ORDER BY w.occurred_at DESC, w.id DESC
            """)
            return cur.fetchall()
    finally:
        conn.close()


def list_tags(question_id):
    """某道错题已打的知识点 id 列表"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT point_id FROM question_tag WHERE question_id = %s ORDER BY point_id",
                (question_id,),
            )
            return [r[0] for r in cur.fetchall()]
    finally:
        conn.close()


def insert(data, point_ids):
    """事务：先插错题，再插标签，全部成功才 commit"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO wrong_question
                  (chapter_id, error_type_id, title, my_answer, correct_answer,
                   source, occurred_at, image_path, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """,
                (
                    data["chapter_id"],
                    data["error_type_id"],
                    data["title"],
                    data["my_answer"],
                    data["correct_answer"],
                    data["source"],
                    data["occurred_at"],
                    data["image_path"],
                    data["status"],
                ),
            )
            qid = cur.fetchone()[0]  # 拿到刚生成的错题 id
            for pid in point_ids:
                cur.execute(
                    "INSERT INTO question_tag(question_id, point_id) VALUES (%s, %s)",
                    (qid, pid),
                )
        conn.commit()
        return qid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update(question_id, data, point_ids):
    """事务：更新错题 + 覆盖式重写标签集合"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE wrong_question SET
                  chapter_id = %s, error_type_id = %s, title = %s,
                  my_answer = %s, correct_answer = %s, source = %s,
                  occurred_at = %s, image_path = %s, status = %s
                WHERE id = %s
            """,
                (
                    data["chapter_id"],
                    data["error_type_id"],
                    data["title"],
                    data["my_answer"],
                    data["correct_answer"],
                    data["source"],
                    data["occurred_at"],
                    data["image_path"],
                    data["status"],
                    question_id,
                ),
            )
            cur.execute(
                "DELETE FROM question_tag WHERE question_id = %s", (question_id,)
            )
            for pid in point_ids:
                cur.execute(
                    "INSERT INTO question_tag(question_id, point_id) VALUES (%s, %s)",
                    (question_id, pid),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete(question_id):
    """事务：question_tag 有外键且无级联，必须先删子表再删错题"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM question_tag WHERE question_id = %s", (question_id,)
            )
            cur.execute("DELETE FROM wrong_question WHERE id = %s", (question_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def search(conditions):
    """按任意条件组合查询错题；条件为空则自动忽略"""
    sql = """
        SELECT w.id, c.name, w.title, e.name, w.status, w.occurred_at,
               w.chapter_id, w.error_type_id, w.my_answer, w.correct_answer,
               w.source, w.image_path, w.review_count
        FROM wrong_question w
        JOIN chapter c ON w.chapter_id = c.id
        LEFT JOIN error_type e ON w.error_type_id = e.id
        WHERE 1=1
    """
    params = []
    if conditions.get("subject_id"):
        sql += " AND c.subject_id = %s"
        params.append(conditions["subject_id"])
    if conditions.get("chapter_id"):
        sql += " AND w.chapter_id = %s"
        params.append(conditions["chapter_id"])
    if conditions.get("point_id"):
        sql += " AND EXISTS (SELECT 1 FROM question_tag qt"
        sql += " WHERE qt.question_id = w.id AND qt.point_id = %s)"
        params.append(conditions["point_id"])
    if conditions.get("error_type_id"):
        sql += " AND w.error_type_id = %s"
        params.append(conditions["error_type_id"])
    if conditions.get("date_from"):
        sql += " AND w.occurred_at >= %s"
        params.append(conditions["date_from"])
    if conditions.get("date_to"):
        sql += " AND w.occurred_at <= %s"
        params.append(conditions["date_to"])
    sql += " ORDER BY w.occurred_at DESC, w.id DESC"

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)  # 值由驱动安全绑定，绝不拼进 SQL 字符串
            return cur.fetchall()
    finally:
        conn.close()


def count_by_date():
    """按日期统计错题数量，供日历高亮 → [(datetime.date, int), ...]"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT occurred_at::date AS d, COUNT(*)
                FROM wrong_question
                GROUP BY occurred_at::date
                ORDER BY d
            """)
            return cur.fetchall()
    finally:
        conn.close()


def mark_review(question_id, is_correct, status):
    """事务：记录一次复习，按艾宾浩斯序列推进间隔序号，并同步更新状态、次数与掌握度"""
    INTERVALS = [1, 2, 4, 7, 15, 30]
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 1. 查上一次复习的间隔序号，决定这一次推进到哪一级
            cur.execute(
                "SELECT interval_index FROM review_record "
                "WHERE question_id = %s ORDER BY reviewed_at DESC, id DESC LIMIT 1",
                (question_id,),
            )
            row = cur.fetchone()
            last_idx = row[0] if row else 0
            new_idx = min(last_idx + 1, len(INTERVALS)) if is_correct else 1

            # 2. 更新错题状态与复习次数
            cur.execute(
                "UPDATE wrong_question SET status = %s, review_count = review_count + 1 "
                "WHERE id = %s",
                (status, question_id),
            )

            # 3. 插入复习记录，写入本次间隔序号
            cur.execute(
                "INSERT INTO review_record(question_id, is_correct, status, interval_index) "
                "VALUES (%s, %s, %s, %s)",
                (question_id, is_correct, status, new_idx),
            )

            # 4. 同一事务内重算掌握度
            mastery_dao.recalculate_mastery(conn=conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def exists_duplicate(data, exclude_id=None):
    """判断是否存在完全相同的错题，返回重复行的 id；没有则返回 None。
    exclude_id 用于修改时排除自己，避免把自己判成重复。
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT id FROM wrong_question
                WHERE COALESCE(chapter_id, 0) = COALESCE(%s, 0)
                  AND COALESCE(error_type_id, 0) = COALESCE(%s, 0)
                  AND title = %s
                  AND COALESCE(my_answer, '') = COALESCE(%s, '')
                  AND correct_answer = %s
                  AND COALESCE(source, '') = COALESCE(%s, '')
                  AND occurred_at = %s
                  AND COALESCE(image_path, '') = COALESCE(%s, '')
                  AND status = %s
            """
            params = [
                data["chapter_id"],
                data["error_type_id"],
                data["title"],
                data["my_answer"],
                data["correct_answer"],
                data["source"],
                data["occurred_at"],
                data["image_path"],
                data["status"],
            ]
            if exclude_id is not None:
                sql += " AND id <> %s"
                params.append(exclude_id)
            sql += " LIMIT 1"
            cur.execute(sql, params)
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()
