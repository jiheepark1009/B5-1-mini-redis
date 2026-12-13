"""Pub/Sub (보너스 5): 채널 기반 메시징.

- 채널 -> 구독자 목록: 해시맵 + 이중 연결 리스트
- 구독자별 메시지 버퍼: 이중 연결 리스트를 '큐'로 재사용 (뒤에 넣고 앞에서 꺼냄)
"""

from .doubly_linked_list import DoublyLinkedList
from .hash_map import HashMap


class _Client:
    def __init__(self):
        self.channels = DoublyLinkedList()  # 구독 중인 채널 이름들
        self.inbox = DoublyLinkedList()  # 아직 전달되지 않은 (channel, message) 큐


def _find(linked_list, data):
    node = linked_list.head
    while node is not None:
        if node.data == data:
            return node
        node = node.next
    return None


class PubSub:
    def __init__(self):
        self._channels = HashMap()  # channel -> DoublyLinkedList of client_id
        self._clients = HashMap()  # client_id -> _Client

    def _client(self, client_id):
        name = str(client_id)  # 해시맵 key 는 문자열
        client = self._clients.get(name)
        if client is None:
            client = _Client()
            self._clients.put(name, client)
        return client

    def subscribe(self, client_id, channel):
        """구독하고 이 클라이언트의 총 구독 수를 돌려준다 (중복 구독은 무시)."""
        client = self._client(client_id)
        if _find(client.channels, channel) is None:
            client.channels.insert_back(channel)
            subscribers = self._channels.get(channel)
            if subscribers is None:
                subscribers = DoublyLinkedList()
                self._channels.put(channel, subscribers)
            subscribers.insert_back(client_id)
        return len(client.channels)

    def unsubscribe(self, client_id, channel):
        """구독 해제 후 남은 구독 수를 돌려준다."""
        client = self._client(client_id)
        node = _find(client.channels, channel)
        if node is not None:
            client.channels.remove_node(node)
            subscribers = self._channels.get(channel)
            sub_node = _find(subscribers, client_id)
            subscribers.remove_node(sub_node)
            if len(subscribers) == 0:
                self._channels.remove(channel)
        return len(client.channels)

    def subscriptions(self, client_id):
        return list(self._client(client_id).channels)

    def publish(self, channel, message):
        """채널의 모든 구독자 inbox 에 메시지를 넣고, 받은 구독자 수를 돌려준다."""
        subscribers = self._channels.get(channel)
        if subscribers is None:
            return 0
        count = 0
        for client_id in subscribers:
            self._client(client_id).inbox.insert_back((channel, message))
            count += 1
        return count

    def pop_messages(self, client_id):
        """도착한 메시지를 도착 순서대로 모두 꺼낸다 (큐의 앞에서부터)."""
        inbox = self._client(client_id).inbox
        messages = []
        while not inbox.is_empty():
            messages.append(inbox.remove_front())
        return messages
