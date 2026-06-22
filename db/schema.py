from db.connection import get_connection
from db.sql_bricks.chat import CREATE_CHAT_TABLE
from db.sql_bricks.connection import CREATE_CONNECTIONS_TABLE
from db.sql_bricks.enemy import CREATE_ENEMIES_TABLE
from db.sql_bricks.profile import CREATE_PROFILES_TABLE


def _has_column(connection, table_name, column_name):
    rows = connection.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    return any(row[1] == column_name for row in rows)


def _migrate_chat_user_id(connection):
    if not _has_column(connection, "chat", "userId"):
        connection.execute('ALTER TABLE chat ADD COLUMN userId INTEGER')
        connection.execute(
            """
            UPDATE chat
            SET userId = (
                SELECT userId
                FROM connections
                WHERE connections.sessionId = chat.sessionId
                LIMIT 1
            )
            WHERE userId IS NULL
            """
        )


def _migrate_profile_columns(connection):
    profile_defaults = {
        "point": "INTEGER NOT NULL DEFAULT 0",
        "stage": "INTEGER NOT NULL DEFAULT 1",
        "reached_stage": "INTEGER NOT NULL DEFAULT 1",
    }
    for column_name, column_sql in profile_defaults.items():
        if _has_column(connection, "profiles", column_name) is False:
            connection.execute(f"ALTER TABLE profiles ADD COLUMN {column_name} {column_sql}")

    if _has_column(connection, "profiles", "expbar"):
        connection.execute(
            """
            UPDATE profiles
            SET expbar = 10
            WHERE expbar = 100
              AND level = 1
              AND exp = 0
              AND strength = 1
              AND health = 1
              AND agility = 1
              AND hp = 100
              AND maxhp = 100
            """
        )
        connection.execute(
            """
            UPDATE profiles
            SET hp = 10, maxhp = 10, expbar = 10
            WHERE hp = 100
              AND maxhp = 100
              AND expbar = 100
              AND level = 1
              AND exp = 0
              AND strength = 1
              AND health = 1
              AND agility = 1
            """
        )

    connection.execute("UPDATE profiles SET point = COALESCE(point, 0)")
    connection.execute("UPDATE profiles SET stage = COALESCE(stage, 1)")
    connection.execute("UPDATE profiles SET reached_stage = COALESCE(reached_stage, 1)")


def initialize_database():
    with get_connection() as connection:
        connection.execute(CREATE_CONNECTIONS_TABLE)
        connection.execute(CREATE_CHAT_TABLE)
        connection.execute(CREATE_PROFILES_TABLE)
        connection.execute(CREATE_ENEMIES_TABLE)
        _migrate_profile_columns(connection)
        _migrate_chat_user_id(connection)
        connection.commit()
