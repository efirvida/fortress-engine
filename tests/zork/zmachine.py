"""The authentic Zork: a small Z-machine (version 3) that plays the compiled games.

It is the referee of the port.  Nothing in ``src/`` may use it.  Opcodes follow
the Z-Machine Standards Document 1.1.
"""

from __future__ import annotations

import copy
import random
from pathlib import Path

ORIGINAL = Path(__file__).parent / "original"
ALPHABET = (
    "abcdefghijklmnopqrstuvwxyz",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    " \n0123456789.,!?_#'\"/\\-:()",
)
PROPERTIES = 31  # defaults before the first object
OBJECT_SIZE = 9
PARENT, SIBLING, CHILD = 4, 5, 6


def signed(value: int) -> int:
    return value - 0x10000 if value & 0x8000 else value


class Zork:
    """One game in progress.  ``play(command)`` returns what is read."""

    def __init__(self, number: int, seed: int = 0) -> None:
        self.mem = bytearray((ORIGINAL / f"zork{number}.z3").read_bytes())
        self.rng = random.Random(seed)
        self.high = self.word(0x04)
        self.pc = self.word(0x06)
        self.dictionary = self.word(0x08)
        self.objects = self.word(0x0A)
        self.globals = self.word(0x0C)
        self.abbreviations = self.word(0x18)
        self.stack: list[int] = []
        # return address, where to store, locals, size of the stack below
        self.frames: list[tuple[int, int | None, list[int], int]] = []
        self.locals: list[int] = []
        self.out: list[str] = []
        self.tables: list[list[int]] = []
        self.over = False
        self.waiting: tuple[int, int] | None = None
        self.saved: tuple | None = None
        self._words()
        self._run()
        self.intro = self._text()

    # --- what a test asks ---------------------------------------------------

    def play(self, command: str) -> str:
        assert self.waiting is not None and not self.over
        self._read(command)
        self._run()
        return self._text()

    def object_named(self, name: str) -> int:
        """The one object whose short name is *name*."""
        (found,) = [n for n in range(1, 256) if self._name(n) == name]
        return found

    def where(self, name: str) -> str:
        return self._name(self._relative(self.object_named(name), PARENT))

    def _name(self, number: int) -> str:
        table = self.word(self._object(number) + 7) if number else 0
        return self._decode(table + 1)[0] if table and self.mem[table] else ""

    def _text(self) -> str:
        text = "".join(self.out)
        self.out = []
        return text

    # --- memory -------------------------------------------------------------

    def word(self, at: int) -> int:
        return self.mem[at] << 8 | self.mem[at + 1]

    def put(self, at: int, value: int) -> None:
        self.mem[at] = value >> 8 & 0xFF
        self.mem[at + 1] = value & 0xFF

    def get(self, name: int, peek: bool = False) -> int:
        if name == 0:
            return self.stack[-1] if peek else self.stack.pop()
        if name < 16:
            return self.locals[name - 1]
        return self.word(self.globals + 2 * (name - 16))

    def set(self, name: int, value: int, poke: bool = False) -> None:
        value &= 0xFFFF
        if name == 0:
            if poke:
                self.stack[-1] = value
            else:
                self.stack.append(value)
        elif name < 16:
            self.locals[name - 1] = value
        else:
            self.put(self.globals + 2 * (name - 16), value)

    # --- text ---------------------------------------------------------------

    def _decode(self, at: int) -> tuple[str, int]:
        codes: list[int] = []
        while True:
            word = self.word(at)
            at += 2
            codes += [word >> 10 & 31, word >> 5 & 31, word & 31]
            if word & 0x8000:
                break
        text, shift, i = "", 0, 0
        while i < len(codes):
            code = codes[i]
            i += 1
            if code in (4, 5):
                shift = code - 3
                continue
            if code == 0:
                text += " "
            elif code < 4:
                if i == len(codes):
                    break
                entry = self.abbreviations + 2 * (32 * (code - 1) + codes[i])
                text += self._decode(2 * self.word(entry))[0]
                i += 1
            elif shift == 2 and code == 6:
                if i + 1 >= len(codes):
                    break
                text += chr(codes[i] << 5 | codes[i + 1])
                i += 2
            else:
                text += ALPHABET[shift][code - 6]
            shift = 0
        return text, at

    def _words(self) -> None:
        at = self.dictionary
        count = self.mem[at]
        self.separators = {chr(c) for c in self.mem[at + 1:at + 1 + count]}
        at += count + 1
        size, entries = self.mem[at], self.word(at + 1)
        self.words = {
            bytes(self.mem[at + 3 + size * n:at + 7 + size * n]): at + 3 + size * n
            for n in range(entries)
        }

    def _encode(self, word: str) -> bytes:
        codes: list[int] = []
        for char in word:
            for shift in (0, 2):
                if char in ALPHABET[shift][2 if shift else 0:]:
                    codes += ([5] if shift else []) + [
                        ALPHABET[shift].index(char) + 6
                    ]
                    break
            else:
                codes += [5, 6, ord(char) >> 5 & 31, ord(char) & 31]
        codes = (codes + [5] * 6)[:6]
        first = codes[0] << 10 | codes[1] << 5 | codes[2]
        last = 0x8000 | codes[3] << 10 | codes[4] << 5 | codes[5]
        return first.to_bytes(2, "big") + last.to_bytes(2, "big")

    def _read(self, command: str) -> None:
        text, parse = self.waiting or (0, 0)
        self.waiting = None
        command = command.lower()[: self.mem[text] - 1]
        raw = command.encode("latin1")
        self.mem[text + 1:text + 2 + len(raw)] = raw + b"\0"
        found: list[tuple[str, int]] = []
        start: int | None = None
        for i, char in enumerate(command + " "):
            if char == " " or char in self.separators:
                if start is not None:
                    found.append((command[start:i], start))
                    start = None
                if char != " ":
                    found.append((char, i))
            elif start is None:
                start = i
        found = found[: self.mem[parse]]
        self.mem[parse + 1] = len(found)
        for n, (word, begin) in enumerate(found):
            at = parse + 2 + 4 * n
            self.put(at, self.words.get(self._encode(word), 0))
            self.mem[at + 2] = len(word)
            self.mem[at + 3] = begin + 1

    def _print(self, text: str) -> None:
        self.out.append(text)

    # --- objects ------------------------------------------------------------

    def _object(self, number: int) -> int:
        return self.objects + 2 * PROPERTIES + OBJECT_SIZE * (number - 1)

    def _relative(self, number: int, kind: int) -> int:
        return self.mem[self._object(number) + kind] if number else 0

    def _remove(self, number: int) -> None:
        parent = self._relative(number, PARENT)
        if not parent:
            return
        sibling = self._relative(number, SIBLING)
        at = self._object(parent) + CHILD
        while self.mem[at] != number:
            at = self._object(self.mem[at]) + SIBLING
        self.mem[at] = sibling
        self.mem[self._object(number) + PARENT] = 0
        self.mem[self._object(number) + SIBLING] = 0

    def _insert(self, number: int, into: int) -> None:
        self._remove(number)
        here, there = self._object(number), self._object(into)
        self.mem[here + PARENT] = into
        self.mem[here + SIBLING] = self.mem[there + CHILD]
        self.mem[there + CHILD] = number

    def _properties(self, number: int):
        """Yield (property, address of its data, size)."""
        at = self.word(self._object(number) + 7)
        at += 1 + 2 * self.mem[at]
        while self.mem[at]:
            size = (self.mem[at] >> 5) + 1
            yield self.mem[at] & 31, at + 1, size
            at += 1 + size

    # --- running ------------------------------------------------------------

    def _byte(self) -> int:
        self.pc += 1
        return self.mem[self.pc - 1]

    def _operand(self, kind: int) -> int:
        if kind == 0:
            self.pc += 2
            return self.word(self.pc - 2)
        return self._byte() if kind == 1 else self.get(self._byte())

    def _operands(self) -> list[int]:
        kinds, found = self._byte(), []
        for shift in (6, 4, 2, 0):
            kind = kinds >> shift & 3
            if kind == 3:
                break
            found.append(self._operand(kind))
        return found

    def _store(self, value: int) -> None:
        self.set(self._byte(), value)

    def _branch(self, happens: bool) -> None:
        first = self._byte()
        offset = first & 63
        if not first & 64:
            offset = offset << 8 | self._byte()
            if offset & 0x2000:
                offset -= 0x4000
        if happens == bool(first & 128):
            if offset in (0, 1):
                self._return(offset)
            else:
                self.pc += offset - 2

    def _call(self, args: list[int], store: int | None) -> None:
        if not args[0]:
            if store is not None:
                self.set(store, 0)
            return
        self.frames.append((self.pc, store, self.locals, len(self.stack)))
        self.pc = 2 * args[0]
        count = self._byte()
        self.locals = [self._operand(0) for _ in range(count)]
        for i, value in enumerate(args[1:count + 1]):
            self.locals[i] = value

    def _return(self, value: int) -> None:
        self.pc, store, self.locals, size = self.frames.pop()
        del self.stack[size:]
        if store is not None:
            self.set(store, value)

    def _state(self) -> tuple:
        return copy.deepcopy(
            (self.mem, self.pc, self.stack, self.frames, self.locals)
        )

    def _run(self) -> None:
        while self.waiting is None and not self.over:
            op = self._byte()
            if op < 0x80:
                args = [
                    self._operand(2 if op & 64 else 1),
                    self._operand(2 if op & 32 else 1),
                ]
                self._two(op & 31, args)
            elif op < 0xB0:
                self._one(op & 15, self._operand(op >> 4 & 3))
            elif op < 0xC0:
                self._zero(op & 15)
            elif op < 0xE0:
                self._two(op & 31, self._operands())
            else:
                self._many(op & 31, self._operands())

    def _two(self, op: int, args: list[int]) -> None:
        a, b = args[0], args[1]
        if op == 1:
            self._branch(a in args[1:])
        elif op == 2:
            self._branch(signed(a) < signed(b))
        elif op == 3:
            self._branch(signed(a) > signed(b))
        elif op in (4, 5):
            value = signed(self.get(a, True)) + (1 if op == 5 else -1)
            self.set(a, value, True)
            self._branch(value > signed(b) if op == 5 else value < signed(b))
        elif op == 6:
            self._branch(self._relative(a, PARENT) == b)
        elif op == 7:
            self._branch(a & b == b)
        elif op == 8:
            self._store(a | b)
        elif op == 9:
            self._store(a & b)
        elif op in (10, 11, 12):
            at, bit = self._object(a) + b // 8, 128 >> b % 8
            if op == 10:
                self._branch(bool(a and self.mem[at] & bit))
            elif op == 11:
                self.mem[at] |= bit
            else:
                self.mem[at] &= ~bit
        elif op == 13:
            self.set(a, b, True)
        elif op == 14:
            self._insert(a, b)
        elif op == 15:
            self._store(self.word(a + 2 * b & 0xFFFF))
        elif op == 16:
            self._store(self.mem[a + b & 0xFFFF])
        elif op == 17:
            for number, at, size in self._properties(a):
                if number == b:
                    self._store(self.mem[at] if size == 1 else self.word(at))
                    return
            self._store(self.word(self.objects + 2 * (b - 1)))
        elif op == 18:
            self._store(next((at for n, at, _ in self._properties(a) if n == b), 0))
        elif op == 19:
            numbers = [n for n, _, _ in self._properties(a)] + [0]
            self._store(numbers[numbers.index(b) + 1] if b else numbers[0])
        else:
            x, y = signed(a), signed(b)
            quotient = abs(x) // abs(y) if op > 22 else 0
            if (x < 0) != (y < 0):
                quotient = -quotient
            self._store({
                20: x + y, 21: x - y, 22: x * y, 23: quotient,
                24: x - y * quotient,
            }[op])

    def _one(self, op: int, a: int) -> None:
        if op == 0:
            self._branch(a == 0)
        elif op in (1, 2, 3):
            value = self._relative(a, {1: SIBLING, 2: CHILD, 3: PARENT}[op])
            self._store(value)
            if op != 3:
                self._branch(value != 0)
        elif op == 4:
            self._store((self.mem[a - 1] >> 5) + 1 if a else 0)
        elif op in (5, 6):
            self.set(a, self.get(a, True) + (1 if op == 5 else -1), True)
        elif op == 7:
            self._print(self._decode(a)[0])
        elif op == 9:
            self._remove(a)
        elif op == 10:
            self._print(self._name(a))
        elif op == 11:
            self._return(a)
        elif op == 12:
            self.pc += signed(a) - 2
        elif op == 13:
            self._print(self._decode(2 * a)[0])
        elif op == 14:
            self._store(self.get(a, True))
        elif op == 15:
            self._store(~a)
        else:
            raise NotImplementedError(f"1OP:{op}")

    def _zero(self, op: int) -> None:
        if op in (0, 1):
            self._return(1 - op)
        elif op in (2, 3):
            text, self.pc = self._decode(self.pc)
            self._print(text)
            if op == 3:
                self._print("\n")
                self._return(1)
        elif op == 4:
            pass
        elif op == 5:
            self.saved = self._state()
            self._branch(True)
        elif op == 6:
            if self.saved is None:
                self._branch(False)
            else:
                (self.mem, self.pc, self.stack, self.frames, self.locals) = (
                    copy.deepcopy(self.saved)
                )
                self._branch(True)
        elif op == 8:
            self._return(self.stack.pop())
        elif op == 9:
            self.stack.pop()
        elif op == 10:
            self.over = True
        elif op == 11:
            self._print("\n")
        elif op == 12:
            pass  # status line: not part of the text
        elif op == 13:
            self._branch(True)
        else:
            raise NotImplementedError(f"0OP:{op}")

    def _many(self, op: int, args: list[int]) -> None:
        if op == 0:
            self._call(args, self._byte())
        elif op == 1:
            self.put(args[0] + 2 * args[1] & 0xFFFF, args[2])
        elif op == 2:
            self.mem[args[0] + args[1] & 0xFFFF] = args[2] & 0xFF
        elif op == 3:
            for number, at, size in self._properties(args[0]):
                if number == args[1]:
                    if size == 1:
                        self.mem[at] = args[2] & 0xFF
                    else:
                        self.put(at, args[2])
        elif op == 4:
            self.waiting = (args[0], args[1])
        elif op == 5:
            self._print(chr(args[0]))
        elif op == 6:
            self._print(str(signed(args[0])))
        elif op == 7:
            limit = signed(args[0])
            if limit <= 0:
                self._store(0)
            else:
                self._store(self.rng.randint(1, limit))
        elif op == 8:
            self.stack.append(args[0])
        elif op == 9:
            self.set(args[0], self.stack.pop(), True)
        elif op in (10, 11, 19, 20, 21):
            pass  # windows, streams and sounds
        else:
            raise NotImplementedError(f"VAR:{op}")
