# service/similarity.py —— F10 相似题推荐：应用层计算 Jaccard 相似度
from db import get_connection


def _question_tags():
    """{wrong_question_id: set(point_id)}：只取原始标签行"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT question_id, point_id FROM question_tag")
            res = {}
            for qid, pid in cur.fetchall():
                res.setdefault(qid, set()).add(pid)
            return res
    finally:
        conn.close()


def _bank_candidates():
    """[(id, title, answer, source_type, {point_id}), ...]：题库原始标签"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT s.id, s.title, s.answer, s.source_type, t.point_id
                FROM similar_question s
                LEFT JOIN similar_question_tag t ON t.similar_question_id = s.id
                ORDER BY s.id
            """)
            res = {}
            for sid, title, answer, source, pid in cur.fetchall():
                item = res.setdefault(sid, [title, answer, source, set()])
                if pid is not None:
                    item[3].add(pid)
            return [(sid, v[0], v[1], v[2], v[3]) for sid, v in res.items()]
    finally:
        conn.close()


def jaccard(a, b):
    """J(A,B) = |A∩B| / |A∪B|"""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def recommend(question_id, top_n=5):
    """返回 [(来源, ID, 标题, 答案/解析, 相似度, 重合标签数), ...]"""
    qtags = _question_tags()
    target = qtags.get(question_id, set())
    if not target:
        return []

    results = []
    # ① 题库相似题（计算用 similar_question_tag 的完整标签集合，而非 s.point_id 主标签）
    for sid, title, answer, source, tags in _bank_candidates():
        if tags & target:
            results.append(
                ("题库", sid, title, answer, jaccard(target, tags), len(tags & target))
            )

    # ② 题库不足时退化为同标签历史错题
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title, correct_answer FROM wrong_question WHERE id <> %s",
                (question_id,),
            )
            questions = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
    finally:
        conn.close()
    for qid, tags in qtags.items():
        if qid == question_id or not (tags & target):
            continue
        title, answer = questions.get(qid, ("", ""))
        results.append(
            (
                "同标签错题",
                qid,
                title,
                answer,
                jaccard(target, tags),
                len(tags & target),
            )
        )

    results.sort(key=lambda x: (-x[4], -x[5]))
    return results[:top_n]
