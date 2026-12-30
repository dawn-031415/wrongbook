# ui/knowledge_point_window.py —— 知识点管理窗口
import psycopg2.errors
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dao import knowledge_point_dao, subject_dao


class KnowledgePointWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.selected_id = None
        self.rows = []  # 保存表格对应的完整 6 列数据，供点击行时回填

        """新增控件"""
        self.subject_combo = QComboBox()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("请输入知识点名称")
        self.prereq_combo = QComboBox()
        self.status = QLabel("就绪")

        """表格配置"""
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "知识点", "所属科目", "前置知识"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        """按钮布局"""
        btn_add = QPushButton("新增")
        btn_update = QPushButton("修改")
        btn_delete = QPushButton("删除")
        btn_refresh = QPushButton("刷新")
        btn_clear = QPushButton("取消选择")

        """表单布局"""
        form = QHBoxLayout()
        form.addWidget(QLabel("所属科目"))
        form.addWidget(self.subject_combo)
        form.addWidget(QLabel("知识点名称"))
        form.addWidget(self.name_edit)
        form.addWidget(QLabel("前置知识"))
        form.addWidget(self.prereq_combo)

        bar = QHBoxLayout()
        for b in (btn_add, btn_update, btn_delete, btn_refresh, btn_clear):
            bar.addWidget(b)

        """主布局"""
        root = QVBoxLayout()
        root.addLayout(form)
        root.addLayout(bar)
        root.addWidget(self.table)
        root.addWidget(self.status)
        self.setLayout(root)

        """信号与槽（事件绑定）"""
        btn_add.clicked.connect(self.on_add)
        btn_update.clicked.connect(self.on_update)
        btn_delete.clicked.connect(self.on_delete)
        btn_refresh.clicked.connect(self.load_data)
        btn_refresh.clicked.connect(self.refresh_all)
        btn_clear.clicked.connect(self.on_clear_selection)
        self.table.cellClicked.connect(self.on_select_row)
        self.subject_combo.currentIndexChanged.connect(self.on_subject_changed)

        """初始化顺序"""
        self.load_subjects()
        self.load_data()

    def load_subjects(self):
        """填充科目下拉：显示名字，userData 存 id"""
        self.subject_combo.blockSignals(True)  # 填充期间暂不触发联动
        self.subject_combo.clear()
        for r in subject_dao.list_all():
            self.subject_combo.addItem(r[1], r[0])  # 显示 r[1]，藏 r[0]
        self.subject_combo.blockSignals(False)
        self.on_subject_changed()

    def on_subject_changed(self):
        """科目变了 → 前置知识下拉只列该科目下的知识点"""
        self.load_prereqs()

    def load_prereqs(self, exclude_id=None):
        self.prereq_combo.clear()
        self.prereq_combo.addItem("（无前置知识）", None)
        sid = self.subject_combo.currentData()
        if sid is None:
            return
        if exclude_id is None:
            exclude_id = self.selected_id  # 修改时排除自己，新增时传 None
        for pid, pname in knowledge_point_dao.list_by_subject(sid, exclude_id):
            self.prereq_combo.addItem(pname, pid)

    def load_data(self):
        try:
            self.rows = knowledge_point_dao.list_all()
            self.table.setRowCount(0)
            for r in self.rows:
                i = self.table.rowCount()
                self.table.insertRow(i)
                show = [str(r[0]), r[1], r[2], r[3] or "（无前置）"]
                for c, val in enumerate(show):
                    self.table.setItem(i, c, QTableWidgetItem(val))
            self.status.setText(f"共 {len(self.rows)} 条知识点记录")
        except Exception as e:
            QMessageBox.critical(self, "查询失败", str(e))

    def on_select_row(self, row, _col):
        """点击行回填；顺序：先切科目，再重建前置知识列表，最后设前置知识"""
        r = self.rows[row]
        self.selected_id = r[0]
        self.name_edit.setText(r[1])
        idx = self.subject_combo.findData(r[4])
        self.subject_combo.setCurrentIndex(max(idx, 0))
        self.load_prereqs(exclude_id=r[0])  # 修改时不能把自己选成前置知识
        if r[5] is None:
            self.prereq_combo.setCurrentIndex(0)
        else:
            pidx = self.prereq_combo.findData(r[5])
            self.prereq_combo.setCurrentIndex(max(pidx, 0))
        self.status.setText(f"已选中 ID={self.selected_id}，可修改或删除")

    def on_add(self):
        name = self.name_edit.text().strip()
        sid = self.subject_combo.currentData()
        if not name or sid is None:
            QMessageBox.warning(self, "提示", "请填写知识点名称并选择所属科目")
            return
        try:
            new_id = knowledge_point_dao.insert(
                name, sid, self.prereq_combo.currentData()
            )
            self.selected_id = None
            self.name_edit.clear()
            self.table.clearSelection()
            self.status.setText(f"新增成功，ID={new_id}")
            self.load_data()
            self.load_prereqs()  # 新增后刷新前置知识列表，避免新知识点无法选为前置
        except Exception as e:
            QMessageBox.critical(self, "新增失败", str(e))

    def on_update(self):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        name = self.name_edit.text().strip()
        sid = self.subject_combo.currentData()
        if not name or sid is None:
            QMessageBox.warning(self, "提示", "请填写知识点名称并选择所属科目")
            return
        try:
            knowledge_point_dao.update(
                self.selected_id, name, sid, self.prereq_combo.currentData()
            )
            self.selected_id = None
            self.name_edit.clear()
            self.table.clearSelection()
            self.status.setText("修改成功")
            self.load_data()
            self.load_prereqs()  # 名称或前置关系改动后同步下拉
        except Exception as e:
            QMessageBox.critical(self, "修改失败", str(e))

    def on_delete(self):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            knowledge_point_dao.delete(self.selected_id)
            self.selected_id = None
            self.name_edit.clear()
            self.table.clearSelection()
            self.status.setText("删除成功")
            self.load_data()
            self.load_prereqs()
        except psycopg2.errors.ForeignKeyViolation:
            QMessageBox.warning(
                self,
                "删除失败",
                "该知识点是其他知识点的前置，或已被错题标签引用，请先解除引用",
            )
        except Exception as e:
            QMessageBox.critical(self, "删除失败", str(e))

    def refresh_all(self):
        """刷新所有下拉列表和表格数据"""
        self.load_data()
        self.load_prereqs()

    def on_clear_selection(self):
        """取消选择，清空输入框和表格选中行"""
        self.selected_id = None
        self.name_edit.clear()
        self.table.clearSelection()
        self.load_prereqs()
        self.status.setText("已回到新增模式")
