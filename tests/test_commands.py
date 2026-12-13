"""Store / CommandProcessor 통합 테스트 (가짜 시계로 TTL 검증)."""

import unittest

from mini_redis.commands import CommandProcessor
from mini_redis.parser import parse_int, quote_value, tokenize
from mini_redis.pubsub import PubSub
from mini_redis.store import Store


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def make():
    clock = FakeClock()
    store = Store(clock=clock)
    return CommandProcessor(store, PubSub()), store, clock


class ParserTest(unittest.TestCase):
    def test_tokenize(self):
        self.assertEqual(tokenize('SET name "Alice Kim"'), ["SET", "name", "Alice Kim"])
        self.assertEqual(tokenize("  GET   a  "), ["GET", "a"])
        self.assertEqual(tokenize('SET a ""'), ["SET", "a", ""])
        self.assertEqual(tokenize(r'SET a "x\"y"'), ["SET", "a", 'x"y'])
        self.assertEqual(tokenize("SET a 'b c'"), ["SET", "a", "b c"])
        self.assertEqual(tokenize(""), [])

    def test_parse_int(self):
        self.assertEqual(parse_int("10"), 10)
        self.assertEqual(parse_int("-3"), -3)
        for bad in ["", "abc", "1.5", "1_000", " 5", "+", "-", "5a", "²"]:
            self.assertIsNone(parse_int(bad), bad)

    def test_quote_value(self):
        self.assertEqual(quote_value('a"b'), '"a\\"b"')


class BasicCommandsTest(unittest.TestCase):
    def test_string_commands(self):
        p, _, _ = make()
        self.assertEqual(p.execute("SET name Alice"), "OK")
        self.assertEqual(p.execute("GET name"), '"Alice"')
        self.assertEqual(p.execute("GET nope"), "(nil)")
        self.assertEqual(p.execute("EXISTS name"), "(integer) 1")
        self.assertEqual(p.execute("EXISTS nope"), "(integer) 0")
        self.assertEqual(p.execute("DBSIZE"), "(integer) 1")
        self.assertEqual(p.execute('SET user:2 "Bob Lee"'), "OK")
        self.assertEqual(p.execute("GET user:2"), '"Bob Lee"')
        lines = p.execute("KEYS").split("\n")  # 순서는 요구하지 않으므로 내용만 비교
        self.assertEqual(sorted(l[3:] for l in lines), ['"name"', '"user:2"'])
        self.assertEqual(p.execute("DEL name"), "(integer) 1")
        self.assertEqual(p.execute("DEL name"), "(integer) 0")
        self.assertEqual(p.execute("DBSIZE"), "(integer) 1")

    def test_keys_empty_and_star(self):
        p, _, _ = make()
        self.assertEqual(p.execute("KEYS"), "(empty array)")
        p.execute("SET a 1")
        self.assertEqual(p.execute("KEYS *"), '1) "a"')
        self.assertTrue(p.execute("KEYS a*").startswith("(error)"))

    def test_case_insensitive_and_blank(self):
        p, _, _ = make()
        self.assertEqual(p.execute("set a 1"), "OK")
        self.assertEqual(p.execute("Get a"), '"1"')
        self.assertIsNone(p.execute("   "))

    def test_errors(self):
        p, _, _ = make()
        self.assertEqual(p.execute("FOO x"), "(error) ERR unknown command 'FOO'")
        self.assertEqual(p.execute("SET a"), "(error) ERR wrong number of arguments for 'set' command")
        self.assertEqual(p.execute("GET"), "(error) ERR wrong number of arguments for 'get' command")
        self.assertEqual(p.execute("GET a b"), "(error) ERR wrong number of arguments for 'get' command")
        self.assertEqual(p.execute("DBSIZE x"), "(error) ERR wrong number of arguments for 'dbsize' command")
        self.assertEqual(p.execute("EXPIRE a"), "(error) ERR wrong number of arguments for 'expire' command")
        p.execute("SET a 1")
        self.assertEqual(p.execute("EXPIRE a abc"), "(error) ERR value is not an integer or out of range")
        self.assertEqual(p.execute("CONFIG SET maxmemory abc"), "(error) ERR value is not an integer or out of range")
        self.assertEqual(p.execute("CONFIG SET maxmemory -1"), "(error) ERR value is not an integer or out of range")
        self.assertEqual(p.execute("CONFIG SET maxmemory"), "(error) ERR wrong number of arguments for 'config' command")
        self.assertTrue(p.execute('SET a "oops').startswith("(error)"))


