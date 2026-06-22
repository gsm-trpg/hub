import asyncio
import json
import math
import random
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

import websockets
from websockets.legacy.server import serve

from config import (
    HUB_ADDRESS,
    MAXIUM,
    NAME,
    PING_INTERVAL_SECONDS,
    RECONNECT_DELAY_SECONDS,
    REGISTER_SERVER_ADDRESS,
    REGISTER_SERVER_PATH,
    SERVER_SOCKET_PATH,
    SSL,
    VERSION,
)
from db import (
    append_chat_message,
    delete_enemy_by_user_id,
    ensure_enemy,
    ensure_profile,
    find_enemy_by_user_id,
    initialize_database,
    list_recent_chatlogs,
    set_connection_active,
    set_connection_offline,
    upsert_connection,
    upsert_enemy,
    upsert_profile,
)


def _request_json(method, path, payload=None):
    url = f"{REGISTER_SERVER_ADDRESS}{path}"
    data = None
    headers = {}

    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"

    request = Request(url, data=data, headers=headers, method=method)

    try:
        with urlopen(request, timeout=10) as response:
            raw = response.read().decode("utf-8")
            return response.status, json.loads(raw) if raw else None
    except HTTPError as error:
        raw = error.read().decode("utf-8")
        try:
            parsed = json.loads(raw) if raw else None
        except Exception:
            parsed = {"raw": raw}
        return error.code, parsed
    except URLError as error:
        raise RuntimeError(f"network error: {error.reason}") from error


def _build_socket_url(server_id):
    parsed = urlparse(REGISTER_SERVER_ADDRESS)
    scheme = "wss" if parsed.scheme == "https" or SSL else "ws"
    host = parsed.netloc or parsed.path
    return f"{scheme}://{host}{SERVER_SOCKET_PATH}?id={server_id}"


def register_server():
    payload = {
        "ssl": SSL,
        "address": HUB_ADDRESS,
        "version": VERSION,
        "name": NAME,
        "maxium": MAXIUM,
    }
    status_code, data = _request_json("POST", REGISTER_SERVER_PATH, payload)
    if status_code != 201 or not isinstance(data, dict) or not data.get("success"):
        raise RuntimeError(
            data.get("message", "failed to register server") if isinstance(data, dict) else "failed to register server"
        )
    return data


def _profile_payload(profile):
    return {
        "userId": profile["userId"],
        "nickname": profile["nickname"],
        "level": profile["level"],
        "exp": profile["exp"],
        "expbar": profile["expbar"],
        "strength": profile["strength"],
        "health": profile["health"],
        "agility": profile["agility"],
        "hp": profile["hp"],
        "maxhp": profile["maxhp"],
        "point": profile["point"],
        "stage": profile["stage"],
        "reached_stage": profile["reached_stage"],
    }


def _enemy_payload(enemy):
    if enemy is None:
        return {}
    return {
        "userId": enemy.get("userId"),
        "stage": enemy["stage"],
        "currentHp": enemy["currentHp"],
        "maxHp": enemy["maxHp"],
        "strength": enemy["strength"],
        "health": enemy["health"],
        "agility": enemy["agility"],
    }


def _enemy_max_hp(stage):
    stage_value = max(1, int(stage))
    return int(round(10 + math.pow(1.2, stage_value) * stage_value))


def _build_enemy(stage):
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


def _player_max_hp(health):
    h = max(1, int(health))
    return int(round(10 + math.pow(1.2, h) * h))


def _player_damage(strength, agility):
    base_damage = math.floor(math.pow(1.4, max(0, int(strength))) * (0.85 + random.random() * 0.5))
    crit_chance = float(max(0, int(agility))) / float(max(1, int(agility) + 86))
    critical = random.random() < crit_chance
    return base_damage * 2 if critical else base_damage, critical


def _enemy_damage(strength):
    return math.floor(math.pow(1.4, max(0, int(strength))) * (0.85 + random.random() * 0.5))


def _level_up_profile(profile):
    leveled = False
    while profile["exp"] >= profile["expbar"]:
        profile["exp"] -= profile["expbar"]
        profile["level"] += 1
        profile["point"] += 3
        profile["hp"] = profile["maxhp"]
        profile["expbar"] = max(1, math.floor(profile["expbar"] * 1.2))
        leveled = True
    return leveled


def _apply_stat_upgrade(profile, stat_key, amount):
    amount = max(0, int(amount or 0))
    if amount <= 0:
        return profile

    if stat_key not in {"strength", "health", "agility"}:
        return profile

    if profile["point"] < amount:
        amount = profile["point"]
    if amount <= 0:
        return profile

    profile[stat_key] += amount
    profile["point"] -= amount

    if stat_key == "health":
        new_maxhp = _player_max_hp(profile["health"])
        new_hp = max(1, round(new_maxhp * (profile["hp"] / max(1, profile["maxhp"]))))
        profile["maxhp"] = new_maxhp
        profile["hp"] = min(new_maxhp, new_hp)

    return profile


