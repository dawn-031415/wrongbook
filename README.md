# 错题本与知识点薄弱分析系统

Python 3.12 + PySide6 + openGauss-Lite 5.0.3 桌面应用，覆盖需求规格 F01～F12 全部功能：科目章节管理、错题录入与知识点标签、组合查询与日历高亮、艾宾浩斯复习计划、掌握度分析与趋势图、相似题推荐、JSON/Excel 导入导出、规则引擎智能错因分析。

## 一、环境准备

1. 安装 Python 3.12 与 [uv](https://docs.astral.sh/uv/)。
2. 启动本地 openGauss-Lite 5.0.3（`localhost:5432`，数据库 `postgres`，用户 `gaussdb`）。
3. 在 DBeaver 中执行根目录 `schema.sql`，建立 `gaussdb` schema 下的 11 张表与 7 个索引。
4. 复制 `config.example.py` 为 `config.py`，并填写本机数据库密码（`config.py` 含本地凭据，已加入 `.gitignore`，不会提交到仓库）。

## 二、运行与测试

```bash
cd D:\1\错题本\wrongbook
uv sync                                         # 按 uv.lock 安装依赖
uv run python main.py                           # 启动桌面程序
uv run python test_db.py                        # 连库自检
uv run python -m unittest discover -s tests -v  # 9 项单元测试
```

## 三、功能模块（9 个标签页）

| 标签页 | 功能编号 | 说明 |
|---|---|---|
| 用户管理 | 用户表 CRUD | 只读表格 + 顶部表单 + 按钮提交 |
| 科目管理 | F01 | 科目字典维护，唯一约束友好提示 |
| 章节管理 | F01 | 章节树形父子联动，排除自引用 |
| 错题录入 | F02～F06、F12 | 左侧日历两级高亮、知识点勾选、组合筛选、标记复习、智能分析错因 |
| 知识点管理 | F03 | 前置知识联动、排除自引用 |
| 统计分析 | F08、F09 | 按学科过滤、掌握度排名、条形图/雷达图、掌握变化曲线 |
| 复习计划 | F07 | `[1,2,4,7,15,30]` 艾宾浩斯间隔、做对/做错标记、跨页跳转 |
| 相似题推荐 | F10 | Jaccard 标签相似度、同标签错题跳转 |
| 导入导出 | F11 | JSON / Excel 全量备份与 `dry_run` 恢复 |

## 四、目录结构

- `main.py`：主窗口装配与跨页信号跳转
- `config.py` / `db.py`：连接参数与 `get_connection()` 封装
- `schema.sql`：openGauss 建表脚本（11 表 + 7 索引）
- `dao/`：数据访问层，全部 SQL 参数化，事务 `commit/rollback/close`
- `service/`：业务逻辑层（规则引擎、Jaccard 相似度、导入导出）
- `ui/`：表现层，9 个 PySide6 窗口
- `tests/test_dao.py`：9 项单元测试（只读 / dry_run，不污染业务数据）
- `docs/`：架构图、9 张 UI 截图、代码结构说明、提交清单与提交版 Word 文档

## 五、设计约定

- 表格一律只读，点击行仅回填顶部表单，所有写操作由按钮提交。
- 下拉框显示名称、内部保存主键（`QComboBox.addItem(text, id)`）。
- openGauss 不支持 `ON CONFLICT`，统一「先 `SELECT` 判断再 `UPDATE/INSERT`」或 `INSERT ... WHERE NOT EXISTS`。
- F12 为公开可解释的关键词规则引擎，不调用外部大模型；规则与讲解模板见 `service/analyzer.py`。
