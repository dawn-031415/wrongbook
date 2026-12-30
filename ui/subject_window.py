# ui/subject_window.py —— 科目管理窗口
import psycopg2.errors
from PySide6.QtWidgets import (
    QAbstractItemView,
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

from dao import subject_dao


class SubjectWindow(QWidget):
    """科目管理窗口搭建"""

    def __init__(self):
        """窗口基础设置"""
        super().__init__()
        self.setWindowTitle("错题本 · 科目管理")
        self.resize(560, 380)
        self.selected_id = None  # 当前选中行的科目 id

        """ 输入控件"""
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("请输入科目名称")

        self.status = QLabel("就绪")

        """表格配置"""
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["ID", "科目名称", "创建时间"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )  # 选中一整行
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )  # 表格只读，禁止双击编辑

        """按钮布局"""
        btn_add = QPushButton("新增")
        btn_update = QPushButton("修改")
        btn_delete = QPushButton("删除")
        btn_refresh = QPushButton("刷新")

        """表单布局"""
        form = QHBoxLayout()  # 第一行：科目名称输入框
        form.addWidget(QLabel("科目名称"))
        form.addWidget(self.name_edit)

        bar = QHBoxLayout()  # 第二行：4 个按钮
        for b in (btn_add, btn_update, btn_delete, btn_refresh):
            bar.addWidget(b)

        root = QVBoxLayout()  # 主布局：垂直堆叠
        root.addLayout(form)
        root.addLayout(bar)
        root.addWidget(self.table)
        root.addWidget(self.status)
        self.setLayout(root)

        """信号与槽（事件绑定）"""
        btn_add.clicked.connect(
            self.on_add
        )  # 控件发生某事时发出信号，connect 把信号接到一个 Python 函数上，函数被自动调用。
        btn_update.clicked.connect(self.on_update)
        btn_delete.clicked.connect(self.on_delete)
        btn_refresh.clicked.connect(self.load_data)
        self.table.cellClicked.connect(self.on_select_row)

        self.load_data()

    def load_data(self):  # 刷新表格数据
        try:
            rows = subject_dao.list_all()
            self.table.setRowCount(0)
            for r in rows:
                i = self.table.rowCount()
                self.table.insertRow(i)
                for c, val in enumerate(r):
                    self.table.setItem(i, c, QTableWidgetItem(str(val)))
            self.status.setText(f"共 {len(rows)} 条科目记录")
        except Exception as e:
            QMessageBox.critical(
                self, "查询失败", str(e)
            )  # DAO 异常被捕获后弹 QMessageBox.critical，避免程序直接崩溃退出。

    def on_select_row(
        self, row, _col
    ):  # _col 是列索引，不需要 , 这是一个"选中即编辑"的经典交互模式，省掉了专门的"编辑"按钮。
        """点击表格某一行 → 把该行数据回填到输入框"""
        self.selected_id = int(self.table.item(row, 0).text())
        self.name_edit.setText(self.table.item(row, 1).text())
        self.status.setText(f"已选中 ID={self.selected_id}，可修改或删除")

    def on_add(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "科目名称不能为空")
            return
        try:
            new_id = subject_dao.insert(name)
            self.status.setText(f"新增成功，ID={new_id}")
            self.load_data()
        except psycopg2.errors.UniqueViolation:
            QMessageBox.warning(self, "新增失败", f"科目「{name}」已存在")
        except Exception as e:
            QMessageBox.critical(self, "新增失败", str(e))

    def on_update(self):
        name = self.name_edit.text().strip()
        if not name:
            QMessageBox.warning(self, "提示", "科目名称不能为空")
            return
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            subject_dao.update(self.selected_id, name)
            self.status.setText("修改成功")
            self.load_data()
        except psycopg2.errors.UniqueViolation:
            QMessageBox.warning(self, "修改失败", f"科目「{name}」已存在")
        except Exception as e:
            QMessageBox.critical(self, "修改失败", str(e))

    def on_delete(self):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            subject_dao.delete(self.selected_id)
            self.selected_id = None
            self.name_edit.clear()
            self.status.setText("删除成功")
            self.load_data()
        except psycopg2.errors.ForeignKeyViolation:
            QMessageBox.warning(
                self, "删除失败", "该科目下还有章节或知识点，请先删除子记录"
            )
        except Exception as e:
            QMessageBox.critical(self, "删除失败", str(e))
