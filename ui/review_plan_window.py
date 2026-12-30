# ui/review_plan_window.py —— 复习计划页：今日待复习提醒 + 间隔计划 + 快速复习（F07）
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dao import review_plan_dao, wrong_question_dao


class ReviewPlanWindow(QWidget):
    open_question_requested = Signal(int)  # 携带错题 id，通知主窗口跳转

    def __init__(self):
        super().__init__()
        self.resize(1100, 620)
        self.selected_id = None
        self.plan_rows = []

        self.due_label = QLabel("今日待复习：0 道")
        self.due_label.setStyleSheet("color:#d32f2f; font-weight:bold; font-size:12pt;")
        self.only_due = QCheckBox("只看待复习")
        btn_refresh = QPushButton("刷新")
        btn_correct = QPushButton("标记做对")
        btn_wrong = QPushButton("标记做错")
        btn_open = QPushButton("查看/编辑错题")

        bar = QHBoxLayout()
        bar.addWidget(self.due_label)
        bar.addStretch(1)
        bar.addWidget(self.only_due)
        bar.addWidget(btn_refresh)
        bar.addWidget(btn_correct)
        bar.addWidget(btn_wrong)
        bar.addWidget(btn_open)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            [
                "ID",
                "题目标题",
                "所属章节",
                "状态",
                "复习次数",
                "上次复习",
                "间隔天数",
                "下次复习",
                "是否到期",
            ]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.status = QLabel("就绪")

        root = QVBoxLayout()
        root.addLayout(bar)
        root.addWidget(self.table, 1)
        root.addWidget(self.status)
        self.setLayout(root)

        btn_refresh.clicked.connect(self.refresh)
        self.only_due.stateChanged.connect(self.refresh)
        btn_correct.clicked.connect(lambda: self.on_mark(True))
        btn_wrong.clicked.connect(lambda: self.on_mark(False))
        self.table.itemSelectionChanged.connect(self.on_select_row)
        btn_open.clicked.connect(self.open_question)
        self.table.cellDoubleClicked.connect(self.open_question)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        try:
            self.plan_rows = review_plan_dao.build_plan()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "加载复习计划失败", str(e))
            return
        due = sum(1 for r in self.plan_rows if r[8])
        self.due_label.setText(f"今日待复习：{due} 道")
        self.table.setRowCount(0)
        for row_data in self.plan_rows:
            if self.only_due.isChecked() and not row_data[8]:
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            qid, title, chapter, status, rcount, prev_at, days, next_date, is_due = (
                row_data
            )
            vals = [
                str(qid),
                title,
                chapter,
                status,
                str(rcount),
                prev_at.strftime("%Y-%m-%d %H:%M") if prev_at else "—",
                f"{days} 天" if days else "首次",
                next_date.strftime("%Y-%m-%d"),
                "待复习" if is_due else "未到期",
            ]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(v)
                self.table.setItem(row, c, item)
        self.status.setText(f"共 {len(self.plan_rows)} 道错题，今日到期 {due} 道")

    def on_select_row(self):
        items = self.table.selectedItems()
        if not items:
            return
        self.selected_id = int(self.table.item(items[0].row(), 0).text())

    def on_mark(self, is_correct):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一道错题")
            return
        status = "已掌握" if is_correct else "仍需巩固"
        try:
            wrong_question_dao.mark_review(self.selected_id, is_correct, status)
            self.refresh()
            self.status.setText(
                f"已记录复习：{'做对，间隔推进' if is_correct else '做错，间隔重置为 1 天'}"
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "复习失败", str(e))

    def open_question(self, _row=None, _col=None):
        """点击按钮或双击表格行 → 发出跳转信号，由 main.py 切页"""
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一道错题")
            return
        self.open_question_requested.emit(self.selected_id)
