# service/io_service.py —— F11 导入导出：JSON 整体备份与恢复
import json
import os
from datetime import date, datetime

from openpyxl import Workbook, load_workbook

from dao import mastery_dao
from db import get_connection


def _d(value):
    """date / datetime → 字符串，解决 json.dump 不认日期类型"""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, date):
        return value.isoformat()
    return value


def _ensure(cur, select_sql, select_params, insert_sql, insert_params):
    """字典项「有则取 id，无则插入」——保证导入时按名称而非自增 id 对齐"""
    cur.execute(select_sql, select_params)
    row = cur.fetchone()
    if row:
        return row[0]
    cur.execute(insert_sql, insert_params)
    return cur.fetchone()[0]


def export_json(path):
    """导出完整快照：字典 + 错题 + 标签 + 复习记录。返回导出的错题数"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name FROM subject ORDER BY id")
            subjects = [{"id": r[0], "name": r[1]} for r in cur.fetchall()]

            cur.execute("SELECT id, code, name FROM error_type ORDER BY id")
            error_types = [
                {"id": r[0], "code": r[1], "name": r[2]} for r in cur.fetchall()
            ]

            cur.execute("""
                SELECT c.id, c.name, s.name, p.name FROM chapter c
                JOIN subject s ON s.id = c.subject_id
                LEFT JOIN chapter p ON p.id = c.parent_id ORDER BY c.id
            """)
            chapters = [
                {"id": r[0], "name": r[1], "subject": r[2], "parent": r[3]}
                for r in cur.fetchall()
            ]

            cur.execute("""
                SELECT k.id, k.name, s.name FROM knowledge_point k
                JOIN subject s ON s.id = k.subject_id ORDER BY k.id
            """)
            points = [
                {"id": r[0], "name": r[1], "subject": r[2]} for r in cur.fetchall()
            ]
            pid_name = {p["id"]: p["name"] for p in points}

            cur.execute("""
                SELECT w.id, s.name, c.name, e.name, w.title, w.my_answer,
                       w.correct_answer, w.source, w.occurred_at, w.image_path,
                       w.status, w.review_count
                FROM wrong_question w
                JOIN chapter c ON c.id = w.chapter_id
                JOIN subject s ON s.id = c.subject_id
                LEFT JOIN error_type e ON e.id = w.error_type_id
                ORDER BY w.id
            """)
            qrows = cur.fetchall()

            cur.execute(
                "SELECT question_id, point_id FROM question_tag ORDER BY question_id, point_id"
            )
            tags = {}
            for qid, pid in cur.fetchall():
                tags.setdefault(qid, []).append(pid)

            cur.execute("""
                SELECT question_id, reviewed_at, is_correct, status, interval_index
                FROM review_record ORDER BY question_id, reviewed_at, id
            """)
            reviews = {}
            for qid, at, ok, st, idx in cur.fetchall():
                reviews.setdefault(qid, []).append(
                    {
                        "reviewed_at": _d(at),
                        "is_correct": ok,
                        "status": st,
                        "interval_index": idx,
                    }
                )

            questions = []
            for r in qrows:
                qid = r[0]
                questions.append(
                    {
                        "id": qid,
                        "subject": r[1],
                        "chapter": r[2],
                        "error_type": r[3],
                        "title": r[4],
                        "my_answer": r[5],
                        "correct_answer": r[6],
                        "source": r[7],
                        "occurred_at": _d(r[8]),
                        "image_path": r[9],
                        "status": r[10],
                        "review_count": r[11],
                        "tags": [
                            pid_name[p] for p in tags.get(qid, []) if p in pid_name
                        ],
                        "reviews": reviews.get(qid, []),
                    }
                )

        data = {
            "version": 1,
            "subjects": subjects,
            "error_types": error_types,
            "chapters": chapters,
            "knowledge_points": points,
            "questions": questions,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return len(questions)
    finally:
        conn.close()


def import_json(path, dry_run=False):
    """按名称恢复；(标题, 日期) 相同的错题自动跳过。
    dry_run=True 时最后回滚，用于安全试导入。返回 (新增题数, 跳过题数)
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT title, occurred_at::text FROM wrong_question")
            existing = set(cur.fetchall())
            added = skipped = 0

            for q in data.get("questions", []):
                key = (q["title"], str(q.get("occurred_at", ""))[:10])
                if key in existing:
                    skipped += 1
                    continue

                subj_id = _ensure(
                    cur,
                    "SELECT id FROM subject WHERE name=%s",
                    (q["subject"],),
                    "INSERT INTO subject(name) VALUES(%s) RETURNING id",
                    (q["subject"],),
                )
                chap_id = _ensure(
                    cur,
                    "SELECT id FROM chapter WHERE name=%s AND subject_id=%s",
                    (q["chapter"], subj_id),
                    "INSERT INTO chapter(name, subject_id) VALUES(%s,%s) RETURNING id",
                    (q["chapter"], subj_id),
                )
                err_id = None
                if q.get("error_type"):
                    cur.execute(
                        "SELECT id FROM error_type WHERE name=%s", (q["error_type"],)
                    )
                    row = cur.fetchone()
                    err_id = row[0] if row else None

                cur.execute(
                    """
                    INSERT INTO wrong_question
                        (chapter_id, error_type_id, title, my_answer, correct_answer,
                         source, occurred_at, image_path, status, review_count)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
                """,
                    (
                        chap_id,
                        err_id,
                        q["title"],
                        q.get("my_answer"),
                        q["correct_answer"],
                        q.get("source"),
                        q.get("occurred_at"),
                        q.get("image_path"),
                        q.get("status", "未复习"),
                        q.get("review_count", 0),
                    ),
                )
                qid = cur.fetchone()[0]

                for pname in q.get("tags", []):
                    pid = _ensure(
                        cur,
                        "SELECT id FROM knowledge_point WHERE name=%s AND subject_id=%s",
                        (pname, subj_id),
                        "INSERT INTO knowledge_point(name, subject_id) VALUES(%s,%s) RETURNING id",
                        (pname, subj_id),
                    )
                    cur.execute(
                        "SELECT 1 FROM question_tag WHERE question_id=%s AND point_id=%s",
                        (qid, pid),
                    )
                    if not cur.fetchone():
                        cur.execute(
                            "INSERT INTO question_tag(question_id, point_id) VALUES(%s,%s)",
                            (qid, pid),
                        )

                for rv in q.get("reviews", []):
                    cur.execute(
                        """
                        INSERT INTO review_record
                            (question_id, reviewed_at, is_correct, status, interval_index)
                        VALUES (%s,%s,%s,%s,%s)
                    """,
                        (
                            qid,
                            rv["reviewed_at"],
                            rv["is_correct"],
                            rv["status"],
                            rv.get("interval_index", 0),
                        ),
                    )
                added += 1

            mastery_dao.recalculate_mastery(conn=conn)
        if dry_run:
            conn.rollback()
        else:
            conn.commit()
        return added, skipped
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


