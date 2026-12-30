# tests/test_dao.py —— DAO / Service 层单元测试（依赖已建好的 openGauss 数据库）
"""运行：uv run python -m unittest discover -s tests -v
覆盖 F01～F12 的核心数据链路；所有测试均自行清理新增数据或使用 dry_run，不污染业务表。
"""

import os
import tempfile
import time
import unittest
from datetime import datetime

import psycopg2.errors

from dao import mastery_dao, review_plan_dao, subject_dao, wrong_question_dao
from db import get_connection
from service import analyzer, io_service, similarity


def _sample_fixture():
    """从已有基础数据中取一组可用的 chapter_id / error_type_id / point_ids"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, subject_id FROM chapter ORDER BY id LIMIT 1")
            ch = cur.fetchone()
            cur.execute("SELECT id FROM error_type ORDER BY id LIMIT 1")
            et = cur.fetchone()
            cur.execute("SELECT id FROM knowledge_point ORDER BY id LIMIT 2")
            pts = [r[0] for r in cur.fetchall()]
        return (ch[0] if ch else None, et[0] if et else None, pts)
    finally:
        conn.close()


class TestDaoBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chapter_id, cls.error_type_id, cls.point_ids = _sample_fixture()

    def test_01_connection_and_schema(self):
        """连接可用，且 11 张业务表与 7 个索引均已建立"""
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema='gaussdb' ORDER BY table_name"
                )
                tables = {r[0] for r in cur.fetchall()}
                cur.execute(
                    "SELECT indexname FROM pg_indexes "
                    "WHERE schemaname='gaussdb' ORDER BY indexname"
                )
                indexes = {r[0] for r in cur.fetchall()}
        finally:
            conn.close()
        expected = {
            "sys_user",
            "subject",
            "error_type",
            "chapter",
            "knowledge_point",
            "wrong_question",
            "question_tag",
            "review_record",
            "mastery",
            "similar_question",
            "similar_question_tag",
        }
        self.assertTrue(expected.issubset(tables), f"缺少表：{expected - tables}")
        expected_idx = {
            "idx_wrong_question_occurred_at",
            "idx_question_tag_point_id",
            "idx_review_record_qid_time",
            "idx_chapter_subject",
            "idx_wrong_chapter",
            "idx_wrong_error",
            "idx_similar_point",
        }
        self.assertTrue(
            expected_idx.issubset(indexes), f"缺少索引：{expected_idx - indexes}"
        )

    def test_02_subject_unique_violation(self):
        """科目名唯一约束冲突时抛出 UniqueViolation，供 UI 层转成友好提示"""
        name = "单元测试科目_" + str(int(time.time() * 1000))
        sid = None
        try:
            sid = subject_dao.insert(name)
            with self.assertRaises(psycopg2.errors.UniqueViolation):
                subject_dao.insert(name)
        finally:
            if sid is not None:
                subject_dao.delete(sid)

    @unittest.skipUnless(
        bool(_sample_fixture()[0] and _sample_fixture()[1] and _sample_fixture()[2]),
        "缺少 chapter / error_type / knowledge_point 基础数据",
    )
    def test_03_wrong_question_tag_transaction(self):
        """错题与知识点标签同事务写入、覆盖式更新、按标签筛选无重复行"""
        chapter_id, error_type_id, point_ids = (
            self.chapter_id,
            self.error_type_id,
            self.point_ids,
        )
        data = {
            "chapter_id": chapter_id,
            "error_type_id": error_type_id,
            "title": "单元测试错题_" + str(int(time.time() * 1000)),
            "my_answer": "A",
            "correct_answer": "B",
            "source": "单元测试",
            "occurred_at": "2026-12-26",
            "image_path": None,
            "status": "仍需巩固",
        }
        qid = None
        try:
            qid = wrong_question_dao.insert(data, point_ids)
            self.assertEqual(
                sorted(wrong_question_dao.list_tags(qid)), sorted(point_ids)
            )

            rows = wrong_question_dao.search({"point_id": point_ids[0]})
            hit = [r for r in rows if r[0] == qid]
            self.assertEqual(len(hit), 1, "EXISTS 写法不应因多标签产生重复行")

            # 覆盖式重写标签集合
            new_points = point_ids[1:]
            wrong_question_dao.update(qid, data, new_points)
            self.assertEqual(
                sorted(wrong_question_dao.list_tags(qid)), sorted(new_points)
            )

            # 日历统计按日期去重聚合（d 为 datetime.date 对象）
            stats = {str(d): cnt for d, cnt in wrong_question_dao.count_by_date()}
            self.assertGreaterEqual(stats.get(data["occurred_at"], 0), 1)
        finally:
            if qid is not None:
                wrong_question_dao.delete(qid)
            self.assertEqual(wrong_question_dao.list_tags(qid), [])

    def test_04_search_parameter_binding(self):
        """动态 WHERE 条件与参数化绑定：空条件与极端日期均安全返回"""
        self.assertIsInstance(wrong_question_dao.search({}), list)
        self.assertEqual(wrong_question_dao.search({"date_from": "2099-01-01"}), [])


class TestAdvancedFeatures(unittest.TestCase):
    """F07～F12 进阶与创新功能：全部只读或 dry_run，不修改业务数据"""

    def test_05_review_plan_intervals(self):
        """F07 艾宾浩斯复习计划：每条错题一行，到期数与 build_plan 一致"""
        plan = review_plan_dao.build_plan()
        questions = wrong_question_dao.list_all()
        self.assertEqual(len(plan), len(questions))
        self.assertEqual(review_plan_dao.due_count(), sum(1 for r in plan if r[8]))
        for row in plan:
            self.assertEqual(len(row), 9)
            self.assertIn(row[6], [0] + review_plan_dao.INTERVALS)

    def test_06_mastery_formula_and_history(self):
        """F08/F09 掌握度公式与变化曲线数据"""
        empty = mastery_dao.compute_score([])
        self.assertEqual(empty, (0.0, 0, 0, None))
        now = datetime(2026, 12, 29, 10, 0, 0)
        recs = [(True, now), (False, now), (True, now)]
        score, cnt, correct, last = mastery_dao.compute_score(recs, now=now)
        # 100 * (0.5 * 2/3 + 0.2 * 3/5 + 0.2 * 1 + 0.1) = 75.33
        self.assertEqual((score, cnt, correct), (75.33, 3, 2))
        self.assertEqual(last, now)
        for row in mastery_dao.list_mastery():
            self.assertGreaterEqual(float(row[3]), 0.0)
            self.assertLessEqual(float(row[3]), 100.0)
            times, scores = mastery_dao.mastery_history(row[0])
            self.assertEqual(len(times), len(scores))

    def test_07_similarity_jaccard_and_recommend(self):
        """F10 Jaccard 相似度与推荐排序"""
        self.assertEqual(similarity.jaccard(set(), {1}), 0.0)
        self.assertEqual(similarity.jaccard({1, 2}, {1, 2}), 1.0)
        self.assertEqual(similarity.jaccard({1, 2}, {2, 3}), 1 / 3)
        questions = wrong_question_dao.list_all()
        if questions:
            recs = similarity.recommend(questions[0][0])
            self.assertIsInstance(recs, list)
            for r in recs:
                self.assertIn(r[0], ("题库", "同标签错题"))
                self.assertGreater(r[4], 0.0)
            scores = [r[4] for r in recs]
            self.assertEqual(scores, sorted(scores, reverse=True))

    def test_08_import_export_dry_run(self):
        """F11 JSON / Excel 导出与 dry_run 导入校验（不写库）"""
        with tempfile.TemporaryDirectory() as tmp:
            jpath = os.path.join(tmp, "backup.json")
            xpath = os.path.join(tmp, "backup.xlsx")
            io_service.export_json(jpath)
            io_service.export_excel(xpath)
            self.assertGreater(os.path.getsize(jpath), 0)
            self.assertGreater(os.path.getsize(xpath), 0)
            rj = io_service.import_json(jpath, dry_run=True)
            rx = io_service.import_excel(xpath, dry_run=True)
            self.assertIsInstance(rj, tuple) and len(rj) == 2
            self.assertIsInstance(rx, tuple) and len(rx) == 2
            self.assertEqual(rj[0], 0)  # dry_run 不新增记录
            self.assertEqual(rx[0], 0)

    def test_09_f12_analyzer_rules(self):
        """F12 规则引擎：关键词命中优先，未命中且未作答才归「不会做」"""
        cases = [
            ("极限概念混淆", "", "概念不清"),
            ("小数点点错", "算错了", "计算失误"),
            ("看错单位", "", "审题错误"),
            ("导数题", "", "不会做"),
            ("积分题", "不会", "不会做"),
            ("导数题", "步骤写了一半", "其他"),
        ]
        for title, my_answer, expected in cases:
            name, hit, advice = analyzer.analyze(title, my_answer, "参考答案")
            self.assertEqual(name, expected, f"{title}/{my_answer} 误判为 {name}")
            self.assertTrue(hit and advice)


if __name__ == "__main__":
    unittest.main()
