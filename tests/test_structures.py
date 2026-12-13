"""자료구조 단위 테스트: 동적 배열, 이중 연결 리스트, 해시맵, 힙, 트리."""

import random
import unittest

from mini_redis.binary_tree import BinaryTree
from mini_redis.bst import BinarySearchTree
from mini_redis.doubly_linked_list import DoublyLinkedList
from mini_redis.dynamic_array import DynamicArray
from mini_redis.hash_map import HashMap, hash_function
from mini_redis.min_heap import MinHeap


class DynamicArrayTest(unittest.TestCase):
    def test_append_get_set_remove(self):
        a = DynamicArray(2)
        for i in range(5):
            a.append(i * 10)
        self.assertEqual(a.to_list(), [0, 10, 20, 30, 40])
        a.set(1, 99)
        self.assertEqual(a.get(1), 99)
        self.assertEqual(a.remove(0), 0)
        self.assertEqual(a.to_list(), [99, 20, 30, 40])
        self.assertEqual(a.pop(), 40)
        with self.assertRaises(IndexError):
            a.get(3)

    def test_capacity_doubles(self):
        a = DynamicArray(2)
        a.append(1)
        a.append(2)
        self.assertEqual(a.capacity, 2)
        a.append(3)
        self.assertEqual(a.capacity, 4)
        for i in range(5):
            a.append(i)
        self.assertEqual(a.capacity, 8)


class DoublyLinkedListTest(unittest.TestCase):
    def test_insert_remove_both_ends(self):
        d = DoublyLinkedList()
        d.insert_back(2)
        d.insert_front(1)
        d.insert_back(3)
        self.assertEqual(list(d), [1, 2, 3])
        self.assertEqual(d.remove_front(), 1)
        self.assertEqual(d.remove_back(), 3)
        self.assertEqual(list(d), [2])
        self.assertEqual(d.remove_back(), 2)
        self.assertTrue(d.is_empty())
        self.assertIsNone(d.remove_front())
        self.assertIsNone(d.remove_back())
        self.assertIsNone(d.head)
        self.assertIsNone(d.tail)

    def test_remove_node_and_move_to_front(self):
        d = DoublyLinkedList()
        a = d.insert_back("a")
        b = d.insert_back("b")
        c = d.insert_back("c")
        d.move_to_front(c)
        self.assertEqual(list(d), ["c", "a", "b"])
        d.move_to_front(c)  # 이미 맨 앞
        self.assertEqual(list(d), ["c", "a", "b"])
        d.move_to_front(b)
        self.assertEqual(list(d), ["b", "c", "a"])
        d.remove_node(c)  # 중간 노드
        self.assertEqual(list(d), ["b", "a"])
        self.assertEqual(len(d), 2)
        self.assertIs(d.head, b)
        self.assertIs(d.tail, a)
        self.assertIs(a.prev, b)


class HashMapTest(unittest.TestCase):
    def test_basic(self):
        m = HashMap()
        m.put("a", 1)
        m.put("b", 2)
        m.put("a", 3)  # 덮어쓰기
        self.assertEqual(m.get("a"), 3)
        self.assertEqual(m.size(), 2)
        self.assertTrue(m.contains("b"))
        self.assertFalse(m.contains("zz"))
        self.assertIsNone(m.get("zz"))
        self.assertTrue(m.remove("a"))
        self.assertFalse(m.remove("a"))
        self.assertEqual(sorted(m.keys()), ["b"])

    def test_hash_function_deterministic_and_order_sensitive(self):
        self.assertEqual(hash_function("abc"), hash_function("abc"))
        self.assertNotEqual(hash_function("abc"), hash_function("cba"))
        self.assertGreaterEqual(hash_function("한글"), 0)

    def test_collisions_are_chained(self):
        m = HashMap(capacity=1000)  # 키 두 개를 같은 버킷에 넣기 위해 강제로 충돌 구성
        keys = []
        i = 0
        while len(keys) < 3:
            k = "k%d" % i
            if hash_function(k) % 1000 == 7:
                keys.append(k)
            i += 1
        for n, k in enumerate(keys):
            m.put(k, n)
        for n, k in enumerate(keys):
            self.assertEqual(m.get(k), n)
        m.remove(keys[1])
        self.assertEqual(m.get(keys[0]), 0)
        self.assertEqual(m.get(keys[2]), 2)
        self.assertFalse(m.contains(keys[1]))

    def test_resize_when_load_factor_exceeds_075(self):
        m = HashMap(capacity=8)
        for i in range(6):  # 6/8 = 0.75 : 초과 아님
            m.put("k%d" % i, i)
        self.assertEqual(m.capacity, 8)
        m.put("k6", 6)  # 7/8 = 0.875 > 0.75 -> 2배 확장
        self.assertEqual(m.capacity, 16)
        for i in range(7):
            self.assertEqual(m.get("k%d" % i), i)  # 재해싱 후에도 모두 조회 가능

    def test_many_keys_against_reference(self):
        random.seed(1)
        m = HashMap()
        ref = []  # (key, value) 목록으로 비교 (dict 사용 금지 취지 유지)
        for i in range(500):
            m.put("key%d" % i, i)
        for i in range(0, 500, 2):
            self.assertTrue(m.remove("key%d" % i))
        self.assertEqual(m.size(), 250)
        for i in range(500):
            self.assertEqual(m.contains("key%d" % i), i % 2 == 1)
        self.assertEqual(len(m.keys()), 250)
        self.assertLessEqual(m.load_factor, 0.75)
        del ref


