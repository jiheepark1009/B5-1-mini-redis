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

세 구조는 서로의 약점을 메웁니다. 해시맵만으로는 가장 오래된 키를 찾으려면 전부 훑어야 하고, 리스트만으로는 특정 키를 찾는 데 O(n)이 걸리며, 둘 다 "언제 만료되는가" 순서는 알려주지 않아 힙이 필요합니다.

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

| `KEYS` 입력 | 지원 여부 | 결과 |
|---|---|---|
| `KEYS`, `KEYS *` | 지원 | 전체 키 목록 (순서 보장 없음) |
| `KEYS user:*` 등 패턴 | 미지원 | `(error) ERR pattern matching is not supported (only '*')` |

### 에러 표준

| 유형 | 발생 조건 | 입력 예 | 출력 |
|---|---|---|---|
| 알 수 없는 명령 | 명령 테이블에 없음 | `FOO` | `(error) ERR unknown command 'FOO'` |
| 인자 개수 | 필요한 개수와 다름 | `GET` | `(error) ERR wrong number of arguments for 'get' command` |
| 정수 파싱 | 정수가 아니거나 `maxmemory` 가 음수 | `EXPIRE a abc` | `(error) ERR value is not an integer or out of range` |
| OOM | 키+값 하나가 `maxmemory` 초과 | `SET big ...` | `(error) OOM command not allowed when used_memory > 'maxmemory'` |
| 따옴표 | 따옴표가 닫히지 않음 | `SET a "x` | `(error) ERR Protocol error: unbalanced quotes in request` |

---

## 4. 핵심 동작 원리

### 4-1. 해시맵 (`hash_map.py`)
- **해시 함수(djb2)**: `h = 5381` → 키의 UTF-8 바이트 `b`마다 `h = h*33 + b` (32비트 마스크) → `h % 버킷 수` = 인덱스
- **체이닝**: 버킷 한 칸이 이중 연결 리스트. 같은 인덱스에 걸린 키는 리스트에 이어 붙이고, 조회 시 리스트를 훑어 `key`를 비교
- **확장**: `size / capacity > 0.75` 이면 버킷을 **2배**로 늘리고, 인덱스는 `% capacity` 에 의존하므로 모든 엔트리를 **재해싱**


예시: 버킷이 8개일 때와 16개로 확장한 뒤의 위치

| 키 | 해시값 | `% 8` | `% 16` |
|---|---|---|---|
| `name` | 2090536006 | **6** | 6 |
| `city` | 2090149662 | **6** | 14 |

```
확장 전 (8칸)    bucket[6]: city ⇄ name          ← 충돌, 체인으로 연결
확장 후 (16칸)   bucket[6]: name    bucket[14]: city   ← 재해싱으로 분리
```
키를 하나씩 넣으면 6개(6/8 = 0.75)까지는 8칸이고, 7번째(7/8 = 0.875)에서 16칸이 됩니다.

### 4-2. 이중 연결 리스트 (`doubly_linked_list.py`)
`insert_front / insert_back / remove_front / remove_back / remove_node / move_to_front` 모두 포인터 몇 개만 바꾸는 **O(1)**. 해시맵이 `key → 노드` 참조를 들고 있으므로 "조회(해시) + 갱신(리스트 이동)"이 O(1)로 끝나 **O(1) LRU**가 됩니다.


```python
lru = DoublyLinkedList()
b = lru.insert_front("b")   # [b]
lru.insert_front("a")       # [a, b]
lru.insert_back("c")        # [a, b, c]
lru.move_to_front(b)        # [b, a, c]
lru.remove_back()           # "c"  → [b, a]
lru.remove_front()          # "b"  → [a]
```

`GET` 한 번이 LRU 순서를 바꾸는 경로:

```
GET a → HashMap.get("a") → _Item(value, node) → lru.move_to_front(node)
                O(1) 평균                              O(1)

  [c] ⇄ [b] ⇄ [a]        →        [a] ⇄ [c] ⇄ [b]
              (제거 후보)                       (제거 후보)
```

