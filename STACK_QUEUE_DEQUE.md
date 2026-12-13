# 스택 · 큐 · 덱

세 자료구조 모두 **"어느 쪽 끝에서 넣고 빼는가"** 만 다른 선형 자료구조입니다.
이 프로젝트의 이중 연결 리스트(`mini_redis/doubly_linked_list.py`)는 양 끝 삽입/삭제가 모두 O(1)이라 세 가지를 전부 표현할 수 있습니다.

| | 규칙 | 넣기 | 빼기 | 대표 용도 |
|---|---|---|---|---|
| **스택 (Stack)** | LIFO (후입선출) | 한쪽 끝 | 같은 쪽 끝 | 함수 호출 스택, 실행 취소(Undo), 괄호 검사, DFS |
| **큐 (Queue)** | FIFO (선입선출) | 뒤 | 앞 | 작업 대기열, 메시지 큐, BFS, 프린터 대기열 |
| **덱 (Deque)** | 양쪽 모두 가능 | 앞/뒤 | 앞/뒤 | 슬라이딩 윈도우, 스케줄러, 히스토리(앞뒤 이동) |

## 연산과 시간 복잡도 (연결 리스트 구현 기준)

| 구조 | 연산 | 이중 연결 리스트 메서드 | 시간 |
|---|---|---|---|
| 스택 | push / pop | `insert_front` / `remove_front` | O(1) |
| 큐 | enqueue / dequeue | `insert_back` / `remove_front` | O(1) |
| 덱 | 양쪽 push / pop | `insert_front`, `insert_back` / `remove_front`, `remove_back` | O(1) |

> 파이썬 `list` 로 큐를 만들면 `pop(0)` 이 O(n)이라 비효율적입니다. 연결 리스트(또는 `collections.deque`)는 앞쪽 삭제도 O(1)입니다.

## 이 프로젝트에서 쓰인 곳

- **큐**: Pub/Sub 구독자별 메시지 버퍼 (`pubsub.py` — 뒤에 넣고 앞에서 꺼냄), 이진 트리 레벨 순회 (`binary_tree.py`)
- **덱**: LRU 리스트 자체가 덱의 성질 — 앞에 삽입(최근 사용), 뒤에서 제거(LRU 제거)
- **스택**: 재귀 순회(전위/중위/후위, BST 삭제)가 암묵적으로 호출 스택을 사용

## 간단한 구현 스케치

```python
from mini_redis.doubly_linked_list import DoublyLinkedList

stack = DoublyLinkedList()
stack.insert_front(1); stack.insert_front(2)
stack.remove_front()      # 2  (LIFO)

queue = DoublyLinkedList()
queue.insert_back("a"); queue.insert_back("b")
queue.remove_front()      # "a" (FIFO)
```

## 확장 아이디어

- **커맨드 히스토리**: 최근 명령을 덱에 저장하고 최대 개수를 넘으면 `remove_front`, 새 명령은 `insert_back`
- **Pub/Sub**: 구독자 inbox 를 큐로 두어 느린 구독자도 메시지를 순서대로 받게 함
