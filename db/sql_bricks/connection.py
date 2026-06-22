CREATE_CONNECTIONS_TABLE = """
CREATE TABLE IF NOT EXISTS connections (
    sessionId TEXT PRIMARY KEY,
    userId INTEGER NOT NULL,
    nickname TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'offline',
    connectedAt INTEGER,
    disconnectedAt INTEGER,
    lastSeenAt INTEGER
)
"""

UPSERT_CONNECTION = """
INSERT INTO connections (sessionId, userId, nickname, status, connectedAt, disconnectedAt, lastSeenAt)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(sessionId) DO UPDATE SET
    userId = excluded.userId,
    nickname = excluded.nickname,
    status = excluded.status,
    connectedAt = excluded.connectedAt,
    disconnectedAt = excluded.disconnectedAt,
    lastSeenAt = excluded.lastSeenAt
"""

SET_CONNECTION_ACTIVE = """
UPDATE connections
SET status = 'online',
    connectedAt = ?,
    disconnectedAt = NULL,
    lastSeenAt = ?
WHERE sessionId = ?
"""

SET_CONNECTION_OFFLINE = """
UPDATE connections
SET status = 'offline',
    disconnectedAt = ?,
    lastSeenAt = ?
WHERE sessionId = ?
"""

SELECT_CONNECTION_BY_SESSION = """
SELECT sessionId, userId, nickname, status, connectedAt, disconnectedAt, lastSeenAt
FROM connections
WHERE sessionId = ?
"""

SELECT_ONLINE_CONNECTIONS = """
SELECT sessionId, userId, nickname, status, connectedAt, disconnectedAt, lastSeenAt
FROM connections
WHERE status = 'online'
ORDER BY connectedAt DESC
"""
