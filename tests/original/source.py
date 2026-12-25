"""Reads the original Turbo Pascal game (1995) as data.

``docs/original-source/FORT1.PAS`` and ``FORT2.PAS`` build every room with
nested ``new( PClass, Init( ... ))`` expressions.  This module evaluates them,
so tests can compare our world with the game it reproduces instead of with a
hand-made transcription.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / "docs" / "original-source"

LWEIGHT = 40  # CASTLES.PAS: what the player can carry
OPEN_DOOR = "\0\0\0"

# Names of the Init arguments of every class in CASTLES.PAS.
_SIGNATURES: dict[str, tuple[str, ...]] = {
    "Thing": ("name", "desc", "weight"),
    "Troll": ("name", "desc", "likes", "happy", "unhappy"),
    "Guard": ("name", "desc", "confession", "weapon"),
    "Daugther": ("name", "desc", "confession", "weapon"),
    "Hidden": ("name", "desc", "breaker", "hidden"),
    "Linking": ("name", "desc", "key", "text", "to"),
    "OpenLink": ("name", "desc", "text", "to"),
    "DangerLink": ("name", "desc", "key", "text", "talisman", "to"),
    "DangerLink2": ("name", "desc", "key", "text", "talisman", "to"),
    "RiddleLink": ("name", "desc", "riddle", "answer", "text", "to"),
}
LINKS = {"Linking", "OpenLink", "DangerLink", "DangerLink2", "RiddleLink"}


@dataclass
class Thing:
    """One object of the original game, of any class."""

    kind: str
    args: dict = field(default_factory=dict)

    def __getattr__(self, name):
        try:
            return self.args[name]
        except KeyError:
            raise AttributeError(name) from None

    @property
    def is_link(self) -> bool:
        return self.kind in LINKS


@dataclass
class Room:
    number: int
    name: str
    desc: str
    things: list[Thing] = field(default_factory=list)


_TOKEN = re.compile(
    rb"\s*(?:\{[^}]*\}\s*)*(?:"
    rb"(?P<str>'(?:[^']|'')*')|#(?P<chr>\d+)|(?P<num>\d+)"
    rb"|(?P<id>[A-Za-z_]\w*)|(?P<op>.))",
    re.S,
)


class _Parser:
    """Recursive-descent evaluator for the expressions used in SetData."""

    def __init__(self, data: bytes, keys: list[str]):
        self.tokens = [
            (m.lastgroup, m.group(m.lastgroup))
            for m in _TOKEN.finditer(data)
            if m.lastgroup
        ]
        self.pos = 0
        self.keys = keys

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, b"")

    def take(self, expected: bytes | None = None) -> bytes:
        kind, value = self.peek()
        if expected is not None and value.lower() != expected.lower():
            raise SyntaxError(f"expected {expected!r}, got {value!r} at {self.pos}")
        self.pos += 1
        return value

    def expression(self):
        value = self.term()
        while self.peek()[1] in (b"+", b"-"):
            sign = self.take()
            other = self.term()
            value = value - other if sign == b"-" else value + other
        return value

    def term(self):
        kind, value = self.peek()
        if kind in ("str", "chr"):
            text = b""
            while self.peek()[0] in ("str", "chr"):
                kind, raw = self.peek()
                self.pos += 1
                text += (
                    raw[1:-1].replace(b"''", b"'")
                    if kind == "str"
                    else bytes([int(raw)])
                )
            return text.decode("cp850").replace("\r", "\n")
        self.pos += 1
        if kind == "num":
            return int(value)
        name = value.lower()
        if name == b"lweight":
            return LWEIGHT
        if name == b"opendoor":
            return OPEN_DOOR
        if name == b"_silence":
            return "No desea hablar con usted."
        if name == b"nil":
            return None
        if name in (b"pred", b"succ"):
            self.take(b"(")
            number = self.expression()
            self.take(b")")
            return number + (1 if name == b"succ" else -1)
        if name == b"decodeline":
            for expected in (b"(", b"key", b"["):
                self.take(expected)
            index = int(self.take())
            self.take(b"]")
            self.take(b")")
            return self.keys[index - 1]
        if name == b"rooms":
            self.take(b"[")
            index = int(self.take())
            self.take(b"]")
            return index
        if name == b"new":
            self.take(b"(")
            kind = self.take().decode()[1:]
            self.take(b",")
            self.take(b"Init")
            args = self.arguments()
            self.take(b")")
            return Thing(kind, dict(zip(_SIGNATURES[kind], args, strict=True)))
        raise SyntaxError(f"unexpected {value!r}")

    def arguments(self) -> list:
        self.take(b"(")
        args = [self.expression()]
        while self.peek()[1] == b",":
            self.take()
            args.append(self.expression())
        self.take(b")")
        return args


def _decode_keys(data: bytes) -> list[str]:
    """Decode FORT1's ``key`` table (every byte is shifted by 20)."""
    start = data.find(b"key : array")
    if start < 0:
        return []
    body = data[data.index(b"= (", start) + 3 : data.index(b"RoomAr : array", start)]
    keys: list[bytes] = [b""]
    for match in re.finditer(rb"'((?:[^']|'')*)'|(,)", body):
        if match.group(2):
            keys.append(b"")
        else:
            keys[-1] += match.group(1).replace(b"''", b"'")
    return [bytes((b - 20) % 256 for b in k).decode("cp850") for k in keys]


