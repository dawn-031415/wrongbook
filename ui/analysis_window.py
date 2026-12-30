# ui/analysis_window.py —— 统计分析页：掌握度雷达图 + 复习记录流水 + 掌握变化曲线（F08 / F09）
import os

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dao import mastery_dao

_FONT_PATH = next(
    (
        p
        for p in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf")
        if os.path.exists(p)
    ),
    None,
)


class AnalysisWindow(QWidget):
    FONT = FontProperties(fname=_FONT_PATH) if _FONT_PATH else FontProperties()

    # --------- 初始化界面 ----------
    def __init__(self):
        super().__init__()
        # 基本状态
        self.resize(1200, 760)
        self.selected_point_id = None
        self.mastery_rows = []

        # 顶部：刷新按钮 + 状态
        btn_refresh = QPushButton("刷新统计")
        self.subject_combo = QComboBox()
        self.status = QLabel("就绪")
        bar = QHBoxLayout()
        bar.addWidget(QLabel("学科："))
        bar.addWidget(self.subject_combo)
        bar.addWidget(btn_refresh)
        bar.addStretch(1)
        bar.addWidget(self.status)

        # 左侧：掌握度表 + 雷达图
        self.t_mastery = QTableWidget(0, 7)
        self.t_mastery.setHorizontalHeaderLabels(
            ["ID", "知识点", "所属科目", "掌握度", "复习次数", "正确次数", "最近复习"]
        )
        self.t_mastery.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.t_mastery.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.t_mastery.horizontalHeader().setStretchLastSection(True)
        self.t_mastery.setColumnWidth(2, 170)
        self.radar_canvas = FigureCanvasQTAgg(Figure(figsize=(5.2, 3.8), dpi=100))
        left = QVBoxLayout()
        left.addWidget(QLabel("知识点掌握度（升序，越靠前越薄弱；点击某行看变化曲线）"))
        left.addWidget(self.t_mastery, 2)
        left.addWidget(self.radar_canvas, 3)

        # 右侧：复习记录流水 + 掌握变化曲线
        self.t_records = QTableWidget(0, 7)
        self.t_records.setHorizontalHeaderLabels(
            ["ID", "错题ID", "题目标题", "结果", "状态", "复习时间", "间隔序号"]
        )
        self.t_records.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.t_records.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.t_records.horizontalHeader().setStretchLastSection(True)
        self.trend_canvas = FigureCanvasQTAgg(Figure(figsize=(5.2, 3.8), dpi=100))
        right = QVBoxLayout()
        right.addWidget(QLabel("复习记录流水（F09，按时间倒序）"))
        right.addWidget(self.t_records, 2)
        right.addWidget(self.trend_canvas, 3)

        # ---------- 主布局 ----------
        splitter = QSplitter(Qt.Orientation.Horizontal)
        lw, rw = QWidget(), QWidget()
        lw.setLayout(left)
        rw.setLayout(right)
        splitter.addWidget(lw)
        splitter.addWidget(rw)

        # 主布局：顶部 + 左右分割
        root = QVBoxLayout()
        root.addLayout(bar)
        root.addWidget(splitter, 1)
        self.setLayout(root)

        # ---------- 信号绑定 ----------
        self._load_subjects()
        btn_refresh.clicked.connect(self.refresh)
        self.subject_combo.currentIndexChanged.connect(self.refresh)
        self.t_mastery.itemSelectionChanged.connect(self.on_mastery_selected)

    def _load_subjects(self):
        """填充学科下拉；addItem(显示文本, id)，与章节/知识点页一致"""
        self.subject_combo.addItem("全部科目", None)
        for sid, name in mastery_dao.list_subjects():
            self.subject_combo.addItem(name, sid)

    # ---------- 刷新入口 ----------
    def showEvent(self, event):
        """每次切回本标签页自动刷新，保证复习后数据不过期"""
        super().showEvent(event)
        self.refresh()

    # ---------- 刷新统计 ----------
    def refresh(self):
        sid = self.subject_combo.currentData()  # None 表示全部科目
        try:
            self.mastery_rows = mastery_dao.list_mastery(sid)
            recs = mastery_dao.list_review_records(sid)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "统计加载失败", str(e))
            return

        self.t_mastery.setRowCount(0)
        for r in self.mastery_rows:
            row = self.t_mastery.rowCount()
            self.t_mastery.insertRow(row)
            vals = [
                str(r[0]),
                r[1],
                r[2],
                f"{float(r[3]):.2f}",
                str(r[4]),
                str(r[5]),
                r[6].strftime("%Y-%m-%d %H:%M") if r[6] else "—",
            ]
            for c, v in enumerate(vals):
                self.t_mastery.setItem(row, c, QTableWidgetItem(v))

        self.t_records.setRowCount(0)
        for r in recs:
            row = self.t_records.rowCount()
            self.t_records.insertRow(row)
            vals = [
                str(r[0]),
                str(r[1]),
                r[2],
                "正确" if r[3] else "错误",
                r[4],
                r[5].strftime("%Y-%m-%d %H:%M"),
                str(r[6]),
            ]
            for c, v in enumerate(vals):
                self.t_records.setItem(row, c, QTableWidgetItem(v))

        self._draw_radar()
        if self.mastery_rows:
            keep = self.selected_point_id
            idx = next((i for i, r in enumerate(self.mastery_rows) if r[0] == keep), 0)
            self.selected_point_id = self.mastery_rows[idx][0]
            self.t_mastery.blockSignals(True)  # 防止 selectRow 重复触发绘图
            self.t_mastery.selectRow(idx)
            self.t_mastery.blockSignals(False)
            self._draw_trend(self.selected_point_id)
        else:
            self._draw_trend(None)
        scope = self.subject_combo.currentText()
        self.status.setText(
            f"【{scope}】{len(self.mastery_rows)} 个知识点已计算掌握度，{len(recs)} 条复习记录"
        )

    # ---------- 掌握度雷达图（F08） ----------
    def _draw_radar(self):
        fig = self.radar_canvas.figure
        fig.clear()
        top = self.mastery_rows[:8]  # 只画最薄弱的前 8 个
        if len(top) < 3:
            # 不足 3 个顶点时雷达图会退化成一条直线，改用条形图
            ax = fig.add_subplot(111)
            names = [r[1] for r in top][::-1]
            vals = [float(r[3]) for r in top][::-1]
            ax.barh(names, vals, color="#e07b39")
            ax.set_xlim(0, 100)
            ax.set_xlabel("掌握度（0~100）", fontproperties=self.FONT)
            ax.set_title(
                "掌握度条形图（≥3 个知识点自动切换雷达图）", fontproperties=self.FONT
            )
            for lbl in ax.get_yticklabels():
                lbl.set_fontproperties(self.FONT)
        else:
            ax = fig.add_subplot(111, polar=True)
            angles = np.linspace(0, 2 * np.pi, len(top), endpoint=False).tolist()
            vals = [float(r[3]) for r in top]
            ax.plot(angles + angles[:1], vals + vals[:1], color="#d32f2f", linewidth=2)
            ax.fill(angles + angles[:1], vals + vals[:1], color="#d32f2f", alpha=0.2)
            ax.set_xticks(angles)
            ax.set_xticklabels([r[1] for r in top], fontproperties=self.FONT)
            ax.set_ylim(0, 100)
            ax.set_title(
                "知识点掌握度雷达图（前 8 个薄弱点）", fontproperties=self.FONT, pad=18
            )
        self.radar_canvas.draw()

    # ---------- 掌握变化曲线（F09） ----------
    def _draw_trend(self, point_id):
        fig = self.trend_canvas.figure
        fig.clear()
        ax = fig.add_subplot(111)
        _times, scores = mastery_dao.mastery_history(point_id) if point_id else ([], [])
        if not scores:
            ax.text(
                0.5,
                0.5,
                "该知识点暂无复习记录",
                ha="center",
                va="center",
                fontproperties=self.FONT,
            )
            ax.axis("off")
        else:
            xs = list(range(1, len(scores) + 1))
            ax.plot(xs, scores, marker="o", color="#2e7d32", linewidth=2)
            for x, y in zip(xs, scores):
                ax.annotate(
                    f"{y:.1f}",
                    (x, y),
                    textcoords="offset points",
                    xytext=(0, 6),
                    ha="center",
                    fontsize=8,
                )
            name = next(
                (r[1] for r in self.mastery_rows if r[0] == point_id),
                f"知识点 {point_id}",
            )
            ax.set_title(f"掌握变化曲线：{name}", fontproperties=self.FONT)
            ax.set_xlabel("第几次复习", fontproperties=self.FONT)
            ax.set_ylabel("掌握度", fontproperties=self.FONT)
            ax.set_ylim(0, 105)
            ax.grid(True, alpha=0.3)
        self.trend_canvas.draw()

    # ---------- 掌握度表行选中 ----------
    def on_mastery_selected(self):
        items = self.t_mastery.selectedItems()
        if not items:
            return
        self.selected_point_id = int(self.t_mastery.item(items[0].row(), 0).text())
        self._draw_trend(self.selected_point_id)
