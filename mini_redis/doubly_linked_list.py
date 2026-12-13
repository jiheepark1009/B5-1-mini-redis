"""이중 연결 리스트.

LRU 순서 추적(앞=최근 사용, 뒤=가장 오래 사용 안 함), 해시맵의 체이닝 버킷,
Pub/Sub 메시지 큐에 공통으로 재사용된다.
"""


class Node:
    """리스트 노드: 앞/뒤 노드를 가리키는 prev, next 와 실제 값 data."""

    __slots__ = ("prev", "next", "data")

    def __init__(self, data):
        self.prev = None
        self.next = None
        self.data = data


class DoublyLinkedList:
    """head/tail 포인터를 모두 가진 이중 연결 리스트.

    모든 삽입/삭제/이동은 포인터 몇 개만 바꾸므로 O(1) 이다.
    (remove_node / move_to_front 는 '노드 참조'를 이미 알고 있다고 가정한다.
     해시맵이 key -> 노드 참조를 들고 있기 때문에 탐색 없이 바로 쓸 수 있다.)
    """

    def __init__(self):
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def is_empty(self):
        return self._size == 0

    # ---- 내부: 노드 연결/분리 ----
    def _link_front(self, node):
        node.prev = None
        node.next = self.head
        if self.head is not None:
            self.head.prev = node
        else:
            self.tail = node
        self.head = node

    def _unlink(self, node):
        if node.prev is not None:
            node.prev.next = node.next
        else:
            self.head = node.next
        if node.next is not None:
            node.next.prev = node.prev
        else:
            self.tail = node.prev
        node.prev = None
        node.next = None

    # ---- 공개 메서드 ----
    def insert_front(self, data):
        """맨 앞에 삽입하고 새 노드를 돌려준다. O(1)"""
        node = Node(data)
        self._link_front(node)
        self._size += 1
        return node

    def insert_back(self, data):
        """맨 뒤에 삽입하고 새 노드를 돌려준다. O(1)"""
        node = Node(data)
        node.next = None
        node.prev = self.tail
        if self.tail is not None:
            self.tail.next = node
        else:
            self.head = node
        self.tail = node
        self._size += 1
        return node

    def remove_front(self):
        """맨 앞 노드를 제거하고 data 를 돌려준다 (비어 있으면 None). O(1)"""
        if self.head is None:
            return None
        return self.remove_node(self.head)

    def remove_back(self):
        """맨 뒤 노드를 제거하고 data 를 돌려준다 (비어 있으면 None). O(1)"""
        if self.tail is None:
            return None
        return self.remove_node(self.tail)

    def remove_node(self, node):
        """임의의 노드를 탐색 없이 제거하고 data 를 돌려준다. O(1)"""
        data = node.data
        self._unlink(node)
        self._size -= 1
        return data

    def move_to_front(self, node):
        """이미 리스트에 있는 노드를 맨 앞으로 옮긴다. O(1) (LRU 갱신의 핵심)"""
        if node is self.head:
            return
        self._unlink(node)
        self._link_front(node)

    def __iter__(self):
        """앞에서 뒤로 data 를 순회한다."""
        node = self.head
        while node is not None:
            yield node.data
            node = node.next