### 4-3. 최소 힙 (`min_heap.py`)
`(expire_at, key)` 튜플을 비교하면 `expire_at`이 작은 순서입니다. 완전 이진 트리를 배열로 표현(부모 `(i-1)//2`, 자식 `2i+1`, `2i+2`)하고 `_heapify_up/_heapify_down`으로 속성을 복구합니다.

### 4-4. TTL (힙 + lazy deletion)
- `EXPIRE` → 아이템에 `expire_at` 기록 + 힙에 `(expire_at, key)` push
- **모든 명령어 실행 전** `purge_expired()`: 루트가 현재 시각 이하이면 pop → 아이템의 `expire_at`과 같은 경우에만 삭제 (만료 없으면 `peek` 한 번으로 종료)
- `DEL` / 덮어쓰기 `SET` / `EXPIRE` 재설정으로 힙에 남은 옛 기록은 **지금 지우지 않고**, 나중에 나왔을 때 `expire_at`이 다르면 무효로 버립니다 (lazy deletion)
- 그래서 `GET` 시 만료 키는 먼저 삭제 → `(nil)` 이고 **LRU는 갱신하지 않습니다**


만료를 확인할 때는 전체 키를 훑지 않고 루트만 봅니다. 만료된 것이 없으면 O(1)로 끝나고, k개가 만료됐다면 O(k log n)입니다.

lazy deletion 예시:

```
SET a 1          힙: []
EXPIRE a 5       힙: [(t+5, a)]
EXPIRE a 100     힙: [(t+5, a), (t+100, a)]    a.expire_at = t+100
  ... 10초 후 아무 명령 ...
purge_expired    (t+5, a) pop → a.expire_at 과 다름 → 무시, a 는 유지
```

`GET` 의 세 가지 경로:

| 상황 | 처리 순서 | 출력 | LRU |
|---|---|---|---|
| 키 있음 | 만료 정리 → 조회 성공 → 맨 앞으로 이동 | `"값"` | 갱신 |
| 만료됨 | 만료 정리에서 삭제 → 조회 실패 | `(nil)` | 갱신 안 함 |
| 원래 없음 | 만료 정리 → 조회 실패 | `(nil)` | 갱신 안 함 |

### 4-5. 메모리 관리 + LRU 제거
```
used_memory = Σ ( len(utf8(key)) + len(utf8(value)) )      # 자료구조 오버헤드 제외
```
1. `SET`: 새 엔트리 크기가 `maxmemory`보다 크면 **저장하지 않고 OOM** (기존 데이터 보존)
2. 저장하며 `used_memory` 갱신 (덮어쓰기는 `기존 크기 빼고 새 크기 더함`, TTL 삭제, LRU 맨 앞으로)
3. `maxmemory > 0` 이고 `used_memory > maxmemory` 이면 **LRU 맨 뒤부터** 제거하며 `used_memory` 감소, `evicted_keys` +1 을 `used_memory ≤ maxmemory` 가 될 때까지 반복
4. 방금 쓴 키는 맨 앞에 있고 크기 ≤ `maxmemory` 이므로 자기 자신이 제거되는 일은 없음


예시: `maxmemory` 를 현재 사용량보다 작게 바꾸면 그 자리에서 정리합니다.

```
mini-redis> SET a 1111            # used_memory 5
mini-redis> SET b 2222            # used_memory 10
mini-redis> SET c 3333            # used_memory 15
mini-redis> CONFIG SET maxmemory 10
OK                                # 가장 오래된 a 제거 → used_memory 10, evicted_keys 1
mini-redis> KEYS
1) "c"
2) "b"
mini-redis> INFO memory
# Memory
used_memory:10
maxmemory:10
evicted_keys:1
```

만료로 삭제된 키는 `used_memory` 에서는 빠지지만 `evicted_keys` 에는 세지 않습니다.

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

## 7. 확장 설계와 한계

### 7-1. 제거 정책을 LFU 로 바꾼다면

LRU 는 "언제 마지막으로 썼는가", LFU 는 "몇 번 썼는가"를 기준으로 제거합니다.

