# hub-v1

`hub-v1`는 실제 게임이 진행되는 허브 서버입니다. 클라이언트 접속을 받고, 채팅과 던전 전투를 처리하며, 플레이어 상태를 `server-v1`의 세션/유저 정보와 연결합니다.

## 주요 기능

- `server-v1`에 게임 서버 등록
- heartbeat / reconnect 관리
- 클라이언트 WebSocket 접속 처리
- 멤버 정보 전달
- 채팅 로그 전송 및 새 채팅 브로드캐스트
- 던전 전투 처리
- 경험치, 레벨업, 스탯, HP / maxHP 반영
- 플레이어 프로필 동기화

## 동작 흐름

1. 시작 시 `server-v1`의 `/servers/register`에 서버를 등록
2. `server-v1`와 WebSocket으로 upstream 연결
3. 클라이언트가 `/connect?sessionId=...`로 접속
4. 세션 정보를 확인한 뒤 플레이어 프로필을 내려줌
5. 채팅, 던전, 스탯 업그레이드를 중계

## 주요 모듈

- `main.py`: 허브 서버 진입점
- `db/`: 허브 서버용 SQLite 데이터 계층
- `db/sql_bricks/`: SQL 조각 생성 보조 모듈

## 설정

- `REGISTER_SERVER_ADDRESS`: `server-v1` 주소
- `HUB_ADDRESS`: 클라이언트 접속 주소
- `SERVER_SOCKET_PATH`: upstream WebSocket 경로
- `PING_INTERVAL_SECONDS`: heartbeat 간격
- `RECONNECT_DELAY_SECONDS`: 재연결 대기 시간

## 실행

```bash
cd hub-v1
python main.py
```

## 참고

- `websockets` 패키지가 필요합니다.
- 서버 이름은 중복되면 등록되지 않습니다.
- `maxium` 값은 허브가 수용 가능한 최대 서버 수를 의미합니다.

