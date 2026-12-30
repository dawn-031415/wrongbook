# ui/user_window.py —— 只管窗口与事件，数据操作全部调用 dao
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dao import user_dao


class UserWindow(QWidget):
    """用户管理窗口搭建"""

    def __init__(self):
        """窗口基础设置"""
        super().__init__()
        self.setWindowTitle("错题本 · 用户管理")
        self.resize(560, 380)
        self.selected_id = None  # 当前选中行的用户 id
        self._real_passwords = {}  # 用户ID -> 真实密码，仅内存保存

        """ 输入控件"""
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("请输入用户名")
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("请输入密码")
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.status = QLabel("就绪")

        """表格配置"""
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["ID", "用户名", "密码"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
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
        form = QHBoxLayout()  # 第一行：用户名 + 密码输入框
        form.addWidget(QLabel("用户名"))
        form.addWidget(self.username_edit)
        form.addWidget(QLabel("密码"))
        form.addWidget(self.password_edit)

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
            rows = user_dao.list_all()
            self.table.setRowCount(0)
            for r in rows:
                i = self.table.rowCount()
                self.table.insertRow(i)
                self._real_passwords[r[0]] = r[2]
                for c, val in enumerate(r):
                    self.table.setItem(
                        i, c, QTableWidgetItem("••••••" if c == 2 else str(val))
                    )
            self.status.setText(f"共 {len(rows)} 条用户记录")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(
                self, "查询失败", str(e)
            )  # DAO 异常被捕获后弹 QMessageBox.critical，避免程序直接崩溃退出。

    def on_select_row(
        self, row, _col
    ):  # _col 是列索引，不需要 , 这是一个"选中即编辑"的经典交互模式，省掉了专门的"编辑"按钮。
        """点击表格某一行 → 把该行数据回填到输入框"""
        self.selected_id = int(self.table.item(row, 0).text())
        self.username_edit.setText(self.table.item(row, 1).text())
        self.password_edit.setText(self._real_passwords.get(self.selected_id, ""))
        self.status.setText(f"已选中 ID={self.selected_id}，可修改或删除")

    def on_add(self):  # 新增用户
        u, p = self.username_edit.text().strip(), self.password_edit.text().strip()
        if not u or not p:
            QMessageBox.warning(self, "提示", "用户名和密码不能为空")
            return
        try:
            new_id = user_dao.insert(u, p)
            self.status.setText(f"新增成功，ID={new_id}")
            self.load_data()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "新增失败", str(e))

    def on_update(self):  # 修改用户
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            user_dao.update(
                self.selected_id,
                self.username_edit.text().strip(),
                self.password_edit.text().strip(),
            )
            self.status.setText("修改成功")
            self.load_data()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "修改失败", str(e))

    def on_delete(self):  # 删除用户
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            user_dao.delete(self.selected_id)
            self.selected_id = None
            self.username_edit.clear()
            self.password_edit.clear()
            self.status.setText("删除成功")
            self.load_data()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "删除失败", str(e))
