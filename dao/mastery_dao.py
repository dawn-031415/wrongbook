# dao/mastery_dao.py —— 掌握度计算与复习记录查询（F08 / F09）
import math
from datetime import datetime

from db import get_connection


def list_review_records(subject_id=None):
    """查询复习记录流水；subject_id 按「知识点所属科目」过滤（F09）"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT r.id, r.question_id, w.title, r.is_correct,
                       r.status, r.reviewed_at, r.interval_index
                FROM review_record r
                JOIN wrong_question w ON w.id = r.question_id
                WHERE 1=1
            """
            params = []
            if subject_id is not None:
                # 用 EXISTS 而非 JOIN：一道错题挂多个科目标签时也只返回一条记录
                sql += """
                    AND EXISTS (
                        SELECT 1 FROM question_tag qt
                        JOIN knowledge_point k ON k.id = qt.point_id
                        WHERE qt.question_id = r.question_id
                          AND k.subject_id = %s
                    )
                """
                params.append(subject_id)
            sql += " ORDER BY r.reviewed_at DESC, r.id DESC"
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def compute_score(records, now=None):
    """按任务 01 文档 5.5 节公式算掌握度。
    records: [(is_correct, reviewed_at), ...]，已按时间倒序
    返回 (score, 最近次数, 正确次数, 最近复习时间)
    """
    if not records:
        return 0.0, 0, 0, None
    recent = records[:5]  # 只取最近 5 次
    cnt = len(recent)
    correct = sum(1 for ok, _t in recent if ok)
    acc = correct / cnt  # 正确率
    freq = min(cnt, 5) / 5  # 复习频次
    last = recent[0][1]  # 最近一次复习时间
    now = now or datetime.now()  # noqa: DTZ005
    days = max((now - last).total_seconds() / 86400.0, 0.0)
    recency = math.exp(-days / 14)  # 时间衰减，半衰约 14 天
    score = round(100 * (0.5 * acc + 0.2 * freq + 0.2 * recency + 0.1), 2)
    return score, cnt, correct, last


def recalculate_mastery(conn=None):
    """重算所有有复习记录的知识点并写入 mastery 表。
    传入 conn 时复用外部事务、不提交不关闭；否则自建连接并提交。
    """
    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT t.point_id, r.is_correct, r.reviewed_at
                FROM question_tag t
                JOIN review_record r ON r.question_id = t.question_id
                ORDER BY t.point_id, r.reviewed_at DESC, r.id DESC
            """)
            grouped = {}
            for pid, ok, reviewed_at in cur.fetchall():
                grouped.setdefault(pid, []).append((ok, reviewed_at))

            for pid, recs in grouped.items():
                score, cnt, correct, last = compute_score(recs)
                cur.execute("SELECT 1 FROM mastery WHERE point_id = %s", (pid,))
                if cur.fetchone():
                    cur.execute(
                        """
                        UPDATE mastery
                        SET score = %s, review_count = %s, correct_count = %s,
                            last_review_at = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE point_id = %s
                    """,
                        (score, cnt, correct, last, pid),
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO mastery
                            (point_id, score, review_count, correct_count, last_review_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                    """,
                        (pid, score, cnt, correct, last),
                    )

        if own_conn:
            conn.commit()
        return len(grouped)
    except Exception:
        if own_conn:
            conn.rollback()
        raise
    finally:
        if own_conn:
            conn.close()


def list_mastery(subject_id=None):
    """按掌握度升序返回（最薄弱排最前）；subject_id 按知识点所属科目过滤"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            sql = """
                SELECT m.point_id, k.name, s.name, m.score,
                       m.review_count, m.correct_count, m.last_review_at
                FROM mastery m
                JOIN knowledge_point k ON k.id = m.point_id
                JOIN subject s ON s.id = k.subject_id
                WHERE 1=1
            """
            params = []
            if subject_id is not None:
                sql += " AND k.subject_id = %s"
                params.append(subject_id)
            sql += " ORDER BY m.score ASC, k.name"
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def mastery_history(point_id):
    """按时间累积重算截至每次复习后的掌握度，画「掌握变化曲线」用。
    不新增历史表：每多一条复习记录，就用同一公式重算一次快照。
    返回 (时间点列表, 分数列表)
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.is_correct, r.reviewed_at
                FROM review_record r
                JOIN question_tag t ON t.question_id = r.question_id
                WHERE t.point_id = %s
                ORDER BY r.reviewed_at, r.id
            """,
                (point_id,),
            )
            recs = cur.fetchall()
        times, scores = [], []
        for i in range(len(recs)):
            # 截至第 i 条记录的所有复习，倒序后交给同一公式
            score, _cnt, _ok, _last = compute_score(list(reversed(recs[: i + 1])))
            times.append(recs[i][1])
            scores.append(score)
        return times, scores
    finally:
        conn.close()


def list_subjects():
    """供统计分析页的学科下拉使用 → [(id, name), ...]"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name FROM subject ORDER BY id")
            return cur.fetchall()
    finally:
        conn.close()
