import math
import time

from db.connection import get_connection
from db.sql_bricks.enemy import (
    CREATE_ENEMIES_TABLE,
    DELETE_ENEMY_BY_USER_ID,
    SELECT_ENEMY_BY_USER_ID,
    UPSERT_ENEMY,
)


def _enemy_max_hp(stage):
    health = max(1, int(stage))
    strength = max(1, int(stage))
    return int(round(10 + math.pow(1.2, health) * strength))


def build_enemy_for_stage(stage):
    stage_value = max(1, int(stage))
    max_hp = _enemy_max_hp(stage_value)
    return {
        "stage": stage_value,
        "currentHp": max_hp,
        "maxHp": max_hp,
        "strength": stage_value,
        "health": stage_value,
        "agility": 0,
    }


def upsert_enemy(user_id, stage, current_hp, max_hp, strength, health, agility):
    with get_connection() as connection:
        connection.execute(
            UPSERT_ENEMY,
            (user_id, stage, current_hp, max_hp, strength, health, agility, int(time.time())),
        )
        connection.commit()


def ensure_enemy(user_id, stage):
    enemy = find_enemy_by_user_id(user_id)
    if enemy is None or int(enemy["stage"]) != int(stage):
        enemy = build_enemy_for_stage(stage)
        upsert_enemy(
            user_id,
            enemy["stage"],
            enemy["currentHp"],
            enemy["maxHp"],
            enemy["strength"],
            enemy["health"],
            enemy["agility"],
        )
        return find_enemy_by_user_id(user_id)
    return enemy


def find_enemy_by_user_id(user_id):
    with get_connection() as connection:
        row = connection.execute(SELECT_ENEMY_BY_USER_ID, (user_id,)).fetchone()
    if row is None:
        return None
    return {
        "userId": row["userId"],
        "stage": row["stage"],
        "currentHp": row["currentHp"],
        "maxHp": row["maxHp"],
        "strength": row["strength"],
        "health": row["health"],
        "agility": row["agility"],
        "updatedAt": row["updatedAt"],
    }


def delete_enemy_by_user_id(user_id):
    with get_connection() as connection:
        connection.execute(DELETE_ENEMY_BY_USER_ID, (user_id,))
        connection.commit()
