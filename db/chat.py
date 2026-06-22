from db.connection import get_connection
from db.sql_bricks.chat import (
    DELETE_OLDEST_CHAT_ROWS,
    INSERT_CHAT,
    SELECT_CHAT_COUNT,
    SELECT_CHATLOGS,
)


MAX_CHAT_ROWS = 100


def append_chat_message(user_id, session_id, nickname, message):
    with get_connection() as connection:
        connection.execute(INSERT_CHAT, (user_id, session_id, nickname, message))
        count_row = connection.execute(SELECT_CHAT_COUNT).fetchone()
        count = int(count_row["count"] or 0) if count_row is not None else 0
        overflow = count - MAX_CHAT_ROWS
        if overflow > 0:
            connection.execute(DELETE_OLDEST_CHAT_ROWS, (overflow,))
        connection.commit()


def list_recent_chatlogs(limit=MAX_CHAT_ROWS):
    with get_connection() as connection:
        rows = connection.execute(SELECT_CHATLOGS, (limit,)).fetchall()
    return [
        {
            "index": row["index"],
            "userId": row["userId"],
            "sessionId": row["sessionId"],
            "nickname": row["nickname"],
            "message": row["message"],
        }
        for row in reversed(rows)
    ]
