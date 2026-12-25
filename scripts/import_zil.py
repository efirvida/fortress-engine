"""Read the places and things of a game written in ZIL, as plain data.

Usage: python scripts/import_zil.py <dungeon.zil> [NAME ...]

An aid to write ``worlds/zork``: it copies what the original declares (names,
exits, flags, texts) so nobody types it by hand.  What its routines do is not
read: those rules are written in the world.  The engine never uses this.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

DIRECTIONS = (
    "NORTH", "EAST", "WEST", "SOUTH", "NE", "NW", "SE", "SW", "UP", "DOWN",
    "IN", "OUT", "LAND", "CROSS",
)
_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[<>()]|;|[^\s<>()";]+')


class Text(str):
    """A quoted string, told apart from an atom."""


def read(source: str) -> list[Any]:
    """Return the nested lists of *source*, without its comments."""
    root: list[Any] = []
    stack = [root]
    skip_at: list[int] = []  # depths where a comment takes the next form
    for token in _TOKEN.findall(source):
        if token == ";":
            skip_at.append(len(stack))
            continue
        if token in "<(":
            form: list[Any] = []
            stack[-1].append(form)
            stack.append(form)
            continue
        if token in ">)":
            stack.pop()
        elif token.startswith('"'):
            stack[-1].append(Text(_plain(token[1:-1])))
        else:
            stack[-1].append(token)
        if skip_at and skip_at[-1] == len(stack):
            skip_at.pop()
            stack[-1].pop()
    return root


def _plain(text: str) -> str:
    """Undo the line breaks of the source: only ``|`` is a real one."""
    text = re.sub(r"\\(.)", r"\1", text)
    text = re.sub(r"\|\n?", "\0", text).replace("\n", " ")
    return text.replace("\0", "\n")


def exit_of(words: list[Any]) -> dict[str, Any]:
    """Return an exit as data: ``to``, ``if``, ``open``, ``else``, ``by``."""
    if isinstance(words[0], Text):
        return {"else": str(words[0])}
    if words[0] == "PER":
        return {"by": words[1]}
    found: dict[str, Any] = {"to": words[1]}
    if "IF" in words:
        at = words.index("IF")
        found["open" if words[at + 2:at + 4] == ["IS", "OPEN"] else "if"] = (
            words[at + 1]
        )
    if "ELSE" in words:
        found["else"] = str(words[words.index("ELSE") + 1])
    return found


def things(source: str) -> dict[str, dict[str, Any]]:
    """Return every ROOM and OBJECT of *source* by its name."""
    found: dict[str, dict[str, Any]] = {}
    for form in read(source):
        if not isinstance(form, list) or form[:1] not in (["ROOM"], ["OBJECT"]):
            continue
        thing: dict[str, Any] = {"kind": form[0], "exits": {}}
        for prop in form[2:]:
            key, *values = prop
            if key in DIRECTIONS and not (key == "IN" and len(values) == 1
                                          and not isinstance(values[0], Text)):
                thing["exits"][key] = exit_of(values)
            elif key in ("SYNONYM", "ADJECTIVE", "FLAGS", "GLOBAL", "PSEUDO"):
                thing[key] = [str(v) for v in values]
            else:
                thing[key] = values[0] if len(values) == 1 else values
        found[form[1]] = thing
    return found


if __name__ == "__main__":
    declared = things(Path(sys.argv[1]).read_text(encoding="latin-1"))
    wanted = sys.argv[2:] or list(declared)
    json.dump({n: declared[n] for n in wanted}, sys.stdout, indent=1)