| 항목 | 현재 (LRU) | LFU |
|---|---|---|
| 아이템에 저장 | 리스트 노드 | 리스트 노드 + 사용 횟수 `freq` |
| 자료구조 | 리스트 1개 | 해시맵(`freq` → 리스트) + `min_freq` |
| 사용할 때 | 맨 앞으로 이동 | `freq` 리스트에서 빼서 `freq+1` 리스트 앞에 삽입 |
| 제거 대상 | 맨 뒤 | `min_freq` 리스트의 맨 뒤 |

기존 `HashMap` 과 `DoublyLinkedList` 를 재사용하면 모두 O(1)로 만들 수 있습니다. 함께 정해야 할 정책은 다음과 같습니다.

- 횟수가 같으면 그중 가장 오래 안 쓴 키를 제거
- 새 키는 `freq = 1`, `min_freq = 1`
- `DEL`·만료로 `min_freq` 리스트가 비면 `min_freq` 를 다시 찾기
- 과거에 많이 쓴 키가 계속 남지 않도록 주기적으로 횟수를 줄이기(에이징)

### 7-2. 데이터가 10만 건일 때의 병목

키 10만 개를 넣고 `Store` 를 직접 호출해 측정한 값입니다(Python 3.12, 개발 장비 1회 측정이라 환경마다 다릅니다). 평균적인 조회는 빨라서 `GET` 10만 번이 약 0.2초였고, 문제는 **한 명령에 일이 몰리는 순간**입니다.

| 병목 | 측정값 | 원인 | 개선 방향 |
|---|---|---|---|
| 대량 만료 직후 첫 명령 | 약 2.4초 | `purge_expired` 가 만료분을 한 번에 모두 삭제 | 명령당 삭제 개수 제한 |
| 가장 큰 버킷 확장 1회 | 약 0.3초 | 전체 재해싱 | 두 테이블을 두고 조금씩 옮기는 점진적 재해싱 |
| 한 키에 `EXPIRE` 10만 번 | 힙 원소 10만 개 | lazy deletion 의 무효 기록 누적 | 무효 비율이 높으면 힙 재구성 |
| `KEYS` 1회 | 약 0.06초 (화면 출력 제외) | O(n) 순회, 10만 줄 출력 | 커서로 나눠 조회하는 `SCAN` |

- **I/O**: 결과가 큰 명령은 터미널 출력이 느려지므로 한 번에 돌려주는 개수를 제한합니다.
- **분산**: 한 프로세스의 메모리를 넘으면 키의 해시값으로 저장소를 나눕니다(샤딩). 명령 실행을 병렬화하려면 샤드마다 LRU·TTL 구조를 따로 두어야 하고, 전체 기준의 정확한 LRU 는 포기하게 됩니다. 네트워크와 동시성은 이 프로젝트 범위 밖입니다.

### 7-3. `used_memory` 에 자료구조 오버헤드를 포함한다면

현재는 키와 값의 바이트만 셉니다. 노드·포인터·버킷·힙 원소까지 포함하면 다음이 달라집니다.

- 같은 `maxmemory` 에 저장되는 키가 줄어 제거와 OOM 이 더 일찍 발생
- 작은 키·값이 많을수록 실제 데이터보다 오버헤드 비중이 커짐
- 버킷 확장이나 힙 증가만으로도 한도를 넘을 수 있어, `SET` 외의 시점에도 검사가 필요

결과를 공정하게 비교하려면 실행 환경마다 다른 실제 객체 크기 대신 **엔트리당 고정 N바이트**로 정의합니다.

```
used_memory = Σ ( len(utf8(key)) + len(utf8(value)) + N )
```

예를 들어 `maxmemory 20` 에 8바이트 엔트리는 2개가 들어가지만, `N = 16` 이면 24바이트가 되어 하나도 저장할 수 없습니다. 따라서 `maxmemory` 도 `N × 예상 키 수` 만큼 늘리고, 페이로드만 센 값을 함께 출력해야 이전 결과와 비교할 수 있습니다.

### 7-4. 그 밖의 한계

- 해시맵 키는 문자열만 지원
- BST 는 균형을 맞추지 않으므로 정렬된 입력에서는 O(n)으로 퇴화
- `KEYS` 는 패턴 매칭 미지원