def _read_int_field(data, key, fallback):
    if key not in data or data[key] is None:
        return int(fallback)
    try:
        return int(data[key])
    except (TypeError, ValueError):
        return int(fallback)


class ServerBridge:
    def __init__(self):
        self._ws = None
        self._lock = asyncio.Lock()
        self._closed = asyncio.Event()
        self._ping_task = None
        self.server_id = None
        self._active_sessions = set()

    async def connect(self, server_id):
        self.server_id = server_id
        socket_url = _build_socket_url(server_id)
        self._ws = await websockets.connect(socket_url)
        await self._ws.send(json.dumps({"method": "INIT", "data": {"id": server_id}}, ensure_ascii=False))
        self._closed.clear()
        self._ping_task = asyncio.create_task(self._ping_loop())

    async def _ping_loop(self):
        try:
            while True:
                await asyncio.sleep(PING_INTERVAL_SECONDS)
                async with self._lock:
                    if self._ws is None:
                        return
                    await self._ws.send(json.dumps({"method": "PING", "data": {}}, ensure_ascii=False))
        except Exception:
            pass
        finally:
            self._closed.set()

    async def request_member(self, session_id):
        async with self._lock:
            if self._ws is None:
                raise RuntimeError("server bridge is closed")

            await self._ws.send(
                json.dumps(
                    {
                        "method": "MEMBER",
                        "data": {"sessionId": session_id},
                    },
                    ensure_ascii=False,
                )
            )

            while True:
                message = await asyncio.wait_for(self._ws.recv(), timeout=10)
                try:
                    decoded = json.loads(message)
                except json.JSONDecodeError:
                    continue

                if not isinstance(decoded, dict):
                    continue

                if str(decoded.get("method") or "").upper() != "MEMBER":
                    continue

                data = decoded.get("data") or {}
                if not isinstance(data, dict):
                    continue
                return data

    async def send_method(self, method, data):
        async with self._lock:
            if self._ws is None:
                raise RuntimeError("server bridge is closed")
            await self._ws.send(
                json.dumps(
                    {
                        "method": method,
                        "data": data,
                    },
                    ensure_ascii=False,
                )
            )

    async def join_session(self, session_id):
        if session_id in self._active_sessions:
            return
        await self.send_method("JOIN", {"sessionId": session_id})
        self._active_sessions.add(session_id)

    async def leave_session(self, session_id):
        if session_id not in self._active_sessions:
            return
        try:
            await self.send_method("LEAVE", {"sessionId": session_id})
        finally:
            self._active_sessions.discard(session_id)

    async def close(self):
        async with self._lock:
            ws = self._ws
            self._ws = None
            if ws is not None:
                try:
                    await ws.close()
                except Exception:
                    pass
        if self._ping_task is not None:
            self._ping_task.cancel()
            await asyncio.gather(self._ping_task, return_exceptions=True)
        self._closed.set()

    async def wait_closed(self):
        await self._closed.wait()


class HubRuntime:
    def __init__(self, bridge):
        self.bridge = bridge
        self.clients = {}
        self.lock = asyncio.Lock()

    async def register_client(self, session_id, websocket, user_id, nickname):
        async with self.lock:
            self.clients[session_id] = {
                "websocket": websocket,
                "userId": user_id,
                "nickname": nickname,
            }

    async def unregister_client(self, session_id):
        async with self.lock:
            self.clients.pop(session_id, None)

    async def send_chatlog(self, websocket, user_id):
        chatlogs = [
            {
                "msg": row["message"],
                "nickname": row["nickname"],
                "userId": row["userId"],
                "isMine": row["userId"] == user_id,
            }
            for row in list_recent_chatlogs()
        ]
        await websocket.send(
            json.dumps(
                {
                    "method": "CHATLOG",
                    "data": {"chatlogs": chatlogs},
                },
                ensure_ascii=False,
            )
        )

    async def broadcast_message(self, sender_session_id, sender_user_id, nickname, message):
        append_chat_message(sender_user_id, sender_session_id, nickname, message)
        async with self.lock:
            clients = list(self.clients.items())

        payloads = []
        for session_id, _client in clients:
            client_user_id = _client["userId"]
            payloads.append(
                (
                    session_id,
                    json.dumps(
                        {
                            "method": "MSG",
                            "data": {
                                "msg": message,
                                "nickname": nickname,
                                "userId": client_user_id,
                                "isMine": client_user_id == sender_user_id,
                            },
                        },
                        ensure_ascii=False,
                    ),
                )
            )

        for session_id, payload in payloads:
            async with self.lock:
                client = self.clients.get(session_id)
            if client is None:
                continue
            try:
                await client["websocket"].send(payload)
            except Exception:
                continue


