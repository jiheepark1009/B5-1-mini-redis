"""입력 한 줄을 토큰으로 나누고, 정수를 엄격하게 파싱한다."""


class ParseError(Exception):
    """따옴표가 닫히지 않은 경우 등 문법 오류."""


_SPACES = " \t\r\n"
_ESCAPES_IN = "ntr\"\\"
_ESCAPES_OUT = "\n\t\r\"\\"


def tokenize(line):
    """공백으로 나누되 "..." / '...' 로 감싼 부분은 하나의 토큰으로 본다.

    큰따옴표 안에서는 \\" \\\\ \\n \\t \\r 이스케이프를 지원한다.
    예)  SET name "Alice Kim"  ->  ['SET', 'name', 'Alice Kim']
    """
    tokens = []
    current = []
    in_token = False
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote is None:
            if ch in _SPACES:
                if in_token:
                    tokens.append("".join(current))
                    current = []
                    in_token = False
            elif ch == '"' or ch == "'":
                quote = ch
                in_token = True  # 빈 문자열 "" 도 토큰이 된다
            else:
                current.append(ch)
                in_token = True
        else:
            if ch == "\\" and quote == '"' and i + 1 < len(line):
                nxt = line[i + 1]
                pos = _ESCAPES_IN.find(nxt)
                current.append(_ESCAPES_OUT[pos] if pos >= 0 else nxt)
                i += 1
            elif ch == quote:
                quote = None
            else:
                current.append(ch)
        i += 1
    if quote is not None:
        raise ParseError("unbalanced quotes in request")
    if in_token:
        tokens.append("".join(current))
    return tokens


def parse_int(text):
    """'123', '-5', '+7' 만 정수로 인정한다. 실패하면 None.

    int() 는 ' 5', '1_000' 같은 값도 받아주므로 직접 검사한다.
    """
    if text == "":
        return None
    body = text[1:] if text[0] in "+-" else text
    if body == "":
        return None
    for ch in body:
        if ch < "0" or ch > "9":
            return None
    return int(text)


def quote_value(value):
    """Redis 스타일 출력용: 값을 "..." 로 감싸고 특수문자를 이스케이프한다."""
    out = ['"']
    for ch in value:
        pos = _ESCAPES_OUT.find(ch)
        if pos >= 0:
            out.append("\\" + _ESCAPES_IN[pos])
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)
