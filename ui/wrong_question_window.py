# ui/wrong_question_window.py —— 错题录入与列表
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QTextCharFormat
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QCalendarWidget,
    QComboBox,
    QDateEdit,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from dao import (
    chapter_dao,
    error_type_dao,
    knowledge_point_dao,
    subject_dao,
    wrong_question_dao,
)
from service import analyzer


class WrongQuestionWindow(QWidget):
    COLOR_LIGHT = "#B2FFD8"  # 1–2 道
    COLOR_HEAVY = "#0040FF"  # ≥3 道

    def __init__(self):
        super().__init__()
        self.setWindowTitle("错题录入与查询")
        self.resize(1100, 760)
        self.selected_id = None
        self.rows = []
        self.chapter_subject = {}  # chapter_id -> subject_id，供联动过滤用

        """下拉与输入控件"""
        self.chapter_combo = QComboBox()
        self.error_combo = QComboBox()
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("题目内容")
        self.my_answer_edit = QLineEdit()
        self.correct_answer_edit = QLineEdit()
        self.source_edit = QLineEdit()
        """日期控件"""
        self.date_edit = QDateEdit()
        self.date_edit.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.date_edit.setCalendarPopup(
            False
        )  # 不弹出系统日历，改用自定义的 QCalendarWidget
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setReadOnly(True)  # 关闭键盘输入，日期只能由左侧日历选择
        self.calendar = QCalendarWidget()
        self.calendar.setFixedWidth(320)  # 7 列每列约 45px
        self.date_edit.setDisplayFormat(
            "yyyy-MM-dd"
        )  # 显示格式与筛选框、数据库统一，不再出现 2026/12/2
        self.calendar.setVerticalHeaderFormat(
            QCalendarWidget.NoVerticalHeader
        )  # 隐藏左侧 49/50/51 周数栏
        self.calendar.setGridVisible(True)  # 显示网格
        self.calendar.setStyleSheet(
            "#qt_calendar_weekend { color: #d32f2f; }"  # 周末红字，对应截图里的 5/6、12/13
        )
        self.calendar_label = QLabel("橙色加粗 = 当天有错题")

        """复习状态"""
        self.status_combo = QComboBox()
        self.status_combo.addItems(
            ["未复习", "已掌握", "仍需巩固"]
        )  #  复习状态（枚举值写死在界面）
        self.image_edit = QLineEdit()
        self.image_edit.setPlaceholderText("图片相对路径，可留空")

        self.point_list = QListWidget()  # 可勾选列表
        self.point_list.setMaximumHeight(120)

        """表格配置(6 列只读)"""
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["ID", "章节", "题目", "错因", "状态", "日期", "复习次数"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        # 筛选条：每个下拉的第一项 userData 为 None，表示「不限」
        self.f_subject = QComboBox()
        self.f_subject.addItem("全部科目", None)
        self.f_chapter = QComboBox()
        self.f_chapter.addItem("全部章节", None)
        self.f_point = QComboBox()
        self.f_point.addItem("全部知识点", None)
        self.f_error = QComboBox()
        self.f_error.addItem("全部错因", None)
        self.f_from = QLineEdit()
        self.f_from.setPlaceholderText("起始 yyyy-MM-dd")
        self.f_to = QLineEdit()
        self.f_to.setPlaceholderText("结束 yyyy-MM-dd")
        self.f_from.setMinimumWidth(120)
        self.f_to.setMinimumWidth(120)
        btn_search = QPushButton("查询")
        btn_reset = QPushButton("重置")

        # 第一行：4 个下拉等宽排开
        row1 = QHBoxLayout()
        for w in (self.f_subject, self.f_chapter, self.f_point, self.f_error):
            row1.addWidget(w, 1)

        # 第二行：日期范围 + 弹簧 + 按钮
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("日期范围："))
        row2.addWidget(self.f_from)
        row2.addWidget(QLabel("至"))
        row2.addWidget(self.f_to)
        row2.addStretch(1)
        row2.addWidget(btn_search)
        row2.addWidget(btn_reset)

        filter_box = QGroupBox("筛选条件")
        filter_layout = QVBoxLayout()
        filter_layout.addLayout(row1)
        filter_layout.addLayout(row2)
        filter_box.setLayout(filter_layout)

        self.status = QLabel("就绪")

        """按钮布局"""
        btn_new = QPushButton("添加新题")
        btn_add = QPushButton("新增错题")
        btn_update = QPushButton("修改")
        btn_delete = QPushButton("删除")
        btn_refresh = QPushButton("刷新")
        btn_review = QPushButton("标记复习")
        btn_analyze = QPushButton("智能分析错因")
        btn_add.setObjectName("primary")
        btn_analyze.setObjectName("primary")
        btn_delete.setObjectName("danger")

        """表单布局"""
        form = QFormLayout()
        form.addRow("所属章节", self.chapter_combo)
        form.addRow("错因", self.error_combo)
        form.addRow("题目", self.title_edit)
        form.addRow("我的答案", self.my_answer_edit)
        form.addRow("正确答案", self.correct_answer_edit)
        form.addRow("来源", self.source_edit)
        form.addRow("日期", self.date_edit)
        form.addRow("复习状态", self.status_combo)
        form.addRow("图片路径", self.image_edit)
        form.addRow("知识点标签", self.point_list)

        bar = QHBoxLayout()
        for b in (
            btn_new,
            btn_add,
            btn_update,
            btn_delete,
            btn_review,
            btn_analyze,
            btn_refresh,
        ):
            bar.addWidget(b)

        left = QVBoxLayout()
        cal_box = QGroupBox("错题日历")
        cal_lay = QVBoxLayout()
        cal_lay.addWidget(self.calendar)
        cal_lay.addWidget(self.calendar_label)
        cal_lay.addStretch(1)
        cal_box.setLayout(cal_lay)
        left.addWidget(cal_box)

        form_box = QGroupBox("错题录入")
        form_box.setLayout(form)
        right = QVBoxLayout()
        right.addWidget(form_box)
        right.addLayout(bar)
        right.addWidget(filter_box)
        right.addWidget(self.table)
        right.addWidget(self.status)

        root = QHBoxLayout()
        root.addLayout(left, 0)  # 拉伸系数 0 → 左侧保持固定宽度
        root.addLayout(right, 1)  # 拉伸系数 1 → 右侧吃掉剩余空间
        self.setLayout(root)

        """信号与槽（事件绑定）"""
        btn_add.clicked.connect(self.on_add)
        btn_update.clicked.connect(self.on_update)
        btn_delete.clicked.connect(self.on_delete)
        btn_refresh.clicked.connect(self.load_data)
        self.table.cellClicked.connect(self.on_select_row)
        self.chapter_combo.currentIndexChanged.connect(self.on_chapter_changed)
        btn_search.clicked.connect(self.on_search)
        btn_reset.clicked.connect(self.on_reset)
        self.f_subject.currentIndexChanged.connect(self.on_filter_subject_changed)
        self.calendar.selectionChanged.connect(self.on_calendar_picked)
        btn_review.clicked.connect(self.on_review)
        btn_new.clicked.connect(self.clear_form)
        btn_analyze.clicked.connect(self.on_analyze)

        self.load_combos()
        self.load_data()

    def showEvent(self, event):
        """每次切回本标签页时重新加载知识点，保留已勾选状态"""
        super().showEvent(event)
        checked = set(self.selected_point_ids())  # 先记住已勾选的 id
        sid = self.chapter_subject.get(self.chapter_combo.currentData())
        self.load_points(sid, checked)  # 再重建列表并恢复勾选
        self.reload_filter_points()  # 筛选条下拉同步刷新

    def load_combos(self):
        """填充章节与错因下拉；知识点交给章节联动加载"""
        self.chapter_combo.blockSignals(True)
        self.chapter_combo.clear()
        self.chapter_subject.clear()
        for r in chapter_dao.list_all():
            self.chapter_combo.addItem(f"{r[2]} - {r[1]}", r[0])
            self.chapter_subject[r[0]] = r[4]  # r[4] 是 chapter 的 subject_id
        self.chapter_combo.blockSignals(False)

        self.error_combo.clear()
        self.error_combo.addItem("（未分类）", None)
        for r in error_type_dao.list_all():
            self.error_combo.addItem(r[2], r[0])

        for r in subject_dao.list_all():
            self.f_subject.addItem(r[1], r[0])
        for pid, pname in knowledge_point_dao.list_options():
            self.f_point.addItem(pname, pid)
        for r in error_type_dao.list_all():
            self.f_error.addItem(r[2], r[0])
        self.on_filter_subject_changed()

        self.on_chapter_changed()  # 初始化时按当前章节加载知识点

    def on_chapter_changed(self):
        """章节一变 → 按该章节所属科目重建知识点勾选列表"""
        sid = self.chapter_subject.get(self.chapter_combo.currentData())
        self.load_points(sid)

    def load_points(self, subject_id=None, checked_ids=None):
        """重建可勾选列表；传入 checked_ids 时恢复原来的勾选状态"""
        checked = set(checked_ids or [])
        self.point_list.clear()
        for pid, pname in knowledge_point_dao.list_options(subject_id):
            item = QListWidgetItem(pname)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if pid in checked else Qt.CheckState.Unchecked
            )
            item.setData(Qt.ItemDataRole.UserRole, pid)
            self.point_list.addItem(item)

    def reload_filter_points(self):
        """刷新筛选条的知识点下拉，并保留当前选中项"""
        keep = self.f_point.currentData()
        self.f_point.blockSignals(True)
        self.f_point.clear()
        self.f_point.addItem("全部知识点", None)
        for pid, pname in knowledge_point_dao.list_options():
            self.f_point.addItem(pname, pid)
        idx = self.f_point.findData(keep)
        self.f_point.setCurrentIndex(max(idx, 0))
        self.f_point.blockSignals(False)

    def selected_point_ids(self):
        """收集勾选列表中的 point_id → List[int]"""
        return [
            self.point_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.point_list.count())
            if self.point_list.item(i).checkState() == Qt.CheckState.Checked
        ]

    def collect_form(self):
        """把界面输入整理成 DAO 需要的 data 字典"""
        return {
            "chapter_id": self.chapter_combo.currentData(),
            "error_type_id": self.error_combo.currentData(),
            "title": self.title_edit.text().strip(),
            "my_answer": self.my_answer_edit.text().strip() or None,
            "correct_answer": self.correct_answer_edit.text().strip(),
            "source": self.source_edit.text().strip() or None,
            "occurred_at": self.date_edit.date().toString("yyyy-MM-dd"),
            "image_path": self.image_edit.text().strip() or None,
            "status": self.status_combo.currentText(),
        }

    def fill_table(self, rows):
        """只负责把查询结果渲染到表格，与查询方式解耦"""
        self.rows = rows
        self.table.setRowCount(0)
        for r in rows:
            i = self.table.rowCount()
            self.table.insertRow(i)
            show = [
                str(r[0]),
                r[1],
                r[2],
                r[3] or "（未分类）",
                r[4],
                str(r[5]),
                str(r[12]),
            ]
            for c, val in enumerate(show):
                self.table.setItem(i, c, QTableWidgetItem(val))
        self.status.setText(f"共 {len(rows)} 道错题")
        self.refresh_calendar()

    def load_data(self):  # 刷新表格数据
        try:
            self.fill_table(wrong_question_dao.list_all())
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "查询失败", str(e))

    def on_search(self):  # 查询
        cond = {
            "subject_id": self.f_subject.currentData(),
            "chapter_id": self.f_chapter.currentData(),
            "point_id": self.f_point.currentData(),
            "error_type_id": self.f_error.currentData(),
            "date_from": self.f_from.text().strip() or None,
            "date_to": self.f_to.text().strip() or None,
        }
        try:
            self.fill_table(wrong_question_dao.search(cond))
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "查询失败", str(e))

    def on_reset(self):  # 重置筛选条件
        for cb in (self.f_subject, self.f_chapter, self.f_point, self.f_error):
            cb.setCurrentIndex(0)
        self.f_from.clear()
        self.f_to.clear()
        self.load_data()

    def on_select_row(self, row, _col):
        """点击行 → 回填全部字段，并按 list_tags 反设勾选状态"""
        r = self.rows[row]
        self.selected_id = r[0]
        idx = self.chapter_combo.findData(r[6])
        self.chapter_combo.setCurrentIndex(max(idx, 0))
        eidx = self.error_combo.findData(r[7])
        self.error_combo.setCurrentIndex(max(eidx, 0))
        self.title_edit.setText(r[2])
        self.my_answer_edit.setText(r[8] or "")
        self.correct_answer_edit.setText(r[9])
        self.source_edit.setText(r[10] or "")
        self.date_edit.setDate(QDate.fromString(str(r[5])[:10], "yyyy-MM-dd"))
        sidx = self.status_combo.findText(r[4])
        self.status_combo.setCurrentIndex(max(sidx, 0))
        self.image_edit.setText(r[11] or "")
        try:
            saved_ids = set(wrong_question_dao.list_tags(self.selected_id))
            for i in range(self.point_list.count()):
                item = self.point_list.item(i)
                checked = item.data(Qt.ItemDataRole.UserRole) in saved_ids
                item.setCheckState(
                    Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
                )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "加载标签失败", str(e))
        self.status.setText(f"已选中 ID={self.selected_id}，可修改或删除")

    def load_question(self, question_id):
        """供其他页面跳转调用：刷新数据 → 选中对应表格行 → 回填全部字段与知识点勾选"""
        self.load_data()  # 先刷新，避免看到过期数据
        for idx, r in enumerate(self.rows):
            if r[0] == question_id:
                self.table.selectRow(idx)  # 表格高亮该行
                self.on_select_row(idx, 0)  # 复用已有的回填逻辑
                return
        QMessageBox.warning(self, "提示", f"未找到 ID={question_id} 的错题")

    def clear_form(self):
        """一键清空表单，退出选中状态，准备录入新题（不写库）"""
        self.selected_id = None
        self.table.clearSelection()
        self.chapter_combo.setCurrentIndex(0)
        self.error_combo.setCurrentIndex(0)
        self.title_edit.clear()
        self.my_answer_edit.clear()
        self.correct_answer_edit.clear()
        self.source_edit.clear()
        self.image_edit.clear()
        self.date_edit.setDate(QDate.currentDate())
        self.status_combo.setCurrentIndex(0)
        for i in range(self.point_list.count()):
            self.point_list.item(i).setCheckState(Qt.CheckState.Unchecked)
        self.status.setText("已清空表单，请填写新错题后点「新增错题」")

    def on_add(self):
        data = self.collect_form()
        if (
            data["chapter_id"] is None
            or not data["title"]
            or not data["correct_answer"]
        ):
            QMessageBox.warning(self, "提示", "章节、题目、正确答案不能为空")
            return
        try:
            dup_id = wrong_question_dao.exists_duplicate(data)
            if dup_id is not None:
                QMessageBox.warning(
                    self,
                    "重复错题",
                    f"这道题与已有错题（ID={dup_id}）完全一样，不能重复添加。\n"
                    "如需修改内容，请选中该行后点「修改」。",
                )
                return
            qid = wrong_question_dao.insert(data, self.selected_point_ids())
            self.status.setText(
                f"新增成功，ID={qid}，标签 {len(self.selected_point_ids())} 个"
            )
            self.load_data()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "新增失败", str(e))

    def on_update(self):

        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        data = self.collect_form()
        if (
            data["chapter_id"] is None
            or not data["title"]
            or not data["correct_answer"]
        ):
            QMessageBox.warning(self, "提示", "章节、题目、正确答案不能为空")
            dup_id = wrong_question_dao.exists_duplicate(
                data, exclude_id=self.selected_id
            )
            if dup_id is not None:
                QMessageBox.warning(
                    self,
                    "重复错题",
                    f"修改后会与已有错题（ID={dup_id}）完全重复，已取消",
                )
                return
            return

        try:
            wrong_question_dao.update(self.selected_id, data, self.selected_point_ids())
            self.status.setText("修改成功")
            self.load_data()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "修改失败", str(e))

    def on_delete(self):
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一行")
            return
        try:
            wrong_question_dao.delete(self.selected_id)
            self.selected_id = None
            self.status.setText("删除成功")
            self.load_data()
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "删除失败", str(e))

    def on_review(self):
        """标记复习：弹窗选择对错 → 事务更新状态与次数，并写入 review_record"""
        if self.selected_id is None:
            QMessageBox.warning(self, "提示", "请先点击表格中的一道错题")
            return
        ans = QMessageBox.question(
            self,
            "标记复习",
            "这次重做这道题，结果如何？\n\n是 = 做对了（已掌握）\n否 = 仍不会（仍需巩固）",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if ans == QMessageBox.StandardButton.Yes:
            is_correct, status = True, "已掌握"
        else:
            is_correct, status = False, "仍需巩固"
        try:
            wrong_question_dao.mark_review(self.selected_id, is_correct, status)
            self.load_data()
            self.status.setText(
                f"已记录复习：{'正确' if is_correct else '错误'}，状态 → {status}"
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "复习记录失败", str(e))

    def on_analyze(self):
        """规则引擎分析错因 → 自动选中错因下拉并弹窗给出讲解建议"""
        title = self.title_edit.text().strip()
        my_answer = self.my_answer_edit.text().strip()
        correct_answer = self.correct_answer_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "提示", "请先在上方表单填写题目内容，或点击表格中的一道错题")
            return
        try:
            name, hit, advice = analyzer.analyze(title, my_answer, correct_answer)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "分析失败", str(e))
            return

        old_name = self.error_combo.currentText().strip()
        if name == "其他" and old_name and old_name != "其他":
            QMessageBox.information(
                self,
                "AI 错因分析（规则引擎）",
                f"未匹配到典型关键词，已保留你选择的错因：{old_name}\n\n"
                f"讲解建议：\n{advice}\n\n"
                "提示：在「题目」或「我的答案」中补充如「概念混淆」"
                "「小数点算错」「看错单位」等描述，即可自动归类。",
            )
            self.status.setText(f"智能分析未命中关键词，保留原错因：{old_name}")
            return

        idx = self.error_combo.findText(name)
        if idx >= 0:
            self.error_combo.setCurrentIndex(idx)

        QMessageBox.information(
            self,
            "AI 错因分析（规则引擎）",
            f"判定错因：{name}\n{hit}\n\n讲解建议：\n{advice}",
        )
        self.status.setText(f"智能分析完成：{name}（{hit}）")

    def on_filter_subject_changed(self):  # 科目筛选一变 → 重建章节下拉
        self.f_chapter.blockSignals(True)
        self.f_chapter.clear()
        self.f_chapter.addItem("全部章节", None)
        sid = self.f_subject.currentData()
        if sid is not None:
            for r in chapter_dao.list_all():
                if r[4] == sid:  # r[4] 是 chapter 的 subject_id
                    self.f_chapter.addItem(r[1], r[0])
        self.f_chapter.blockSignals(False)

    def refresh_calendar(self):
        """按当日错题数量分两级高亮：1–2 道浅橙，≥3 道深橙"""
        self.calendar.setDateTextFormat(QDate(), QTextCharFormat())  # 先清空旧标记
        try:
            stats = wrong_question_dao.count_by_date()
            fmt_light = QTextCharFormat()
            fmt_light.setFontWeight(QFont.Weight.Bold)
            fmt_light.setBackground(QBrush(QColor(self.COLOR_LIGHT)))  # 1–2 道

            fmt_heavy = QTextCharFormat()
            fmt_heavy.setFontWeight(QFont.Weight.Bold)
            fmt_heavy.setBackground(QBrush(QColor(self.COLOR_HEAVY)))  # ≥3 道

            for d, cnt in stats:
                qd = QDate(d.year, d.month, d.day)
                self.calendar.setDateTextFormat(
                    qd, fmt_heavy if cnt >= 3 else fmt_light
                )
            self.calendar_label.setText(
                f'<span style="background-color:{self.COLOR_LIGHT};">&nbsp;&nbsp;&nbsp;</span> 1–2 道'
                f" &nbsp;·&nbsp; "
                f'<span style="background-color:{self.COLOR_HEAVY};">&nbsp;&nbsp;&nbsp;</span> ≥3 道'
            )

        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "日历加载失败", str(e))

    def on_calendar_picked(self):
        """点日历某天 → 表格只显示当天错题，并同步录入日期"""
        ds = self.calendar.selectedDate().toString("yyyy-MM-dd")
        self.f_from.setText(ds)
        self.f_to.setText(ds)
        self.date_edit.setDate(self.calendar.selectedDate())
        self.on_search()  # 复用你已有的组合查询
