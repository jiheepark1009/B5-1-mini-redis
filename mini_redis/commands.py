"""명령어 파싱 결과를 실행하고 Redis 스타일 문자열로 돌려준다.

명령어 이름 -> 핸들러 매핑도 dict 대신 직접 만든 HashMap 을 쓴다.
"""

from .hash_map import HashMap
from .parser import ParseError, parse_int, quote_value, tokenize
from .store import OutOfMemoryError

ERR_NOT_INT = "(error) ERR value is not an integer or out of range"
ERR_OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"

HELP_TEXT = "\n".join([
    "SET key value | GET key | DEL key | EXISTS key | DBSIZE | KEYS",
    "EXPIRE key seconds | TTL key",
    "CONFIG SET maxmemory bytes | CONFIG GET maxmemory | INFO memory",
    "PUBLISH channel message | SUBSCRIBE channel [channel ...] | UNSUBSCRIBE channel [channel ...]",
    "exit | quit",
])


def _wrong_args(cmd):
    return "(error) ERR wrong number of arguments for '%s' command" % cmd


def _format_array(items):
    """['a','b'] -> 1) "a" / 2) "b".  비어 있으면 (empty array)."""
    if len(items) == 0:
        return "(empty array)"
    lines = []
    for i in range(len(items)):
        lines.append("%d) %s" % (i + 1, quote_value(items[i])))
    return "\n".join(lines)


class CommandProcessor:
    """한 줄 입력 -> 실행 -> 출력 문자열. (한 CLI 세션 = 한 클라이언트)"""

    def __init__(self, store, pubsub, client_id=1):
        self.store = store
        self.pubsub = pubsub
        self.client_id = client_id
        # (이름, 최소 인자 수 포함, 최대 인자 수 포함, 핸들러)
        self._table = HashMap()
        for name, min_n, max_n, handler in [
            ("set", 3, 3, self._set),
            ("get", 2, 2, self._get),
            ("del", 2, 2, self._del),
            ("exists", 2, 2, self._exists),
            ("dbsize", 1, 1, self._dbsize),
            ("keys", 1, 2, self._keys),
            ("expire", 3, 3, self._expire),
            ("ttl", 2, 2, self._ttl),
            ("config", 3, 4, self._config),
            ("info", 1, 2, self._info),
            ("publish", 3, 3, self._publish),
            ("subscribe", 2, 10**6, self._subscribe),
            ("unsubscribe", 2, 10**6, self._unsubscribe),
            ("help", 1, 1, self._help),
        ]:
            self._table.put(name, (min_n, max_n, handler))

    def execute(self, line):
        """한 줄을 실행해 출력 문자열을 돌려준다. 빈 줄이면 None."""
        try:
            tokens = tokenize(line)
        except ParseError:
            return "(error) ERR Protocol error: unbalanced quotes in request"
        if len(tokens) == 0:
            return None
        cmd = tokens[0].lower()
        entry = self._table.get(cmd)
        if entry is None:
            return "(error) ERR unknown command '%s'" % tokens[0]
        min_n, max_n, handler = entry
        if len(tokens) < min_n or len(tokens) > max_n:
            return _wrong_args(cmd)
        return handler(tokens)

    def pending_messages(self):
        """구독으로 도착한 메시지를 Redis push 형식 문자열 목록으로 꺼낸다."""
        out = []
        for channel, message in self.pubsub.pop_messages(self.client_id):
            out.append('1) "message"\n2) %s\n3) %s' % (quote_value(channel), quote_value(message)))
        return out

    # ---- String ----
    def _set(self, t):
        try:
            self.store.set(t[1], t[2])
        except OutOfMemoryError:
            return ERR_OOM
        return "OK"

    def _get(self, t):
        value = self.store.get(t[1])
        return "(nil)" if value is None else quote_value(value)

    def _del(self, t):
        return "(integer) %d" % self.store.delete(t[1])

    def _exists(self, t):
        return "(integer) %d" % self.store.exists(t[1])

    def _dbsize(self, t):
        return "(integer) %d" % self.store.dbsize()

    def _keys(self, t):
        if len(t) == 2 and t[1] != "*":
            return "(error) ERR pattern matching is not supported (only '*')"
        return _format_array(self.store.keys())

    # ---- TTL ----
    def _expire(self, t):
        seconds = parse_int(t[2])
        if seconds is None:
            return ERR_NOT_INT
        return "(integer) %d" % self.store.expire(t[1], seconds)

    def _ttl(self, t):
        return "(integer) %d" % self.store.ttl(t[1])

    # ---- 메모리 ----
    def _config(self, t):
        sub = t[1].lower()
        param = t[2].lower()
        if sub == "set":
            if len(t) != 4:
                return _wrong_args("config")
            if param != "maxmemory":
                return "(error) ERR Unsupported CONFIG parameter: %s" % t[2]
            limit = parse_int(t[3])
            if limit is None or limit < 0:
                return ERR_NOT_INT
            self.store.set_maxmemory(limit)
            return "OK"
        if sub == "get":
            if len(t) != 3:
                return _wrong_args("config")
            if param != "maxmemory":
                return "(empty array)"
            return _format_array(["maxmemory", str(self.store.maxmemory)])
        return "(error) ERR unknown subcommand '%s'. Try CONFIG SET maxmemory <bytes>." % t[1]

    def _info(self, t):
        if len(t) == 2 and t[1].lower() != "memory":
            return "(error) ERR unsupported INFO section '%s' (only 'memory')" % t[1]
        used, limit, evicted = self.store.info_memory()
        return "# Memory\nused_memory:%d\nmaxmemory:%d\nevicted_keys:%d" % (used, limit, evicted)

    # ---- Pub/Sub (보너스) ----
    def _publish(self, t):
        return "(integer) %d" % self.pubsub.publish(t[1], t[2])

    def _subscribe(self, t):
        lines = []
        for channel in t[1:]:
            count = self.pubsub.subscribe(self.client_id, channel)
            lines.append('1) "subscribe"\n2) %s\n3) (integer) %d' % (quote_value(channel), count))
        return "\n".join(lines)

    def _unsubscribe(self, t):
        lines = []
        for channel in t[1:]:
            count = self.pubsub.unsubscribe(self.client_id, channel)
            lines.append('1) "unsubscribe"\n2) %s\n3) (integer) %d' % (quote_value(channel), count))
        return "\n".join(lines)

    def _help(self, t):
        return HELP_TEXT
