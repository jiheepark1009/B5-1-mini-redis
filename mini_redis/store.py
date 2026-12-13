"""저장소 엔진: 해시맵 + 이중 연결 리스트(LRU) + 최소 힙(TTL) + 메모리 계산.

세 자료구조가 한 키를 어떻게 함께 가리키는지가 이 파일의 핵심이다.

    key ──(해시맵)──> _Item ─┬─ value
                             ├─ expire_at ──(힙에 (expire_at, key) 도 따로 들어 있음)
                             └─ node ───────(LRU 리스트 노드, data = key)

해시맵이 노드 참조를 들고 있으므로 "조회(해시) + 갱신(리스트 이동)"이 모두 O(1) 이다.
"""

import math
import time

from .doubly_linked_list import DoublyLinkedList
from .hash_map import HashMap
from .min_heap import MinHeap


class OutOfMemoryError(Exception):
    """단일 엔트리(키+값)가 maxmemory 보다 클 때 발생."""


class _Item:
    """해시맵에 저장되는 값: 실제 값, 만료 시각, LRU 리스트 노드."""

    __slots__ = ("value", "expire_at", "node")

    def __init__(self, value, node):
        self.value = value
        self.expire_at = None  # None 이면 TTL 없음
        self.node = node


def entry_size(key, value):
    """used_memory 산정 공식: len(utf8(key)) + len(utf8(value)). 구조 오버헤드는 제외."""
    return len(key.encode("utf-8")) + len(value.encode("utf-8"))


class Store:
    def __init__(self, maxmemory=0, clock=time.time):
        self._data = HashMap()
        self._lru = DoublyLinkedList()  # 앞 = 가장 최근 사용, 뒤 = 가장 오래 사용 안 함
        self._ttl_heap = MinHeap()  # (expire_at, key)
        self._clock = clock  # 테스트에서 가짜 시계를 주입할 수 있게 분리
        self.maxmemory = maxmemory  # 0 = 무제한
        self.used_memory = 0
        self.evicted_keys = 0
        self.expired_keys = 0

    # ------------------------------------------------------------------
    # 내부 헬퍼
    # ------------------------------------------------------------------
    def _drop(self, key, item, unlink_lru=True):
        """데이터/LRU 구조에서 엔트리를 제거하고 used_memory 를 줄인다.

        TTL 힙의 (expire_at, key) 는 lazy deletion 으로 처리한다:
        지금 지우지 않고, 나중에 힙에서 나왔을 때 '현재 값과 다르면 무효'로 버린다.
        """
        if unlink_lru:
            self._lru.remove_node(item.node)
        self._data.remove(key)
        self.used_memory -= entry_size(key, item.value)

    def purge_expired(self):
        """힙의 루트(가장 빠른 만료)부터 확인해 만료된 키를 모두 삭제한다.

        만료된 게 없으면 peek 한 번(O(1))으로 끝난다.
        """
        now = self._clock()
        while True:
            top = self._ttl_heap.peek()
            if top is None or top[0] > now:
                break
            expire_at, key = self._ttl_heap.pop()
            item = self._data.get(key)
            # 삭제/덮어쓰기/재설정으로 이미 무효가 된 힙 원소는 무시한다 (lazy deletion)
            if item is not None and item.expire_at == expire_at:
                self._drop(key, item)
                self.expired_keys += 1

    def _evict_until_fit(self):
        """used_memory 가 maxmemory 이하가 될 때까지 LRU(리스트 맨 뒤)부터 제거한다."""
        while self.maxmemory > 0 and self.used_memory > self.maxmemory:
            key = self._lru.remove_back()  # 가장 오래 사용되지 않은 키
            item = self._data.get(key)
            self._drop(key, item, unlink_lru=False)  # 노드는 이미 분리됨
            self.evicted_keys += 1

    # ------------------------------------------------------------------
    # String 명령어
    # ------------------------------------------------------------------
    def set(self, key, value):
        """저장 후 LRU 갱신. 메모리 초과 시 LRU 제거. 단일 엔트리가 너무 크면 OOM."""
        self.purge_expired()
        new_size = entry_size(key, value)
        if self.maxmemory > 0 and new_size > self.maxmemory:
            raise OutOfMemoryError()  # 저장하지 않음 (기존 값도 그대로 둠)

        item = self._data.get(key)
        if item is not None:  # 덮어쓰기
            self.used_memory -= entry_size(key, item.value)
            item.value = value
            item.expire_at = None  # 덮어쓰면 기존 TTL 은 삭제
            self._lru.move_to_front(item.node)
        else:
            node = self._lru.insert_front(key)
            self._data.put(key, _Item(value, node))
        self.used_memory += new_size
        # 방금 쓴 키는 LRU 맨 앞이고 new_size <= maxmemory 이므로 자기 자신은 제거되지 않는다.
        self._evict_until_fit()

    def get(self, key):
        """값을 돌려준다 (없거나 만료면 None). 성공했을 때만 LRU 를 갱신한다."""
        self.purge_expired()
        item = self._data.get(key)
        if item is None:
            return None
        self._lru.move_to_front(item.node)
        return item.value

    def delete(self, key):
        """삭제하면 1, 없으면 0."""
        self.purge_expired()
        item = self._data.get(key)
        if item is None:
            return 0
        self._drop(key, item)
        return 1

    def exists(self, key):
        self.purge_expired()
        return 1 if self._data.contains(key) else 0

    def dbsize(self):
        self.purge_expired()
        return self._data.size()

    def keys(self):
        self.purge_expired()
        return self._data.keys()

    # ------------------------------------------------------------------
    # TTL
    # ------------------------------------------------------------------
    def expire(self, key, seconds):
        """TTL 설정. 키가 없으면 0, 설정(또는 즉시 만료 삭제)하면 1."""
        self.purge_expired()
        item = self._data.get(key)
        if item is None:
            return 0
        if seconds <= 0:  # 즉시 만료
            self._drop(key, item)
            return 1
        item.expire_at = self._clock() + seconds
        self._ttl_heap.push((item.expire_at, key))
        return 1

    def ttl(self, key):
        """없으면 -2, TTL 없으면 -1, 있으면 남은 초(올림)."""
        self.purge_expired()
        item = self._data.get(key)
        if item is None:
            return -2
        if item.expire_at is None:
            return -1
        remaining = math.ceil(item.expire_at - self._clock())
        return remaining if remaining > 0 else 0

    # ------------------------------------------------------------------
    # 메모리 관리
    # ------------------------------------------------------------------
    def set_maxmemory(self, limit):
        """maxmemory 변경. 이미 초과 상태라면 즉시 LRU 제거로 맞춘다."""
        self.maxmemory = limit
        self.purge_expired()
        self._evict_until_fit()

    def info_memory(self):
        self.purge_expired()
        return self.used_memory, self.maxmemory, self.evicted_keys

    def lru_order(self):
        """디버깅/테스트용: 최근 사용 -> 오래된 순서의 키 목록."""
        return list(self._lru)
