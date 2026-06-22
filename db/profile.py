import time

from db.connection import get_connection
from db.sql_bricks.profile import CREATE_PROFILES_TABLE, SELECT_PROFILE_BY_USER_ID, UPSERT_PROFILE


DEFAULT_PROFILE = {
    "level": 1,
    "exp": 0,
    "expbar": 10,
    "strength": 1,
    "health": 1,
    "agility": 1,
    "hp": 11,
    "maxhp": 11,
    "point": 0,
    "stage": 1,
    "reached_stage": 1,
}


def upsert_profile(
    user_id,
    nickname,
    level,
    exp,
    expbar,
    strength,
    health,
    agility,
    hp,
    maxhp,
    point,
    stage,
    reached_stage,
    updated_at,
):
    with get_connection() as connection:
        connection.execute(
            UPSERT_PROFILE,
            (user_id, nickname, level, exp, expbar, strength, health, agility, hp, maxhp, point, stage, reached_stage, updated_at),
        )
        connection.commit()


def ensure_profile(user_id, nickname):
    profile = find_profile_by_user_id(user_id)
    now = int(time.time())
    if profile is None:
        upsert_profile(
            user_id,
            nickname,
            DEFAULT_PROFILE["level"],
            DEFAULT_PROFILE["exp"],
            DEFAULT_PROFILE["expbar"],
            DEFAULT_PROFILE["strength"],
            DEFAULT_PROFILE["health"],
            DEFAULT_PROFILE["agility"],
            DEFAULT_PROFILE["hp"],
            DEFAULT_PROFILE["maxhp"],
            DEFAULT_PROFILE["point"],
            DEFAULT_PROFILE["stage"],
            DEFAULT_PROFILE["reached_stage"],
            now,
        )
        return find_profile_by_user_id(user_id)

    if profile["nickname"] != nickname:
        upsert_profile(
            user_id,
            nickname,
            profile["level"],
            profile["exp"],
            profile["expbar"],
            profile["strength"],
            profile["health"],
            profile["agility"],
            profile["hp"],
            profile["maxhp"],
            profile["point"],
            profile["stage"],
            profile["reached_stage"],
            now,
        )
        profile = find_profile_by_user_id(user_id)
    return profile


def find_profile_by_user_id(user_id):
    with get_connection() as connection:
        row = connection.execute(SELECT_PROFILE_BY_USER_ID, (user_id,)).fetchone()
    if row is None:
        return None
    return {
        "userId": row["userId"],
        "nickname": row["nickname"],
        "level": row["level"],
        "exp": row["exp"],
        "expbar": row["expbar"],
        "strength": row["strength"],
        "health": row["health"],
        "agility": row["agility"],
        "hp": row["hp"],
        "maxhp": row["maxhp"],
        "point": row["point"],
        "stage": row["stage"],
        "reached_stage": row["reached_stage"],
        "updatedAt": row["updatedAt"],
    }
