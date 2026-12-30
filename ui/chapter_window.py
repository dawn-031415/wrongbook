# ui/chapter_window.py —— 章节管理窗口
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

from dao import chapter_dao, subject_dao


class ChapterWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.selected_id = None
        self.rows = []  # 保存表格对应的完整 6 列数据，供点击行时回填

        """新增控件"""
        self.subject_combo = QComboBox()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("请输入章节名称")
        self.parent_combo = QComboBox()
        self.status = QLabel("就绪")

        """表格配置"""
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["ID", "章节名称", "所属科目", "父章节"])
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
        form.addWidget(QLabel("章节名称"))
        form.addWidget(self.name_edit)
        form.addWidget(QLabel("父章节"))
        form.addWidget(self.parent_combo)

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
            self.subject_combo.addItem(r[1], r[0])  # ① 存：显示 r[1]，藏 r[0]
        self.subject_combo.blockSignals(False)
        self.on_subject_changed()

    def on_subject_changed(self):
        """科目变了 → 父章节下拉只列该科目下的章节"""
        self.load_parents()

    def load_parents(self, exclude_id=None):
        self.parent_combo.clear()
        self.parent_combo.addItem("（无，顶级章节）", None)
        sid = self.subject_combo.currentData()  # ② 取：拿隐藏的 ID
        if sid is None:
            return
        if exclude_id is None:
            exclude_id = self.selected_id  # 修改时排除自己，新增时传 None
        for cid, cname in chapter_dao.list_by_subject(sid, exclude_id):
            self.parent_combo.addItem(cname, cid)

    def load_data(self):
        try:
            self.rows = chapter_dao.list_all()
            self.table.setRowCount(0)
            for r in self.rows:
                i = self.table.rowCount()
                self.table.insertRow(i)
                show = [str(r[0]), r[1], r[2], r[3] or "（顶级）"]
                for c, val in enumerate(show):
                    self.table.setItem(i, c, QTableWidgetItem(val))
            self.status.setText(f"共 {len(self.rows)} 条章节记录")
        except Exception as e:
            QMessageBox.critical(self, "查询失败", str(e))

    def on_select_row(self, row, _col):
        """点击行回填；顺序：先切科目，再重建父章节列表，最后设父章节"""
        r = self.rows[row]
        self.selected_id = r[0]
        self.name_edit.setText(r[1])
        idx = self.subject_combo.findData(r[4])  # ③ 反查：根据 ID 找索引
        self.subject_combo.setCurrentIndex(max(idx, 0))  # ④ 选中它
        self.load_parents(exclude_id=r[0])  # 修改时不能把自己选成父章节
        if r[5] is None:
            self.parent_combo.setCurrentIndex(0)
        else:
            pidx = self.parent_combo.findData(r[5])
            self.parent_combo.setCurrentIndex(max(pidx, 0))
        self.status.setText(f"已选中 ID={self.selected_id}，可修改或删除")

    def on_add(self):
        name = self.name_edit.text().strip()
        sid = self.subject_combo.currentData()
        if not name or sid is None:
            QMessageBox.warning(self, "提示", "请填写章节名称并选择所属科目")
            return
        try:
            new_id = chapter_dao.insert(name, sid, self.parent_combo.currentData())
            self.selected_id = None
            self.name_edit.clear()
            self.table.clearSelection()
            self.status.setText(f"新增成功，ID={new_id}")
            self.load_data()
            self.load_parents()  # 新增后刷新父章节列表，避免新增的顶级章节无法选为父章节
        except Exception as e:
            QMessageBox.critical(self, "新增失败", str(e))

    def on_update(self):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        name = self.name_edit.text().strip()
        sid = self.subject_combo.currentData()
        if not name or sid is None:
            QMessageBox.warning(self, "提示", "请填写章节名称并选择所属科目")
            return
        try:
            chapter_dao.update(
                self.selected_id, name, sid, self.parent_combo.currentData()
            )
            self.selected_id = None
            self.name_edit.clear()
            self.table.clearSelection()
            self.status.setText("修改成功")
            self.load_data()
        except Exception as e:
            QMessageBox.critical(self, "修改失败", str(e))

    def on_delete(self):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            chapter_dao.delete(self.selected_id)
            self.selected_id = None
            self.name_edit.clear()
            self.table.clearSelection()
            self.status.setText("删除成功")
            self.load_data()
        except psycopg2.errors.ForeignKeyViolation:
            QMessageBox.warning(
                self, "删除失败", "该章节下还有子章节或错题，请先删除子记录"
            )
        except Exception as e:
            QMessageBox.critical(self, "删除失败", str(e))

    def refresh_all(self):
        """刷新所有下拉列表和表格数据"""
        self.load_data()
        self.load_parents()

    def on_clear_selection(self):
        """取消选择，清空输入框和表格选中行"""
        self.selected_id = None
        self.name_edit.clear()
        self.table.clearSelection()
        self.load_parents()
        self.status.setText("已回到新增模式")
