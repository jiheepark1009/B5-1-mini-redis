# B5-1 Mini Redis

해시맵 · 이중 연결 리스트 · 최소 힙을 **밑바닥부터 직접 구현**하고, 그 위에서 Redis의 **LRU 자동 제거**와 **TTL 만료**가 어떻게 동작하는지 확인하는 CLI 기반 In-Memory Key-Value 저장소입니다.

- Python 3.8+ / 외부 라이브러리 없음
- `dict`, `set`, `collections` 미사용 (명령어 테이블까지 직접 만든 해시맵으로 구현)
- 네트워크 · 파일 저장 · 동시성 처리는 구현하지 않음 (요구사항 범위 밖)

---

## 1. 실행 방법

```bash
python3 main.py                              # REPL 실행 (exit / quit 으로 종료)
python3 main.py < demo/scenario.txt          # 준비된 시나리오를 한 번에 실행
python3 -m unittest discover -s tests -t .   # 테스트 43개 실행
```

---

## 2. 한눈에 보는 구조

세 자료구조가 **한 키를 서로 다른 관점으로** 가리킵니다.

```
                         ┌───────────── HashMap (key → _Item) ─────────────┐
 SET/GET/DEL ──────────▶ │  "name" → _Item(value, expire_at, node) ───┐    │   ① 조회  O(1) 평균
                         └─────────────────────────────────────────────┼────┘
                                                                       │ node 참조
 LRU 리스트 (앞=최근, 뒤=가장 오래됨)                                    ▼
   head ⇄ [name] ⇄ [age] ⇄ [city] ⇄ tail                                    ② 갱신 O(1) (move_to_front)
                                    ▲ 메모리 초과 시 여기(맨 뒤)부터 제거

 TTL 최소 힙   (expire_at, key) 중 가장 작은 값이 루트                        ③ 가장 빠른 만료 찾기 O(1), 삽입/삭제 O(log n)
```

| 질문 | 담당 구조 | 이유 |
|---|---|---|
| 키로 값을 찾기 | **해시맵** | 해시로 버킷 위치를 바로 계산 |
| 가장 오래 안 쓴 키 찾기/갱신 | **이중 연결 리스트** | 노드 참조를 알면 탐색 없이 O(1)로 빼서 앞에 붙임 |
| 가장 먼저 만료될 키 찾기 | **최소 힙** | 루트가 항상 최소 `expire_at` |

### 파일 구성

```
B5-1-mini-redis/
├── main.py                       # 진입점 (REPL 시작)
├── mini_redis/
│   ├── doubly_linked_list.py     # 이중 연결 리스트 (Node: prev/next/data)
│   ├── hash_map.py               # 해시맵: djb2 해시 + 체이닝 + 2배 확장
│   ├── min_heap.py               # 최소 힙: push/pop/peek/size, _heapify_up/down
│   ├── store.py                  # 엔진: 3개 자료구조 조합, used_memory, LRU 제거, TTL
│   ├── commands.py               # 명령어 실행 + Redis 스타일 출력 + 에러 표준
│   ├── parser.py                 # 토큰화(따옴표 지원), 엄격한 정수 파싱
│   ├── cli.py                    # REPL (mini-redis> 프롬프트)
│   ├── dynamic_array.py          # [보너스 1] 동적 배열 (capacity 2배 확장)
│   ├── binary_tree.py            # [보너스 3] 이진 트리 + 전위/중위/후위/레벨 순회
│   ├── bst.py                    # [보너스 4] 이진 탐색 트리
│   └── pubsub.py                 # [보너스 5] PUBLISH / SUBSCRIBE
├── tests/                        # 자료구조 · 명령어 · 엣지 케이스 테스트
├── demo/scenario.txt             # 시연용 입력 스크립트
└── STACK_QUEUE_DEQUE.md          # [보너스 2] 스택/큐/덱 정리
```

---

## 3. 지원 명령어