class TTLTest(unittest.TestCase):
    def test_ttl_values(self):
        p, _, clock = make()
        self.assertEqual(p.execute("TTL nope"), "(integer) -2")
        p.execute("SET a 1")
        self.assertEqual(p.execute("TTL a"), "(integer) -1")
        self.assertEqual(p.execute("EXPIRE a 10"), "(integer) 1")
        self.assertEqual(p.execute("TTL a"), "(integer) 10")
        clock.advance(4)
        self.assertEqual(p.execute("TTL a"), "(integer) 6")
        self.assertEqual(p.execute("EXPIRE nope 10"), "(integer) 0")

    def test_expired_key_removed(self):
        p, store, clock = make()
        p.execute("SET a 1")
        p.execute("SET b 2")
        p.execute("EXPIRE a 5")
        clock.advance(5)
        self.assertEqual(p.execute("GET a"), "(nil)")
        self.assertEqual(p.execute("EXISTS a"), "(integer) 0")
        self.assertEqual(p.execute("DBSIZE"), "(integer) 1")
        self.assertEqual(p.execute("TTL a"), "(integer) -2")
        self.assertEqual(store.used_memory, 2)  # b 만 남음 (len("b")+len("2"))
        self.assertEqual(store.expired_keys, 1)

    def test_expired_get_does_not_touch_lru(self):
        p, store, clock = make()
        p.execute("SET a 1")
        p.execute("SET b 2")
        p.execute("EXPIRE a 1")
        clock.advance(2)
        p.execute("GET a")
        self.assertEqual(store.lru_order(), ["b"])

    def test_set_overwrite_clears_ttl(self):
        p, _, clock = make()
        p.execute("SET a 1")
        p.execute("EXPIRE a 5")
        p.execute("SET a 2")
        self.assertEqual(p.execute("TTL a"), "(integer) -1")
        clock.advance(10)  # 힙에 남아 있던 옛 만료 기록이 새 값을 지우면 안 된다
        self.assertEqual(p.execute("GET a"), '"2"')

    def test_expire_reset_uses_latest(self):
        p, _, clock = make()
        p.execute("SET a 1")
        p.execute("EXPIRE a 5")
        p.execute("EXPIRE a 100")
        clock.advance(10)
        self.assertEqual(p.execute("GET a"), '"1"')
        self.assertEqual(p.execute("TTL a"), "(integer) 90")

    def test_expire_nonpositive_deletes(self):
        p, _, _ = make()
        p.execute("SET a 1")
        self.assertEqual(p.execute("EXPIRE a 0"), "(integer) 1")
        self.assertEqual(p.execute("GET a"), "(nil)")
        p.execute("SET b 1")
        self.assertEqual(p.execute("EXPIRE b -5"), "(integer) 1")
        self.assertEqual(p.execute("EXISTS b"), "(integer) 0")

    def test_del_removes_ttl(self):
        p, _, clock = make()
        p.execute("SET a 1")
        p.execute("EXPIRE a 5")
        p.execute("DEL a")
        p.execute("SET a 9")  # 같은 키 재생성 (TTL 없음)
        clock.advance(10)
        self.assertEqual(p.execute("GET a"), '"9"')

    def test_earliest_expiry_first(self):
        p, _, clock = make()
        for k, s in [("a", 30), ("b", 10), ("c", 20)]:
            p.execute("SET %s 1" % k)
            p.execute("EXPIRE %s %d" % (k, s))
        clock.advance(15)
        self.assertEqual(p.execute("DBSIZE"), "(integer) 2")
        self.assertEqual(p.execute("EXISTS b"), "(integer) 0")
        clock.advance(10)
        self.assertEqual(p.execute("KEYS"), '1) "a"')


