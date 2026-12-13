"""REPL: 입력 -> 파싱 -> 실행 -> 출력을 반복한다."""

from .commands import CommandProcessor
from .pubsub import PubSub
from .store import Store

PROMPT = "mini-redis> "


def run(input_fn=input, output_fn=print):
    processor = CommandProcessor(Store(), PubSub())
    while True:
        try:
            line = input_fn(PROMPT)
        except EOFError:  # Ctrl-D 또는 파이프 입력 끝
            output_fn("")
            break
        except KeyboardInterrupt:  # Ctrl-C: 현재 줄만 취소
            output_fn("")
            continue
        if line.strip().lower() in ("exit", "quit"):
            output_fn("bye")
            break
        result = processor.execute(line)
        if result is not None:
            output_fn(result)
        for message in processor.pending_messages():  # 구독 메시지 푸시
            output_fn(message)
