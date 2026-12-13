"""동적 배열 (보너스 1).

파이썬 list의 append 를 쓰지 않고, "고정 길이 저장소 + capacity 2배 확장"
원리를 직접 구현한다. 해시맵의 버킷 테이블과 힙의 내부 저장소가 이 클래스를 쓴다.
"""


class DynamicArray:
    """size(실제 원소 수)와 capacity(칸 수)를 구분하는 동적 배열.

    - append: 끝에 추가. 꽉 차면 capacity 를 2배로 늘리고 복사 (분할 상환 O(1))
    - get/set: 인덱스 접근 O(1)
    - remove: 중간 삭제. 뒤 원소를 한 칸씩 당기므로 O(n), 마지막 원소면 O(1)
    """

    def __init__(self, capacity=4):
        self._capacity = capacity if capacity >= 1 else 1
        self._items = [None] * self._capacity  # 고정 길이 저장소 (길이는 항상 capacity)
        self._size = 0

    @classmethod
    def filled(cls, count, value=None):
        """value 로 채워진 count 칸짜리 배열을 만든다 (버킷 테이블 초기화용)."""
        array = cls(count)
        for _ in range(count):
            array.append(value)
        return array

    @property
    def capacity(self):
        return self._capacity

    def __len__(self):
        return self._size

    def _check_index(self, index):
        if index < 0 or index >= self._size:
            raise IndexError("index out of range")

    def _grow(self):
        """capacity 를 2배로 늘리고 기존 원소를 새 저장소로 복사한다."""
        new_capacity = self._capacity * 2
        new_items = [None] * new_capacity
        for i in range(self._size):
            new_items[i] = self._items[i]
        self._items = new_items
        self._capacity = new_capacity

    def append(self, value):
        if self._size == self._capacity:
            self._grow()
        self._items[self._size] = value
        self._size += 1

    def get(self, index):
        self._check_index(index)
        return self._items[index]

    def set(self, index, value):
        self._check_index(index)
        self._items[index] = value

    def remove(self, index):
        """index 위치 원소를 삭제하고 그 값을 돌려준다."""
        self._check_index(index)
        value = self._items[index]
        for i in range(index, self._size - 1):
            self._items[i] = self._items[i + 1]
        self._size -= 1
        self._items[self._size] = None  # 참조 해제
        return value

    def pop(self):
        """마지막 원소를 O(1)로 꺼낸다."""
        return self.remove(self._size - 1)

    def to_list(self):
        return [self._items[i] for i in range(self._size)]