def load(part: int) -> dict[int, Room]:
    """Return the rooms of *part* (1 or 2) by their number in the source."""
    data = (SOURCE / f"FORT{part}.PAS").read_bytes()
    keys = _decode_keys(data)

    headers = data[data.index(b"RoomAr : array") : data.index(b"procedure SetData")]
    entries: list[tuple[str, str]] = []
    for match in re.finditer(rb"name\s*:(.*?);\s*desc\s*:(.*?)\)\s*(?=,\s*\(|\);)", headers, re.S):
        name, desc = (_Parser(g, keys).expression() for g in match.groups())
        entries.append((name, desc))
    if part == 1:  # rooms 31-48 share an entry, as in the main program
        entries = entries[:30] + [entries[30]] * 18 + entries[31:]
    rooms = {n: Room(n, name, desc) for n, (name, desc) in enumerate(entries, 1)}

    body = data[data.index(b"procedure SetData") : data.index(b"procedure SuccessSound;", data.index(b"procedure SetData"))]
    blocks = re.split(rb"with rooms\[(\d+)\]\^ do", body)
    for number, block in zip(blocks[1::2], blocks[2::2], strict=True):
        for match in re.finditer(rb"insert\(\s*(?=new)", block, re.I):
            rooms[int(number)].things.append(
                _Parser(block[match.end() :], keys).expression()
            )
    return rooms


def endings(part: int) -> list[str]:
    """Return the lines the main program of *part* prints after winning."""
    data = (SOURCE / f"FORT{part}.PAS").read_bytes()
    start = data.rindex(b"if f^.Goal")
    body = data[start : data.index(b"DefeatSound", start)]
    return [
        _Parser(body[match.end() :], []).expression()
        for match in re.finditer(rb"f\^\.Output\(", body)
    ]


def screen(unit: str, name: str) -> str:
    """Return the text of a scrolling screen: *name* in ``<unit>.PAS``."""
    data = (SOURCE / f"{unit}.PAS").read_bytes()
    start = data.index(b"(", data.index(name.encode() + b" : array"))
    parser = _Parser(data[start:], [])
    parser.take(b"(")
    lines = [parser.expression()]
    while parser.peek()[1] == b",":
        parser.take()
        lines.append(parser.expression())
    # One line ends in a NUL, which DOS shows as nothing.
    return "\n".join(lines).replace("\0", "").strip("\n")
