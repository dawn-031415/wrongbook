# dao/review_plan_dao.py —— F07 艾宾浩斯间隔复习计划计算
from datetime import date, timedelta

from dao import wrong_question_dao
from db import get_connection

INTERVALS = [1, 2, 4, 7, 15, 30]  # interval_index = 1..6 对应的间隔天数


def _last_reviews():
    """每道错题最后一次复习的 (reviewed_at, interval_index)"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT question_id, reviewed_at, interval_index
                FROM review_record
                ORDER BY question_id, reviewed_at DESC, id DESC
            """)
            result = {}
            for qid, at, idx in cur.fetchall():
                if qid not in result:  # 第一条就是该错题最近的一次
                    result[qid] = (at, idx)
            return result
    finally:
        conn.close()


def build_plan():
    """返回每道错题的复习计划，按「到期优先、日期升序」排序。
    每项：(错题id, 标题, 章节, 状态, 复习次数, 上次复习, 间隔天数, 下次复习, 是否到期)
    """
    questions = wrong_question_dao.list_all()
    last = _last_reviews()
    today = date.today()  # noqa: DTZ011
    plan = []
    for q in questions:
        qid, chapter, title, _err, status, occurred_at = q[:6]
        rcount = q[12]
        rec = last.get(qid)
        if rec is None:
            prev_at, days, next_date = None, 0, occurred_at  # 未复习 → 待首次复习
        else:
            prev_at, idx = rec
            days = INTERVALS[min(max(idx, 1), len(INTERVALS)) - 1]
            base = prev_at.date() if hasattr(prev_at, "date") else prev_at
            next_date = base + timedelta(days=days)
        plan.append(
            (
                qid,
                title,
                chapter,
                status,
                rcount,
                prev_at,
                days,
                next_date,
                next_date <= today,
            )
        )
    plan.sort(key=lambda x: (not x[8], x[7]))
    return plan


def due_count():
    """今日待复习题数"""
    return sum(1 for row in build_plan() if row[8])
