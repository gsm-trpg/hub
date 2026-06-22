from db.connection import get_connection
from db.sql_bricks.connection import (
    SELECT_CONNECTION_BY_SESSION,
    SELECT_ONLINE_CONNECTIONS,
    SET_CONNECTION_ACTIVE,
    SET_CONNECTION_OFFLINE,
    UPSERT_CONNECTION,
)


def upsert_connection(session_id, user_id, nickname, status="offline", connected_at=None, disconnected_at=None, last_seen_at=None):
    with get_connection() as connection:
        connection.execute(
            UPSERT_CONNECTION,
            (session_id, user_id, nickname, status, connected_at, disconnected_at, last_seen_at),
        )
        connection.commit()


def set_connection_active(session_id, now):
    with get_connection() as connection:
        connection.execute(SET_CONNECTION_ACTIVE, (now, now, session_id))
        connection.commit()


def set_connection_offline(session_id, now):
    with get_connection() as connection:
        connection.execute(SET_CONNECTION_OFFLINE, (now, now, session_id))
        connection.commit()


def find_connection_by_session(session_id):
    with get_connection() as connection:
        row = connection.execute(SELECT_CONNECTION_BY_SESSION, (session_id,)).fetchone()
    if row is None:
        return None
    return {
        "sessionId": row["sessionId"],
        "userId": row["userId"],
        "nickname": row["nickname"],
        "status": row["status"],
        "connectedAt": row["connectedAt"],
        "disconnectedAt": row["disconnectedAt"],
        "lastSeenAt": row["lastSeenAt"],
    }


def list_online_connections():
    with get_connection() as connection:
        rows = connection.execute(SELECT_ONLINE_CONNECTIONS).fetchall()
    return [
        {
            "sessionId": row["sessionId"],
            "userId": row["userId"],
            "nickname": row["nickname"],
            "status": row["status"],
            "connectedAt": row["connectedAt"],
            "disconnectedAt": row["disconnectedAt"],
            "lastSeenAt": row["lastSeenAt"],
        }
        for row in rows
    ]
