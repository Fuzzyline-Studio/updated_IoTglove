# 컨택 부활 돕기(`revival_cooldown`) 실패 시 재시도 설계

- 날짜: 2026-12-05
- 기준: 펌웨어 `updated_IoTglove` main `0a359fe`(v1.2.4-dev.32), 서버
  `Fuzzyline-Studio/fuzzyline-core` `bd9c784`
- 상태: **보류.** 서버 수정이 먼저 필요하다. 서버를 세 매장에 배포한 뒤 펌웨어를 수정한다.

## 문제

생존자가 유령에게 컨택하면 생존자 글러브가 `revival_cooldown` Situation을 보낸다.
펌웨어는 전송 **전에** "이 유령은 이미 도움" 기록을 남긴다
(`ShouldSendRevivalCooldown`, `sensor.ino:156`, 호출부 `sensor.ino:390`).
전송 결과는 확인하지 않는다.

WiFi는 연결돼 있는데 요청이 실패하면(약신호 타임아웃, 서버 재시작 등) 기록만 남는다.
그러면 그 생존자는 같은 유령을 기록 만료(유령의 부활 시간)까지 다시 도울 수 없다.
결국 그 부활 사이클의 도움이 사라진다.

## 이미 괜찮은 경우 (수정 불필요)

- **WiFi가 끊긴 동안의 컨택:** 서버 조회가 건너뛰어져서 기록에는 옛날 `lives_lost` 값이나
  -1이 남는다. 재연결 뒤 다시 컨택하면 실제 값과 달라서 "새 사이클"로 보고 허용한다.
  세 매장(badland_error, city_error, error) 모두 error 규칙이라, 태그될 때마다
  서버가 `lives_lost`를 +1 한다.
- 끊긴 동안에도 3초 성공 화면(pgSurConnect)은 뜬다. 하지만 서버에는 전달되지 않는다.
  이건 화면만의 문제라 이번 범위에서 선택 사항이다.

## 글러브만 고치면 안 되는 이유

`HttpRequest`가 `false`를 돌려주는 경우는 두 가지다.

1. 보내지 못함 (WiFi 끊김 등)
2. 서버는 처리했는데 응답을 잃음

펌웨어가 실패할 때 기록을 지우고 다시 보내면, 2번 경우에 같은 도움이 두 번 반영된다.
서버의 `revival_cooldown` 처리에는 사이클 단위 중복 방지가 없다. 있는 것은
`SITUATION_COOLDOWN_MS = 5000`(키 `table:value:key`)뿐이라서, 5초 뒤에 다시 오면
`revival_cooldown_count` +1과 `revival_due_at` 단축이 한 번 더 적용된다.

## 1단계: 서버 수정 (fuzzyline-core)

대상: `store/web-server/esp-routes.js`의 `Situation` → `table === "revival_cooldown"` 처리.

- **같은 생존자(key) × 같은 유령(value) × 같은 부활 사이클**은 한 번만 반영한다.
  - 사이클 식별: 유령 글러브의 `revival_started_at`.
    `enterGloveRevival`이 사이클 시작마다 새로 쓰고 `revival_cooldown_count`를 0으로 만든다.
- **중복 기록은 DB에 둔다.** 메모리 Map이면 서버 재시작 직후의 재시도를 막지 못한다.
  서버 재시작도 실패 원인 중 하나다.
  - 예: `revival_help_log(helper, target, cycle_started_at)`에 UNIQUE 제약을 건다.
  - 중복 기록과 count·due 갱신은 같은 트랜잭션 안에서 처리한다.
  - `SERVER_DB_MIGRATION_NOTES.md` §4에 적힌 `revival_help_log` 안과 같은 방향이다.
- **중복이면 반영 없이 HTTP 200으로 응답한다.** 지금의 무시·중복 응답(`res.end()`)과 같다.
  글러브는 200을 받으면 성공으로 보고 재시도를 멈춘다.
- 오래된 기록 정리: 게임 리셋 때 비우거나, 사이클 키가 달라서 그냥 쌓이게 둔다.

## 2단계: 펌웨어 수정 (서버를 세 매장에 배포한 뒤)

대상: `sensor.ino:390` 부근.

- `has2wifi.Situation(ir_decode_data, "revival_cooldown")`의 결과가 `false`이면, 방금 남긴
  도움 기록을 지운다. 예: `ForgetRevivalHelp(device_name)`를 추가한다.
  그러면 다음 컨택에서 다시 보낸다. 판정 기준이 IR 1회라 바로 재시도된다.
- 선택: `WiFi.status() != WL_CONNECTED`이면 기록·전송·성공 화면을 모두 건너뛴다.
  끊긴 동안 가짜 성공 화면이 뜨지 않게 된다.
- **순서를 지킨다.** 서버보다 펌웨어가 먼저 나가면 2번 경우에 중복 반영이 생긴다.

## 검증

- **서버:**
  - 같은 helper·target·사이클로 두 번(5초 이상 간격) 보낸다. count가 1만 오르는지 본다.
  - 유령이 다시 태그돼 새 사이클이 되면 다시 허용되는지 본다.
  - 다른 생존자의 도움은 따로 반영되는지 본다.
  - 수동 요청 예:
    `has2.php?request=Situation&table=revival_cooldown&key=<생존자>&value=<유령>`
- **현장:**
  - 컨택 직전에 Node 서버를 잠깐 내렸다가 올린다.
  - 같은 생존자가 다시 컨택하면 반영되는지 본다.
  - 유령의 `revival_cooldown_count`가 한 번만 오르는지 본다.

## 하지 않기로 한 것

- 범용 재전송 큐(`legacy-esp32-core`의 `SafeSend`/`SafeSituation`)는 도입하지 않는다.
  - 태그가 뒤늦게 또는 두 번 반영될 위험이 있다.
  - 큐를 비우는 동안 메인 루프가 블로킹된다.
  - 90초 워치독 재부팅 때 큐가 어차피 사라진다.
- 위치 전송(`SendLocationToServer`)은 고치지 않는다. 늦거나 조금 틀려도 괜찮다는 것이
  운영 판단이다.