EXCEL_HEADERS = [
    "ID",
    "科目",
    "章节",
    "错因",
    "题目标题",
    "我的答案",
    "正确答案",
    "来源",
    "日期",
    "图片路径",
    "状态",
    "复习次数",
    "知识点标签",
]


def export_excel(path):
    """导出三个工作表：错题 / 复习记录 / 知识点。返回导出错题数"""
    conn = get_connection()
    try:
        wb = Workbook()
        ws = wb.active
        ws.title = "错题"
        ws.append(EXCEL_HEADERS)
        with conn.cursor() as cur:
            cur.execute("""
                SELECT w.id, s.name, c.name, e.name, w.title, w.my_answer,
                       w.correct_answer, w.source, w.occurred_at, w.image_path,
                       w.status, w.review_count
                FROM wrong_question w
                JOIN chapter c ON c.id = w.chapter_id
                JOIN subject s ON s.id = c.subject_id
                LEFT JOIN error_type e ON e.id = w.error_type_id
                ORDER BY w.id
            """)
            qrows = cur.fetchall()
            cur.execute("SELECT question_id, point_id FROM question_tag")
            tags = {}
            for qid, pid in cur.fetchall():
                tags.setdefault(qid, []).append(pid)
            cur.execute("SELECT id, name FROM knowledge_point ORDER BY id")
            pid_name = dict(cur.fetchall())

            for r in qrows:
                qid = r[0]
                tag_str = ";".join(
                    pid_name[p] for p in tags.get(qid, []) if p in pid_name
                )
                ws.append(
                    [
                        r[0],
                        r[1],
                        r[2],
                        r[3],
                        r[4],
                        r[5],
                        r[6],
                        r[7],
                        _d(r[8]),
                        r[9],
                        r[10],
                        r[11],
                        tag_str,
                    ]
                )

            ws2 = wb.create_sheet("复习记录")
            ws2.append(["ID", "错题ID", "复习时间", "是否正确", "状态", "间隔序号"])
            cur.execute("""
                SELECT id, question_id, reviewed_at, is_correct, status, interval_index
                FROM review_record ORDER BY id
            """)
            for r in cur.fetchall():
                ws2.append([r[0], r[1], _d(r[2]), r[3], r[4], r[5]])

            ws3 = wb.create_sheet("知识点")
            ws3.append(["ID", "名称", "所属科目"])
            cur.execute("""
                SELECT k.id, k.name, s.name FROM knowledge_point k
                JOIN subject s ON s.id = k.subject_id ORDER BY k.id
            """)
            for r in cur.fetchall():
                ws3.append(list(r))
        wb.save(path)
        return len(qrows)
    finally:
        conn.close()


def import_excel(path, dry_run=False):
    """读 Excel「错题」表 → 转成统一结构 → 复用 import_json 的事务与判重逻辑"""
    wb = load_workbook(path, data_only=True)
    ws = wb["错题"]
    headers = [c.value for c in ws[1]]
    questions = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if not any(row):
            continue
        d = dict(zip(headers, row))
        if not d.get("题目标题"):
            continue
        day = str(_d(d.get("日期")) or "")[:10] or date.today().isoformat()  # noqa: DTZ011
        raw_tags = str(d.get("知识点标签") or "").replace("，", ";")
        questions.append(
            {
                "subject": d.get("科目") or "未分类",
                "chapter": d.get("章节") or "未分类",
                "error_type": d.get("错因"),
                "title": d["题目标题"],
                "my_answer": d.get("我的答案") or "",
                "correct_answer": d.get("正确答案") or "",
                "source": d.get("来源") or "",
                "occurred_at": day,
                "image_path": d.get("图片路径") or "",
                "status": d.get("状态") or "未复习",
                "review_count": int(d.get("复习次数") or 0),
                "tags": [t.strip() for t in raw_tags.split(";") if t.strip()],
                "reviews": [],
            }
        )
    tmp = path + ".tmp.json"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "questions": questions}, f, ensure_ascii=False)
        return import_json(tmp, dry_run=dry_run)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