| 분류 | 명령어 | 출력 예 |
|---|---|---|
| String | `SET key value` | `OK` / OOM 에러 |
| | `GET key` | `"value"` / `(nil)` |
| | `DEL key` | `(integer) 1` / `(integer) 0` |
| | `EXISTS key` | `(integer) 1` / `(integer) 0` |
| | `DBSIZE` | `(integer) N` |
| | `KEYS` (`KEYS *`) | `1) "a"` … / `(empty array)` (패턴 매칭은 미구현) |
| 메모리 | `CONFIG SET maxmemory bytes` | `OK` (0 = 무제한) |
| | `INFO memory` | `used_memory` / `maxmemory` / `evicted_keys` |
| TTL | `EXPIRE key seconds` | `(integer) 1` / `(integer) 0` |
| | `TTL key` | 남은 초 / `-1`(TTL 없음) / `-2`(키 없음) |
| 보너스 | `PUBLISH` / `SUBSCRIBE` / `UNSUBSCRIBE` | Redis 스타일 배열 출력 |
| 기타 | `CONFIG GET maxmemory`, `HELP`, `exit`, `quit` | |

값에는 공백 없는 토큰 또는 `"큰따옴표로 감싼 값"`(`\"` `\\` `\n` 이스케이프 지원)을 쓸 수 있습니다. 명령어 이름은 대소문자를 구분하지 않습니다.

### 에러 표준

```
(error) ERR unknown command 'FOO'
(error) ERR wrong number of arguments for 'get' command
(error) ERR value is not an integer or out of range
(error) OOM command not allowed when used_memory > 'maxmemory'
```

---

## 4. 핵심 동작 원리

### 4-1. 해시맵 (`hash_map.py`)
- **해시 함수(djb2)**: `h = 5381` → 키의 UTF-8 바이트 `b`마다 `h = h*33 + b` (32비트 마스크) → `h % 버킷 수` = 인덱스
- **체이닝**: 버킷 한 칸이 이중 연결 리스트. 같은 인덱스에 걸린 키는 리스트에 이어 붙이고, 조회 시 리스트를 훑어 `key`를 비교
- **확장**: `size / capacity > 0.75` 이면 버킷을 **2배**로 늘리고, 인덱스는 `% capacity` 에 의존하므로 모든 엔트리를 **재해싱**

### 4-2. 이중 연결 리스트 (`doubly_linked_list.py`)
`insert_front / insert_back / remove_front / remove_back / remove_node / move_to_front` 모두 포인터 몇 개만 바꾸는 **O(1)**. 해시맵이 `key → 노드` 참조를 들고 있으므로 "조회(해시) + 갱신(리스트 이동)"이 O(1)로 끝나 **O(1) LRU**가 됩니다.

### 4-3. 최소 힙 (`min_heap.py`)
`(expire_at, key)` 튜플을 비교하면 `expire_at`이 작은 순서입니다. 완전 이진 트리를 배열로 표현(부모 `(i-1)//2`, 자식 `2i+1`, `2i+2`)하고 `_heapify_up/_heapify_down`으로 속성을 복구합니다.

### 4-4. TTL (힙 + lazy deletion)
- `EXPIRE` → 아이템에 `expire_at` 기록 + 힙에 `(expire_at, key)` push
- **모든 명령어 실행 전** `purge_expired()`: 루트가 현재 시각 이하이면 pop → 아이템의 `expire_at`과 같은 경우에만 삭제 (만료 없으면 `peek` 한 번으로 종료)
- `DEL` / 덮어쓰기 `SET` / `EXPIRE` 재설정으로 힙에 남은 옛 기록은 **지금 지우지 않고**, 나중에 나왔을 때 `expire_at`이 다르면 무효로 버립니다 (lazy deletion)
- 그래서 `GET` 시 만료 키는 먼저 삭제 → `(nil)` 이고 **LRU는 갱신하지 않습니다**

### 4-5. 메모리 관리 + LRU 제거
```
used_memory = Σ ( len(utf8(key)) + len(utf8(value)) )      # 자료구조 오버헤드 제외
```
1. `SET`: 새 엔트리 크기가 `maxmemory`보다 크면 **저장하지 않고 OOM** (기존 데이터 보존)
2. 저장하며 `used_memory` 갱신 (덮어쓰기는 `기존 크기 빼고 새 크기 더함`, TTL 삭제, LRU 맨 앞으로)
3. `maxmemory > 0` 이고 `used_memory > maxmemory` 이면 **LRU 맨 뒤부터** 제거하며 `used_memory` 감소, `evicted_keys` +1 을 `used_memory ≤ maxmemory` 가 될 때까지 반복
4. 방금 쓴 키는 맨 앞에 있고 크기 ≤ `maxmemory` 이므로 자기 자신이 제거되는 일은 없음

