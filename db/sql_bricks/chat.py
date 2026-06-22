CREATE_CHAT_TABLE = """
CREATE TABLE IF NOT EXISTS chat (
    "index" INTEGER PRIMARY KEY AUTOINCREMENT,
    userId INTEGER NOT NULL,
    sessionId TEXT NOT NULL,
    nickname TEXT NOT NULL,
    message TEXT NOT NULL
)
"""

INSERT_CHAT = """
INSERT INTO chat (userId, sessionId, nickname, message)
VALUES (?, ?, ?, ?)
"""

SELECT_CHATLOGS = """
SELECT "index", userId, sessionId, nickname, message
FROM chat
ORDER BY "index" DESC
LIMIT ?
"""

SELECT_CHAT_COUNT = """
SELECT COUNT(*) AS count
FROM chat
"""

DELETE_OLDEST_CHAT_ROWS = """
DELETE FROM chat
WHERE "index" IN (
    SELECT "index"
    FROM chat
    ORDER BY "index" ASC
    LIMIT ?
)
"""
