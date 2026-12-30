# dao/user_dao.py —— 只负责 sys_user 表的 SQL，不含任何界面代码
from db import get_connection


def list_all():
    """查询全部用户"""
    conn = get_connection()  # 调用一个封装好的函数拿到数据库连接对象。
    try:
        with (
            conn.cursor() as cur
        ):  # cursor() 创建游标对象（执行 SQL、拿结果的"手柄"）用 with 上下文管理，离开代码块时游标会自动 close()
            cur.execute("SELECT id, username, password FROM sys_user ORDER BY id")
            """没有用 "... %s" % username，而是把 SQL 模板和参数分开传给 execute。驱动会在底层做安全的转义和绑定，从根本上防止 SQL 注入。"""
            return cur.fetchall()  # 把游标里还没取走的所有查询结果，一次性全部取出来，然后作为函数的返回值交出去
    finally:
        conn.close()


def insert(username, password):
    """新增用户，返回新生成的自增 id"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO sys_user(username, password) VALUES (%s, %s) RETURNING id",
                (username, password),
            )
            new_id = cur.fetchone()[0]
        conn.commit()  # 不 commit 就不会真正保存！
        return new_id
    except Exception:
        conn.rollback()  # 出错必须回滚
        raise
    finally:
        conn.close()


def update(user_id, username, password):  # 更新用户信息
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE sys_user SET username = %s, password = %s WHERE id = %s",
                (username, password, user_id),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete(user_id):  # 删除用户
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sys_user WHERE id = %s", (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
