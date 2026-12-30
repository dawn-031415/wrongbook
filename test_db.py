# test_db.py —— 验证 Python → openGauss 整条链路
from db import get_connection

conn = get_connection()
try:
    with conn.cursor() as cur:  # 退出代码块时自动关闭游标，不用手动 cur.close()
        cur.execute("SELECT current_database(), current_user, version();")
        db_name, user, version = cur.fetchone()
        print("当前数据库:", db_name)
        print("当前用户:", user)
        print("数据库版本:", version)

        cur.execute(
            "SELECT schemaname, tablename FROM pg_tables "
            "WHERE schemaname NOT IN ('pg_catalog', 'information_schema') "
            "ORDER BY schemaname, tablename;"
        )
        print(
            "已建表:", [f"{s}.{t}" for s, t in cur.fetchall()]
        )  # 查看所有已经创建的表

finally:
    conn.close()  # 哪怕中间查询报错，连接也一定会被关闭。数据库连接不关会越攒越多，最终把连接数占满