### 4-6. 규칙 요약
| 상황 | 동작 |
|---|---|
| `SET` 으로 기존 키 덮어쓰기 | TTL 삭제, LRU 갱신 |
| `GET` 성공 | LRU 갱신 (`EXISTS`, `TTL` 은 갱신 안 함) |
| `GET` 만료 키 | 삭제 후 `(nil)`, LRU 갱신 없음 |
| `EXPIRE` 없는 키 | `(integer) 0` |
| `EXPIRE key 0` 이하 | 즉시 삭제 후 `(integer) 1` |
| `DEL` | 데이터 · LRU 에서 제거, TTL 은 무효화 |
| `CONFIG SET maxmemory` 를 현재 사용량보다 작게 | 즉시 LRU 제거로 맞춤 |

---

## 5. 실행 예시

### LRU 자동 제거

```
mini-redis> CONFIG SET maxmemory 20
OK
mini-redis> SET a 1111111          # a: 8바이트
OK
mini-redis> SET b 2222222          # b: 8바이트 (합 16)
OK
mini-redis> GET a                  # a 를 사용 → LRU 는 b 가 됨
"1111111"
mini-redis> SET c 3333333          # 합 24 > 20 → 가장 오래된 b 제거
OK
mini-redis> KEYS
1) "c"
2) "a"
mini-redis> INFO memory
# Memory
used_memory:16
maxmemory:20
evicted_keys:1
mini-redis> SET big "this is definitely more than twenty bytes"
(error) OOM command not allowed when used_memory > 'maxmemory'
```

### TTL

```
mini-redis> SET t temp
OK
mini-redis> EXPIRE t 3
(integer) 1
mini-redis> TTL t
(integer) 3
   ... 3초 후 ...
mini-redis> GET t
(nil)
mini-redis> TTL t
(integer) -2
```

### 시연 순서 추천 (README ↔ 실행 화면)
1. §2 구조도를 보며 세 자료구조의 역할 설명
2. `SET / GET / EXISTS / DBSIZE / KEYS / DEL` 기본 동작
3. §5 LRU 예시를 그대로 입력 → `KEYS` 순서와 `INFO memory` 변화 확인
4. `EXPIRE / TTL` 후 대기 → 만료 확인, 덮어쓰기 시 TTL 초기화(`TTL` → `-1`) 확인
5. 에러 케이스: `FOO`, `GET`, `EXPIRE a abc`, `CONFIG SET maxmemory abc`, OOM

---

## 6. 보너스 과제

| # | 내용 | 위치 |
|---|---|---|
| 1 | 동적 배열 (append/get/set/remove, capacity 2배) → 해시맵 버킷 테이블과 힙 저장소에 적용 | `mini_redis/dynamic_array.py` |
| 2 | 스택/큐/덱 조사 문서 | `STACK_QUEUE_DEQUE.md` |
| 3 | 이진 트리 + 전위/중위/후위/레벨 순회 (힙 배열 → 트리 변환 포함) | `mini_redis/binary_tree.py` |
| 4 | BST 삽입/탐색/삭제/중위 정렬/범위 조회 | `mini_redis/bst.py` |
| 5 | `PUBLISH` / `SUBSCRIBE` (구독자별 메시지 큐 = 이중 연결 리스트) | `mini_redis/pubsub.py` |

Pub/Sub 은 한 REPL 세션이 하나의 클라이언트이므로, 구독 중인 세션에서 `PUBLISH` 하면 메시지가 명령 결과 뒤에 바로 출력됩니다.

```
mini-redis> SUBSCRIBE news
1) "subscribe"
2) "news"
3) (integer) 1
mini-redis> PUBLISH news "hello"
(integer) 1
1) "message"
2) "news"
3) "hello"
```

---

## 7. 알려진 한계

- 해시맵 키는 문자열만 지원 (Redis 키 모델과 동일하게 단순화)
- 힙에 쌓인 무효 기록(lazy deletion)은 해당 만료 시각이 지나야 정리되므로, `EXPIRE` 를 반복 호출하면 힙이 일시적으로 커질 수 있음
- BST 는 균형을 맞추지 않으므로 정렬된 입력에서는 O(n) 으로 퇴화
- `KEYS` 는 패턴 매칭 없이 전체 키(`*`)만 지원
