"""해시맵 (체이닝 방식).

내장 dict 를 쓰지 않고 직접 만든다.
  - 해시 함수: djb2 변형 (hash_function)
  - 충돌 해결: 버킷마다 이중 연결 리스트(체이닝)
  - 로드 팩터 0.75 초과 시 버킷 2배 확장 + 전체 재해싱
"""

from .doubly_linked_list import DoublyLinkedList
from .dynamic_array import DynamicArray


class _Entry:
    """버킷 체인에 들어가는 (key, value) 한 쌍."""

    __slots__ = ("key", "value")

    def __init__(self, key, value):
        self.key = key
        self.value = value


def hash_function(key):
    """문자열 key -> 0 이상의 32비트 정수 (djb2 알고리즘).

    과정: h = 5381 에서 시작해, key 를 UTF-8 바이트로 바꾼 뒤
          각 바이트 b 마다  h = h * 33 + b  를 반복한다.
          (33 곱하기는 같은 글자 구성이라도 순서가 다르면 다른 값을 만든다)
          32비트 마스크로 값이 무한히 커지는 것을 막는다.
    인덱스는 호출한 쪽에서  hash_function(key) % 버킷수  로 만든다.
    """
    h = 5381
    for byte in key.encode("utf-8"):
        h = ((h * 33) + byte) & 0xFFFFFFFF
    return h


class HashMap:
    """체이닝 해시맵. put/get/remove/contains 평균 O(1)."""

    INITIAL_CAPACITY = 8
    MAX_LOAD_FACTOR = 0.75

    def __init__(self, capacity=INITIAL_CAPACITY):
        self._capacity = capacity
        self._buckets = DynamicArray.filled(capacity, None)  # 각 칸: DoublyLinkedList 또는 None
        self._size = 0

    # ---- 조회용 속성 ----
    @property
    def capacity(self):
        """현재 버킷 개수."""
        return self._capacity

    @property
    def load_factor(self):
        return self._size / self._capacity

    def size(self):
        return self._size

    def __len__(self):
        return self._size

    # ---- 내부 ----
    def _index(self, key):
        return hash_function(key) % self._capacity

    @staticmethod
    def _find_node(chain, key):
        """체인을 앞에서부터 훑어 key 가 같은 노드를 찾는다 (없으면 None)."""
        node = chain.head
        while node is not None:
            if node.data.key == key:
                return node
            node = node.next
        return None

    def _resize(self):
        """버킷을 2배로 늘리고, 모든 엔트리를 새 인덱스로 재배치한다."""
        old_buckets = self._buckets
        self._capacity *= 2
        self._buckets = DynamicArray.filled(self._capacity, None)
        for i in range(len(old_buckets)):
            chain = old_buckets.get(i)
            if chain is None:
                continue
            node = chain.head
            while node is not None:
                entry = node.data
                idx = self._index(entry.key)  # capacity 가 바뀌었으니 인덱스를 다시 계산
                new_chain = self._buckets.get(idx)
                if new_chain is None:
                    new_chain = DoublyLinkedList()
                    self._buckets.set(idx, new_chain)
                new_chain.insert_front(entry)
                node = node.next

    # ---- 공개 메서드 ----
    def put(self, key, value):
        """key 에 value 를 저장한다. 이미 있으면 값을 덮어쓴다."""
        idx = self._index(key)
        chain = self._buckets.get(idx)
        if chain is None:
            chain = DoublyLinkedList()
            self._buckets.set(idx, chain)
        node = self._find_node(chain, key)
        if node is not None:
            node.data.value = value
            return
        chain.insert_front(_Entry(key, value))
        self._size += 1
        if self.load_factor > self.MAX_LOAD_FACTOR:
            self._resize()

    def get(self, key, default=None):
        chain = self._buckets.get(self._index(key))
        if chain is None:
            return default
        node = self._find_node(chain, key)
        return default if node is None else node.data.value

    def contains(self, key):
        chain = self._buckets.get(self._index(key))
        return chain is not None and self._find_node(chain, key) is not None

    def remove(self, key):
        """key 를 삭제한다. 삭제했으면 True, 없었으면 False."""
        chain = self._buckets.get(self._index(key))
        if chain is None:
            return False
        node = self._find_node(chain, key)
        if node is None:
            return False
        chain.remove_node(node)
        self._size -= 1
        return True

    def keys(self):
        """모든 key 를 리스트로 돌려준다 (순서는 보장하지 않음)."""
        result = []
        for i in range(len(self._buckets)):
            chain = self._buckets.get(i)
            if chain is None:
                continue
            for entry in chain:
                result.append(entry.key)
        return result