class MemoryTest(unittest.TestCase):
    def test_info_memory_formula(self):
        p, _, _ = make()
        p.execute("SET name Alice")  # 4 + 5
        p.execute('SET 한글 "가나"')  # utf-8: 6 + 6
        out = p.execute("INFO memory")
        self.assertIn("used_memory:21", out)
        self.assertIn("maxmemory:0", out)
        self.assertIn("evicted_keys:0", out)
        p.execute("SET name Al")  # 덮어쓰기: 4 + 2
        self.assertIn("used_memory:18", p.execute("INFO memory"))
        p.execute("DEL name")
        self.assertIn("used_memory:12", p.execute("INFO"))

    def test_lru_eviction_order(self):
        p, store, _ = make()
        self.assertEqual(p.execute("CONFIG SET maxmemory 12"), "OK")
        p.execute("SET a 1111")  # 5
        p.execute("SET b 2222")  # 5  (합 10)
        p.execute("GET a")  # a 가 최근 -> LRU 는 b
        p.execute("SET c 3333")  # 합 15 > 12 -> b 제거 (합 10)
        self.assertEqual(p.execute("EXISTS b"), "(integer) 0")
        self.assertEqual(p.execute("EXISTS a"), "(integer) 1")
        self.assertEqual(p.execute("EXISTS c"), "(integer) 1")
        out = p.execute("INFO memory")
        self.assertIn("used_memory:10", out)
        self.assertIn("evicted_keys:1", out)
        self.assertLessEqual(store.used_memory, 12)

    def test_evicts_multiple_until_fit(self):
        p, _, _ = make()
        p.execute("CONFIG SET maxmemory 10")
        for k in ["a", "b", "c", "d", "e"]:
            p.execute("SET %s 1" % k)  # 각 2바이트, 합 10
        p.execute("SET big 123456")  # 9바이트 -> 앞의 키들을 여러 개 제거
        self.assertEqual(p.execute("KEYS"), '1) "big"')
        self.assertIn("evicted_keys:5", p.execute("INFO memory"))

    def test_single_entry_over_limit_is_oom(self):
        p, _, _ = make()
        p.execute("CONFIG SET maxmemory 5")
        p.execute("SET a 1")
        self.assertEqual(
            p.execute("SET big 123456"),
            "(error) OOM command not allowed when used_memory > 'maxmemory'",
        )
        self.assertEqual(p.execute("GET big"), "(nil)")
        self.assertEqual(p.execute("GET a"), '"1"')  # 기존 데이터는 보존
        self.assertIn("evicted_keys:0", p.execute("INFO memory"))

    def test_entry_exactly_equal_limit_is_ok(self):
        p, _, _ = make()
        p.execute("CONFIG SET maxmemory 6")
        self.assertEqual(p.execute("SET ab 1234"), "OK")

    def test_overwrite_in_limit_does_not_evict_self(self):
        p, _, _ = make()
        p.execute("CONFIG SET maxmemory 10")
        p.execute("SET a 1")
        p.execute("SET b 2")
        p.execute("SET a 123456789")  # 10바이트: b 만 제거되고 a 는 남아야 한다
        self.assertEqual(p.execute("GET a"), '"123456789"')
        self.assertEqual(p.execute("EXISTS b"), "(integer) 0")

    def test_zero_means_unlimited(self):
        p, _, _ = make()
        p.execute("CONFIG SET maxmemory 3")
        p.execute("CONFIG SET maxmemory 0")
        p.execute("SET a 1234567890")
        self.assertEqual(p.execute("DBSIZE"), "(integer) 1")
        self.assertEqual(p.execute("CONFIG GET maxmemory"), '1) "maxmemory"\n2) "0"')

    def test_lowering_maxmemory_evicts_immediately(self):
        p, _, _ = make()
        p.execute("SET a 1111")
        p.execute("SET b 2222")
        p.execute("CONFIG SET maxmemory 5")
        self.assertEqual(p.execute("KEYS"), '1) "b"')

    def test_get_updates_lru_but_exists_does_not(self):
        p, store, _ = make()
        p.execute("SET a 1")
        p.execute("SET b 1")
        p.execute("EXISTS a")
        self.assertEqual(store.lru_order(), ["b", "a"])
        p.execute("GET a")
        self.assertEqual(store.lru_order(), ["a", "b"])


class PubSubTest(unittest.TestCase):
    def test_publish_subscribe(self):
        p, _, _ = make()
        self.assertEqual(p.execute("PUBLISH news hi"), "(integer) 0")
        self.assertEqual(p.execute("SUBSCRIBE news"), '1) "subscribe"\n2) "news"\n3) (integer) 1')
        self.assertEqual(p.execute('PUBLISH news "hello world"'), "(integer) 1")
        self.assertEqual(p.pending_messages(), ['1) "message"\n2) "news"\n3) "hello world"'])
        self.assertEqual(p.pending_messages(), [])
        p.execute("UNSUBSCRIBE news")
        self.assertEqual(p.execute("PUBLISH news hi"), "(integer) 0")

    def test_two_clients_receive_in_order(self):
        ps = PubSub()
        ps.subscribe(1, "c")
        ps.subscribe(2, "c")
        self.assertEqual(ps.publish("c", "m1"), 2)
        ps.publish("c", "m2")
        self.assertEqual(ps.pop_messages(1), [("c", "m1"), ("c", "m2")])
        self.assertEqual(ps.pop_messages(2), [("c", "m1"), ("c", "m2")])


if __name__ == "__main__":
    unittest.main()