class MinHeapTest(unittest.TestCase):
    def test_pops_in_sorted_order(self):
        random.seed(7)
        values = [random.randint(0, 1000) for _ in range(200)]
        h = MinHeap()
        for v in values:
            h.push((v, "k"))
        self.assertEqual(h.peek(), (min(values), "k"))
        out = []
        while h.size() > 0:
            out.append(h.pop()[0])
        self.assertEqual(out, sorted(values))

    def test_empty(self):
        h = MinHeap()
        self.assertIsNone(h.peek())
        self.assertIsNone(h.pop())

    def test_expire_at_key_tuples(self):
        h = MinHeap()
        h.push((30.5, "c"))
        h.push((10.0, "a"))
        h.push((20.0, "b"))
        self.assertEqual(h.pop(), (10.0, "a"))
        self.assertEqual(h.pop(), (20.0, "b"))
        self.assertEqual(h.pop(), (30.5, "c"))


class TreeTest(unittest.TestCase):
    def test_traversals(self):
        #       1
        #      / \
        #     2   3
        #    / \
        #   4   5
        t = BinaryTree.from_array([1, 2, 3, 4, 5])
        self.assertEqual(t.preorder(), [1, 2, 4, 5, 3])
        self.assertEqual(t.inorder(), [4, 2, 5, 1, 3])
        self.assertEqual(t.postorder(), [4, 5, 2, 3, 1])
        self.assertEqual(t.level_order(), [1, 2, 3, 4, 5])

    def test_heap_array_is_complete_binary_tree(self):
        h = MinHeap()
        for v in [5, 3, 8, 1, 9, 2]:
            h.push((v, "x"))
        arr = h.to_list()
        self.assertEqual(BinaryTree.from_array(arr).level_order(), arr)

    def test_empty_tree(self):
        self.assertEqual(BinaryTree().level_order(), [])


class BSTTest(unittest.TestCase):
    def test_insert_search_inorder(self):
        t = BinarySearchTree()
        for v in [50, 30, 70, 20, 40, 60, 80, 30]:
            t.insert(v)
        self.assertEqual(len(t), 7)
        self.assertEqual(t.inorder(), [20, 30, 40, 50, 60, 70, 80])
        self.assertTrue(t.search(60))
        self.assertFalse(t.search(65))
        self.assertEqual(t.range_query(35, 65), [40, 50, 60])

    def test_delete_three_cases(self):
        t = BinarySearchTree()
        for v in [50, 30, 70, 20, 40, 60, 80, 65]:
            t.insert(v)
        self.assertTrue(t.delete(20))  # 리프
        self.assertTrue(t.delete(60))  # 자식 1개(65)
        self.assertTrue(t.delete(50))  # 자식 2개(루트)
        self.assertFalse(t.delete(999))
        self.assertEqual(t.inorder(), [30, 40, 65, 70, 80])
        self.assertEqual(len(t), 5)


if __name__ == "__main__":
    unittest.main()
