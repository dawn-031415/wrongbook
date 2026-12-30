# ui/io_window.py —— F11 导入导出页
import os

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from service import io_service


class IoWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.resize(860, 260)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText(
            "选择或输入文件路径，如 D:/1/错题本/wrongbook/backup.json"
        )
        btn_browse = QPushButton("浏览…")
        btn_json_out = QPushButton("导出 JSON（完整备份）")
        btn_json_in = QPushButton("导入 JSON")
        btn_xls_out = QPushButton("导出 Excel")
        btn_xls_in = QPushButton("导入 Excel")
        btn_json_out.setToolTip(
            "完整备份：科目、章节、知识点、错题与复习记录全部保存为 .json"
        )
        btn_json_in.setToolTip("从 .json 备份恢复，按标题+日期判重，不会重复导入")
        btn_xls_out.setToolTip("导出三个工作表：错题 / 复习记录 / 知识点，便于人工查看")
        btn_xls_in.setToolTip("只读取 Excel「错题」工作表批量导入，自动跳过重复题")
        self.status = QLabel("就绪")
        hint = QLabel(
            "导出：把当前数据保存成文件（JSON 是完整备份，Excel 便于查看和整理）；"
            "导入：从已有备份文件恢复，按「标题 + 日期」自动跳过重复错题。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #64748B; font-size: 9pt;")

        row = QHBoxLayout()
        row.addWidget(QLabel("文件路径："))
        row.addWidget(self.path_edit, 1)
        row.addWidget(btn_browse)

        actions = QHBoxLayout()
        for b in (btn_json_out, btn_json_in, btn_xls_out, btn_xls_in):
            actions.addWidget(b)

        root = QVBoxLayout()
        root.addLayout(row)
        root.addLayout(actions)
        root.addWidget(hint)
        root.addStretch(1)
        root.addWidget(self.status)
        self.setLayout(root)

        btn_browse.clicked.connect(self.on_browse)
        btn_json_out.clicked.connect(lambda: self.on_export("json"))
        btn_json_in.clicked.connect(lambda: self.on_import("json"))
        btn_xls_out.clicked.connect(lambda: self.on_export("excel"))
        btn_xls_in.clicked.connect(lambda: self.on_import("excel"))

    def on_browse(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "选择文件", self.path_edit.text() or "backup.json"
        )
        if path:
            self.path_edit.setText(path)

    def _path(self, ext):
        p = self.path_edit.text().strip()
        if not p:
            QMessageBox.warning(self, "提示", "请先选择或输入文件路径")
            return None
        if not p.lower().endswith(ext):
            p += ext
            self.path_edit.setText(p)
        return p

    def on_export(self, kind):
        p = self._path(".json" if kind == "json" else ".xlsx")
        if not p:
            return
        try:
            n = (
                io_service.export_json(p)
                if kind == "json"
                else io_service.export_excel(p)
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "导出失败", str(e))
            return
        self.status.setText(f"已导出 {n} 道错题到 {p}")
        QMessageBox.information(self, "导出成功", f"已导出 {n} 道错题：\n{p}")

    def on_import(self, kind):
        p = self._path(".json" if kind == "json" else ".xlsx")
        if not p or not os.path.exists(p):
            QMessageBox.warning(self, "提示", "文件不存在，请先选择已导出的备份文件")
            return
        try:
            added, skipped = (
                io_service.import_json(p)
                if kind == "json"
                else io_service.import_excel(p)
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "导入失败", str(e))
            return
        self.status.setText(f"导入完成：新增 {added} 道，跳过重复 {skipped} 道")
        QMessageBox.information(
            self, "导入成功", f"新增 {added} 道错题，跳过重复 {skipped} 道"
        )
