"""최소 힙 (TTL 만료 시간 관리용).

(expire_at, key) 튜플을 넣으면 expire_at 이 가장 작은(= 가장 먼저 만료될) 원소가
항상 루트(0번 칸)에 있다. 완전 이진 트리를 배열로 표현한다:
    부모 = (i - 1) // 2,  왼쪽 자식 = 2i + 1,  오른쪽 자식 = 2i + 2
"""

from .dynamic_array import DynamicArray


class MinHeap:
    """peek O(1), push/pop O(log n) 인 최소 힙."""

    def __init__(self):
        self._items = DynamicArray()

    def size(self):
        return len(self._items)

    def __len__(self):
        return len(self._items)

    def peek(self):
        """가장 작은 원소를 꺼내지 않고 보여준다 (비어 있으면 None)."""
        if len(self._items) == 0:
            return None
        return self._items.get(0)

    def push(self, item):
        """맨 끝에 넣고 위로 올려 힙 속성을 복구한다."""
        self._items.append(item)
        self._heapify_up(len(self._items) - 1)

    def pop(self):
        """최솟값을 꺼낸다 (비어 있으면 None).

        루트 자리에 마지막 원소를 올리고 아래로 내려 힙 속성을 복구한다.
        """
        n = len(self._items)
        if n == 0:
            return None
        top = self._items.get(0)
        last = self._items.pop()
        if n > 1:
            self._items.set(0, last)
            self._heapify_down(0)
        return top

    def to_list(self):
        """내부 배열을 그대로 리스트로 (이진 트리 시각화/테스트용)."""
        return self._items.to_list()

    def _swap(self, i, j):
        a = self._items.get(i)
        self._items.set(i, self._items.get(j))
        self._items.set(j, a)

    def _heapify_up(self, index):
        """부모보다 작으면 자리를 바꾸며 위로 올린다."""
        while index > 0:
            parent = (index - 1) // 2
            if self._items.get(index) < self._items.get(parent):
                self._swap(index, parent)
                index = parent
            else:
                break

    def _heapify_down(self, index):
        """자식 중 더 작은 쪽보다 크면 자리를 바꾸며 아래로 내린다."""
        n = len(self._items)
        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            smallest = index
            if left < n and self._items.get(left) < self._items.get(smallest):
                smallest = left
            if right < n and self._items.get(right) < self._items.get(smallest):
                smallest = right
            if smallest == index:
                break
            self._swap(index, smallest)
            index = smallest
