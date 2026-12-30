# db.py —— 封装数据库连接，后面的业务代码只调用 get_connection()
import psycopg2

from config import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER


def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        sslmode="disable",  # 本地连接关闭 SSL，避免握手报错
        client_encoding="UTF8",  # 保证中文题目/错因不乱码
        # 7 张表建在 gaussdb schema 下，而不是 public
        options="-c search_path=gaussdb,public",  # 这样后面写 SELECT * FROM chapter 才能直接找到表
    )
