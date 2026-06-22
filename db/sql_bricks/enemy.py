CREATE_ENEMIES_TABLE = """
CREATE TABLE IF NOT EXISTS enemies (
    userId INTEGER PRIMARY KEY,
    stage INTEGER NOT NULL,
    currentHp INTEGER NOT NULL,
    maxHp INTEGER NOT NULL,
    strength INTEGER NOT NULL,
    health INTEGER NOT NULL,
    agility INTEGER NOT NULL DEFAULT 0,
    updatedAt INTEGER NOT NULL DEFAULT 0
)
"""

UPSERT_ENEMY = """
INSERT INTO enemies (userId, stage, currentHp, maxHp, strength, health, agility, updatedAt)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(userId) DO UPDATE SET
    stage = excluded.stage,
    currentHp = excluded.currentHp,
    maxHp = excluded.maxHp,
    strength = excluded.strength,
    health = excluded.health,
    agility = excluded.agility,
    updatedAt = excluded.updatedAt
"""

SELECT_ENEMY_BY_USER_ID = """
SELECT userId, stage, currentHp, maxHp, strength, health, agility, updatedAt
FROM enemies
WHERE userId = ?
"""

DELETE_ENEMY_BY_USER_ID = """
DELETE FROM enemies
WHERE userId = ?
"""
