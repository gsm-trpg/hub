CREATE_PROFILES_TABLE = """
CREATE TABLE IF NOT EXISTS profiles (
    userId INTEGER PRIMARY KEY,
    nickname TEXT NOT NULL,
    level INTEGER NOT NULL DEFAULT 1,
    exp INTEGER NOT NULL DEFAULT 0,
    expbar INTEGER NOT NULL DEFAULT 10,
    strength INTEGER NOT NULL DEFAULT 1,
    health INTEGER NOT NULL DEFAULT 1,
    agility INTEGER NOT NULL DEFAULT 1,
    hp INTEGER NOT NULL DEFAULT 10,
    maxhp INTEGER NOT NULL DEFAULT 10,
    point INTEGER NOT NULL DEFAULT 0,
    stage INTEGER NOT NULL DEFAULT 1,
    reached_stage INTEGER NOT NULL DEFAULT 1,
    updatedAt INTEGER NOT NULL DEFAULT 0
)
"""

UPSERT_PROFILE = """
INSERT INTO profiles (userId, nickname, level, exp, expbar, strength, health, agility, hp, maxhp, point, stage, reached_stage, updatedAt)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(userId) DO UPDATE SET
    nickname = excluded.nickname,
    level = excluded.level,
    exp = excluded.exp,
    expbar = excluded.expbar,
    strength = excluded.strength,
    health = excluded.health,
    agility = excluded.agility,
    hp = excluded.hp,
    maxhp = excluded.maxhp,
    point = excluded.point,
    stage = excluded.stage,
    reached_stage = excluded.reached_stage,
    updatedAt = excluded.updatedAt
"""

SELECT_PROFILE_BY_USER_ID = """
SELECT userId, nickname, level, exp, expbar, strength, health, agility, hp, maxhp, point, stage, reached_stage, updatedAt
FROM profiles
WHERE userId = ?
"""
