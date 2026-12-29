"""Reads and writes KiCad's bracket files."""

import re

TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+')


class Text(str):
    """A quoted string."""


def loads(text: str) -> list:
    stack, now = [], []
    for match in TOKEN.finditer(text):
        token = match.group()
        if token == "(":
            stack.append(now)
            now = []
        elif token == ")":
            done, now = now, stack.pop()
            now.append(done)
        elif token[0] == '"':
            now.append(Text(token[1:-1].replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")))
        else:
            now.append(token)
    return now[0]


def dumps(item, depth: int = 0) -> str:
    if isinstance(item, Text):
        return '"' + item.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if not isinstance(item, (list, tuple)):
        return f"{item:.6g}" if isinstance(item, float) else str(item)
    inside = [dumps(i, depth + 1) for i in item]
    flat = "(" + " ".join(inside) + ")"
    if len(flat) < 90 and "\n" not in flat:
        return flat
    tab = "\n" + "\t" * (depth + 1)
    head = [inside.pop(0)]
    while inside and not inside[0].startswith("("):
        head.append(inside.pop(0))
    return "(" + " ".join(head) + "".join(tab + i for i in inside) + "\n" + "\t" * depth + ")"


def find(item: list, name: str) -> list[list]:
    return [i for i in item if isinstance(i, list) and i and i[0] == name]
