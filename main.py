# main.py —— 程序入口：主窗口 + 标签页
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget

from ui.analysis_window import AnalysisWindow
from ui.chapter_window import ChapterWindow
from ui.io_window import IoWindow
from ui.knowledge_point_window import KnowledgePointWindow
from ui.review_plan_window import ReviewPlanWindow
from ui.similar_window import SimilarWindow
from ui.subject_window import SubjectWindow
from ui.user_window import UserWindow
from ui.wrong_question_window import WrongQuestionWindow

app = QApplication(sys.argv)
style_file = Path(__file__).with_name("style.qss")
app.setStyleSheet(style_file.read_text(encoding="utf-8"))
main = QMainWindow()
main.setWindowTitle("错题本与知识点薄弱分析系统")

tabs = QTabWidget()
user_window = UserWindow()
subject_window = SubjectWindow()
chapter_window = ChapterWindow()
wq_window = WrongQuestionWindow()
kp_window = KnowledgePointWindow()
analysis_window = AnalysisWindow()
plan_window = ReviewPlanWindow()
similar_window = SimilarWindow()
io_window = IoWindow()

tabs.addTab(user_window, "用户管理")
tabs.addTab(subject_window, "科目管理")
tabs.addTab(chapter_window, "章节管理")
tabs.addTab(wq_window, "错题录入")
tabs.addTab(kp_window, "知识点管理")
tabs.addTab(analysis_window, "统计分析")
tabs.addTab(plan_window, "复习计划")
tabs.addTab(similar_window, "相似题推荐")
tabs.addTab(io_window, "导入导出")


def jump_to_question(question_id):
    """复习计划 → 切到错题录入页并定位回填指定错题"""
    tabs.setCurrentWidget(wq_window)
    wq_window.load_question(question_id)


plan_window.open_question_requested.connect(jump_to_question)
similar_window.open_question_requested.connect(jump_to_question)
main.setCentralWidget(tabs)


main.showMaximized()  # 中央控件装配完成后再最大化，避免启动后仍是小窗口
sys.exit(app.exec())
