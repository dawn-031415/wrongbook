# ui/similar_window.py —— F10 相似题推荐页：选题 → Jaccard Top5 → 解析详情
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dao import wrong_question_dao
from service import similarity


class SimilarWindow(QWidget):
    open_question_requested = Signal(int)  # 携带错题 id，通知主窗口跳转

    def __init__(self):
        super().__init__()
        self.resize(1100, 650)
        self.results = []

        self.q_combo = QComboBox()
        self.q_combo.setMinimumWidth(360)
        btn_recommend = QPushButton("推荐相似题")
        btn_open = QPushButton("查看原错题")

        self.status = QLabel("就绪")

        bar = QHBoxLayout()
        bar.addWidget(QLabel("选择错题："))
        bar.addWidget(self.q_combo, 1)
        bar.addWidget(btn_recommend)
        bar.addWidget(self.status)
        bar.addWidget(btn_open)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["来源", "ID", "题目标题", "答案/解析（摘要）", "相似度", "重合标签数"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)

        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setPlaceholderText("点击表格中一条推荐结果，查看完整答案/解析")

        root = QVBoxLayout()
        root.addLayout(bar)
        root.addWidget(self.table, 2)
        root.addWidget(QLabel("解析详情"))
        root.addWidget(self.detail, 1)
        self.setLayout(root)

        btn_recommend.clicked.connect(self.on_recommend)
        self.q_combo.currentIndexChanged.connect(self.on_recommend)  # 切换即自动推荐
        self.table.itemSelectionChanged.connect(self.on_select_row)
        btn_open.clicked.connect(self.open_question)
        self.table.cellDoubleClicked.connect(self.open_question)

    def showEvent(self, event):
        """切到本页时刷新错题下拉，避免漏掉刚录入的新错题"""
        super().showEvent(event)
        self.load_questions()

    def load_questions(self):
        keep = self.q_combo.currentData()
        self.q_combo.blockSignals(True)
        self.q_combo.clear()
        for r in wrong_question_dao.list_all():
            self.q_combo.addItem(f"{r[0]} - {r[2]}", r[0])
        idx = self.q_combo.findData(keep)
        self.q_combo.setCurrentIndex(max(idx, 0))
        self.q_combo.blockSignals(False)
        self.on_recommend()

    def on_recommend(self):
        qid = self.q_combo.currentData()
        if qid is None:
            return
        try:
            self.results = similarity.recommend(qid)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "推荐失败", str(e))
            return
        self.table.setRowCount(0)
        for r in self.results:
            i = self.table.rowCount()
            self.table.insertRow(i)
            summary = (r[3] or "").replace("\n", " ")
            vals = [
                r[0],
                str(r[1]),
                r[2],
                summary[:60] + ("…" if len(summary) > 60 else ""),
                f"{r[4]:.2f}",
                str(r[5]),
            ]
            for c, v in enumerate(vals):
                self.table.setItem(i, c, QTableWidgetItem(v))
        self.status.setText(f"共推荐 {len(self.results)} 条")
        self.detail.clear()

    def on_select_row(self):
        items = self.table.selectedItems()
        if not items:
            return
        r = self.results[items[0].row()]
        self.detail.setPlainText(
            f"来源：{r[0]}　ID：{r[1]}　相似度：{r[4]:.2f}　重合标签数：{r[5]}\n\n"
            f"题目：{r[2]}\n\n答案/解析：{r[3] or '（无）'}"
        )

    def open_question(self, _row=None, _col=None):
        """只跳转「同标签错题」；题库题的 ID 属于另一张表，不能直接当错题 ID 用"""
        items = self.table.selectedItems()
        if not items:
            QMessageBox.warning(self, "提示", "请先点击表格中的一条推荐结果")
            return
        row = items[0].row()
        source = self.table.item(row, 0).text()
        if source != "同标签错题":
            QMessageBox.information(
                self, "提示", "该条来自外部题库，不是本系统的错题，无法跳转编辑"
            )
            return
        qid = int(self.table.item(row, 1).text())
        self.open_question_requested.emit(qid)
