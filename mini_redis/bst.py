"""이진 탐색 트리 (보너스 4).

왼쪽 서브트리 < 노드 < 오른쪽 서브트리 규칙 때문에 중위 순회하면 정렬된 결과가 나온다.
(균형을 맞추지 않으므로 정렬된 입력이 들어오면 O(n) 으로 퇴화한다.)
"""

from .binary_tree import TreeNode


class BinarySearchTree:
    def __init__(self):
        self.root = None
        self._size = 0

    def __len__(self):
        return self._size

    def insert(self, value):
        """삽입. 이미 있는 값이면 무시한다."""
        if self.root is None:
            self.root = TreeNode(value)
            self._size += 1
            return
        node = self.root
        while True:
            if value == node.value:
                return
            if value < node.value:
                if node.left is None:
                    node.left = TreeNode(value)
                    break
                node = node.left
            else:
                if node.right is None:
                    node.right = TreeNode(value)
                    break
                node = node.right
        self._size += 1

    def search(self, value):
        node = self.root
        while node is not None:
            if value == node.value:
                return True
            node = node.left if value < node.value else node.right
        return False

    def delete(self, value):
        """삭제하면 True. 자식이 0/1개/2개인 세 경우를 처리한다."""
        before = self._size
        self.root = self._delete(self.root, value)
        return self._size < before

    def _delete(self, node, value):
        if node is None:
            return None
        if value < node.value:
            node.left = self._delete(node.left, value)
        elif value > node.value:
            node.right = self._delete(node.right, value)
        else:
            self._size -= 1
            if node.left is None:
                return node.right
            if node.right is None:
                return node.left
            # 자식이 둘: 오른쪽 서브트리의 최솟값(중위 후속자)으로 값을 대체한 뒤 그 노드를 삭제
            successor = node.right
            while successor.left is not None:
                successor = successor.left
            node.value = successor.value
            self._size += 1  # 아래 재귀 삭제에서 다시 1 감소하므로 상쇄
            node.right = self._delete(node.right, successor.value)
        return node

    def inorder(self):
        """오름차순 정렬 결과."""
        out = []
        self._in(self.root, out)
        return out

    def _in(self, node, out):
        if node is None:
            return
        self._in(node.left, out)
        out.append(node.value)
        self._in(node.right, out)

    def range_query(self, low, high):
        """low <= 값 <= high 인 값을 오름차순으로 (범위 조회 확장의 기반)."""
        out = []
        self._range(self.root, low, high, out)
        return out

    def _range(self, node, low, high, out):
        if node is None:
            return
        if low < node.value:
            self._range(node.left, low, high, out)
        if low <= node.value <= high:
            out.append(node.value)
        if node.value < high:
            self._range(node.right, low, high, out)