async def run_upstream_bridge(server_id):
    bridge = ServerBridge()
    await bridge.connect(server_id)
    return bridge


async def client_socket_handler(websocket, path, runtime):
    parsed = urlparse(path)
    if parsed.path != "/connect":
        await websocket.close()
        return

    query = parse_qs(parsed.query, keep_blank_values=True)
    session_id = (query.get("sessionId", [""])[-1] or "").strip()
    if not session_id:
        await websocket.close()
        return

    try:
        member = await runtime.bridge.request_member(session_id)
    except Exception:
        await websocket.close()
        return

    user_id = member.get("userId")
    nickname = member.get("nickname", "")
    if user_id is None or not nickname:
        await websocket.close()
        return

    profile = ensure_profile(user_id, nickname)
    now = int(time.time())
    correct_maxhp = _player_max_hp(profile["health"])
    if profile["maxhp"] != correct_maxhp:
        profile["maxhp"] = correct_maxhp
        if profile["hp"] > correct_maxhp:
            profile["hp"] = correct_maxhp
        upsert_profile(
            user_id, profile["nickname"], profile["level"], profile["exp"], profile["expbar"],
            profile["strength"], profile["health"], profile["agility"],
            profile["hp"], profile["maxhp"], profile["point"], profile["stage"], profile["reached_stage"],
            now,
        )

    try:
        await runtime.bridge.join_session(session_id)
    except Exception:
        await websocket.close()
        return

    upsert_connection(session_id, user_id, nickname, status="offline", connected_at=None, disconnected_at=None, last_seen_at=None)
    set_connection_active(session_id, now)

    try:
        await websocket.send(
            json.dumps(
                {
                    "method": "MEMBER",
                    "data": {"sessionId": session_id, **_profile_payload(profile)},
                },
                ensure_ascii=False,
            )
        )
        await runtime.send_chatlog(websocket, user_id)

        await runtime.register_client(session_id, websocket, user_id, nickname)
        if find_enemy_by_user_id(user_id) is not None:
            delete_enemy_by_user_id(user_id)

        async for raw_message in websocket:
            set_connection_active(session_id, int(time.time()))
            try:
                decoded = json.loads(raw_message)
            except json.JSONDecodeError:
                continue

            if not isinstance(decoded, dict):
                continue

            method = str(decoded.get("method") or "").upper()
            data = decoded.get("data") or {}
            if method == "WRITE":
                message = (data.get("msg") or "").strip() if isinstance(data, dict) else ""
                if not message:
                    continue
                await runtime.broadcast_message(session_id, user_id, nickname, message)
            elif method == "CHATLOG":
                await runtime.send_chatlog(websocket, user_id)
            elif method == "DUNGEON_ENTER":
                profile = ensure_profile(user_id, nickname)
                enemy = ensure_enemy(user_id, profile["stage"])
                await websocket.send(
                    json.dumps(
                        {
                            "method": "DUNGEON_STATE",
                            "data": {
                                "player": _profile_payload(profile),
                                "enemy": _enemy_payload(enemy),
                                "effects": [],
                            },
                        },
                        ensure_ascii=False,
                    )
                )
            elif method == "DUNGEON_EXIT":
                delete_enemy_by_user_id(user_id)
            elif method == "DUNGEON_ATTACK":
                if not isinstance(data, dict):
                    continue
                x = int(data.get("x", 0) or 0)
                y = int(data.get("y", 0) or 0)
                profile = ensure_profile(user_id, nickname)
                client_stage = int(data.get("stage", profile["stage"]) or profile["stage"])
                client_stage = max(1, min(client_stage, profile["reached_stage"]))
                profile["stage"] = client_stage
                enemy = ensure_enemy(user_id, client_stage)
                if enemy is None:
                    enemy = _build_enemy(profile["stage"])
                player_damage, critical = _player_damage(profile["strength"], profile["agility"])
                enemy["currentHp"] = max(0, int(enemy["currentHp"]) - int(player_damage))
                effects = [
                    {
                        "x": x,
                        "y": y,
                        "text": str(player_damage),
                        "color": "#ff4444" if critical else "#ffffff",
                        "scale": 1.2 if critical else 1.0,
                        "duration": 500,
                    }
                ]
                player_died = False
                enemy_defeated = False

                if enemy["currentHp"] <= 0:
                    enemy_defeated = True
                    profile["exp"] += client_stage
                    profile["reached_stage"] = max(profile["reached_stage"], client_stage + 1)
                    profile["hp"] = profile["maxhp"]
                    _level_up_profile(profile)
                    enemy = _build_enemy(client_stage)
                else:
                    enemy_damage = _enemy_damage(enemy["strength"])
                    profile["hp"] = max(0, int(profile["hp"]) - int(enemy_damage))
                    if profile["hp"] <= 0:
                        player_died = True
                        profile["hp"] = profile["maxhp"]
                        profile["exp"] = 0
                        enemy = _build_enemy(profile["stage"])
                    else:
                        enemy["currentHp"] = int(enemy["currentHp"])

                now = int(time.time())
                upsert_profile(
                    user_id,
                    profile["nickname"],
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
                upsert_enemy(
                    user_id,
                    enemy["stage"],
                    enemy["currentHp"],
                    enemy["maxHp"],
                    enemy["strength"],
                    enemy["health"],
                    enemy["agility"],
                )
                await websocket.send(
                    json.dumps(
                        {
                            "method": "DUNGEON_STATE",
                            "data": {
                                "player": _profile_payload(profile),
                                "enemy": _enemy_payload(enemy),
                                "effects": effects,
                                "result": {
                                    "playerDied": player_died,
                                    "enemyDefeated": enemy_defeated,
                                },
                            },
                        },
                        ensure_ascii=False,
                    )
                )
            elif method == "STAT_UP":
                if not isinstance(data, dict):
                    continue
                stat_key = str(data.get("statKey") or "").strip()
                amount = int(data.get("amount", 0) or 0)
                profile = ensure_profile(user_id, nickname)
                profile = _apply_stat_upgrade(profile, stat_key, amount)
                now = int(time.time())
                upsert_profile(
                    user_id,
                    profile["nickname"],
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
                await websocket.send(
                    json.dumps(
                        {
                            "method": "PROFILE_STATE",
                            "data": {"profile": _profile_payload(profile)},
                        },
                        ensure_ascii=False,
                    )
                )
            elif method == "PROFILE_SYNC":
                if not isinstance(data, dict):
                    continue
                profile = ensure_profile(user_id, nickname)
                profile["level"] = _read_int_field(data, "level", profile["level"])
                profile["exp"] = _read_int_field(data, "exp", profile["exp"])
                profile["expbar"] = _read_int_field(data, "expbar", profile["expbar"])
                profile["strength"] = _read_int_field(data, "strength", profile["strength"])
                profile["health"] = _read_int_field(data, "health", profile["health"])
                profile["agility"] = _read_int_field(data, "agility", profile["agility"])
                profile["hp"] = _read_int_field(data, "hp", profile["hp"])
                profile["maxhp"] = _read_int_field(data, "maxhp", profile["maxhp"])
                profile["point"] = _read_int_field(data, "point", profile["point"])
                profile["stage"] = _read_int_field(data, "stage", profile["stage"])
                profile["reached_stage"] = _read_int_field(data, "reached_stage", profile["reached_stage"])
                now = int(time.time())
                upsert_profile(
                    user_id,
                    profile["nickname"],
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
                await websocket.send(
                    json.dumps(
                        {
                            "method": "PROFILE_STATE",
                            "data": {"profile": _profile_payload(profile)},
                        },
                        ensure_ascii=False,
                    )
                )
    except Exception:
        pass
    finally:
        await runtime.unregister_client(session_id)
        try:
            await runtime.bridge.leave_session(session_id)
        except Exception:
            pass
        delete_enemy_by_user_id(user_id)
        set_connection_offline(session_id, int(time.time()))


async def run_client_server(runtime):
    host, port_text = HUB_ADDRESS.split(":", 1)
    port = int(port_text)

    async def _handler(websocket, path):
        await client_socket_handler(websocket, path, runtime)

    async with serve(_handler, host, port):
        await runtime.bridge.wait_closed()


async def run_session():
    registered = register_server()
    server_id = registered["id"]
    print(f"registered: {server_id}", flush=True)

    bridge = await run_upstream_bridge(server_id)
    runtime = HubRuntime(bridge)
    client_task = asyncio.create_task(run_client_server(runtime))
    closed_task = asyncio.create_task(bridge.wait_closed())

    done, pending = await asyncio.wait({client_task, closed_task}, return_when=asyncio.FIRST_COMPLETED)

    for task in pending:
        task.cancel()
    await bridge.close()
    await asyncio.gather(*pending, return_exceptions=True)
    await asyncio.gather(*done, return_exceptions=True)


async def main_loop():
    initialize_database()
    while True:
        try:
            await run_session()
        except Exception as error:
            print(f"hub error: {error}", flush=True)
            await asyncio.sleep(RECONNECT_DELAY_SECONDS)


if __name__ == "__main__":
    asyncio.run(main_loop())
