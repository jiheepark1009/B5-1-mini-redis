"""이진 트리와 4가지 순회 (보너스 3).

힙은 '완전 이진 트리를 배열로 표현'한 것이다. from_array 는 힙의 내부 배열
(MinHeap.to_list()) 을 그대로 트리로 펼쳐 그 관점을 눈으로 확인하게 해 준다.
"""

from .doubly_linked_list import DoublyLinkedList


class TreeNode:
    __slots__ = ("value", "left", "right")

    def __init__(self, value):
        self.value = value
        self.left = None
        self.right = None


class BinaryTree:
    def __init__(self, root=None):
        self.root = root

    @classmethod
    def from_array(cls, items):
        """배열 인덱스 규칙(왼쪽=2i+1, 오른쪽=2i+2)으로 트리를 만든다. None 은 빈 자리."""
        nodes = [None if v is None else TreeNode(v) for v in items]
        for i in range(len(nodes)):
            if nodes[i] is None:
                continue
            left, right = 2 * i + 1, 2 * i + 2
            if left < len(nodes):
                nodes[i].left = nodes[left]
            if right < len(nodes):
                nodes[i].right = nodes[right]
        return cls(nodes[0] if nodes else None)

    def preorder(self):
        """전위: 루트 -> 왼쪽 -> 오른쪽"""
        out = []
        self._pre(self.root, out)
        return out

    def _pre(self, node, out):
        if node is None:
            return
        out.append(node.value)
        self._pre(node.left, out)
        self._pre(node.right, out)

    def inorder(self):
        """중위: 왼쪽 -> 루트 -> 오른쪽"""
        out = []
        self._in(self.root, out)
        return out

    def _in(self, node, out):
        if node is None:
            return
        self._in(node.left, out)
        out.append(node.value)
        self._in(node.right, out)

    def postorder(self):
        """후위: 왼쪽 -> 오른쪽 -> 루트"""
        out = []
        self._post(self.root, out)
        return out

    def _post(self, node, out):
        if node is None:
            return
        self._post(node.left, out)
        self._post(node.right, out)
        out.append(node.value)

    def level_order(self):
        """레벨(너비 우선) 순회: 큐가 필요하다 -> 이중 연결 리스트를 큐로 사용."""
        out = []
        if self.root is None:
            return out
        queue = DoublyLinkedList()
        queue.insert_back(self.root)
        while not queue.is_empty():
            node = queue.remove_front()
            out.append(node.value)
            if node.left is not None:
                queue.insert_back(node.left)
            if node.right is not None:
                queue.insert_back(node.right)
        return out
