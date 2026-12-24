"""World-building commands: ``new``, ``add`` and ``list`` (tdd.md §10).

They only write new files.  What ``add`` writes is taken back if it breaks the
world, so a valid world stays valid.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path
from typing import Any, NoReturn

import yaml

from fortress_engine.entities.entity import Episode
from fortress_engine.entities.loader import EntityLoader

_TEMPLATE = Path(__file__).resolve().parents[1] / "stdlib" / "new_world" / "es"


def _identifier(text: str) -> str:
    """Accept only ids that are also safe as a file name."""
    if not re.fullmatch(r"[a-z0-9_-]+", text):
        raise argparse.ArgumentTypeError(
            f"'{text}' may only have a-z, 0-9, '_' and '-'"
        )
    return text


def add_parsers(subparsers: Any) -> None:
    """Register the commands on the program's *subparsers*."""
    new = subparsers.add_parser("new", help="Create a small playable world")
    new.add_argument("world_path", help="Directory to create")
    new.set_defaults(handler=cmd_new)

    listing = subparsers.add_parser("list", help="List what an episode has")
    listing.add_argument("world_path", help="Path to the world directory")
    listing.add_argument("--episode", help="Default: the first one")
    listing.set_defaults(handler=cmd_list)

    add = subparsers.add_parser("add", help="Add a piece to an episode")
    pieces = add.add_subparsers(dest="piece", required=True)

    entity = pieces.add_parser("entity", help="A place, a thing, somebody...")
    entity.add_argument("--type", required=True, help="Whatever the world calls it")
    entity.add_argument("--name", required=True, help="How the player names it")
    entity.add_argument("--in", dest="anchor", help="Where it is (default: nowhere)")
    entity.add_argument("--description", default="")

    passage = pieces.add_parser("passage", help="A way between two places")
    passage.add_argument("--from", dest="origin", required=True)
    passage.add_argument("--to", required=True)
    passage.add_argument("--name", required=True, help="How the player names it")
    passage.add_argument("--one-way", action="store_true")

    action = pieces.add_parser("action", help="What happens after a command")
    action.add_argument("--verb", required=True)
    action.add_argument("--target")
    action.add_argument("--instrument")
    action.add_argument("--context")
    action.add_argument("--output", required=True, help="What the player reads")

    for piece, build in (
        (entity, _entity), (passage, _passage), (action, _action)
    ):
        piece.add_argument("world_path", help="Path to the world directory")
        piece.add_argument("id", type=_identifier)
        piece.add_argument("--episode", help="Default: the first one")
        piece.set_defaults(handler=cmd_add, build=build)


def cmd_new(args: argparse.Namespace) -> None:
    """Copy the starter world to a directory that does not exist yet."""
    path = Path(args.world_path)
    try:
        shutil.copytree(_TEMPLATE, path)
    except OSError as exc:
        _fail(f"cannot create {path}: {exc.strerror or exc}")
    print(f"Created {path}. Try: fortress-engine run {path}")


def cmd_list(args: argparse.Namespace) -> None:
    """Print the entities by type, the passages and the actions."""
    loader, episode = _open(args)
    by_type: dict[str, list[str]] = {}
    for entity in loader.load_shared_entities() + loader.load_entities(episode.id):
        where = f" (in {entity.spatial_anchor})" if entity.spatial_anchor else ""
        by_type.setdefault(entity.type, []).append(
            f"{entity.entity_id}: {entity.name}{where}"
        )
    sections = sorted(by_type.items())
    sections.append(("passages", [
        f"{edge.macro_edge_id}: {edge.passage_name} "
        f"({edge.from_anchor} -> {edge.to_anchor})"
        for edge in loader.load_macro_edges(episode.id)
    ]))
    sections.append(("actions", [
        f"{edge.hyper_edge_id}: {edge.clique.verb} - {edge.name}"
        for edge in loader.load_hyper_edges(episode.id)
    ]))
    print(f"Episode {episode.id}: {episode.name}")
    for title, lines in sections:
        print(f"\n{title} ({len(lines)})")
        for line in lines:
            print(f"  {line}")


def cmd_add(args: argparse.Namespace) -> None:
    """Write one piece in its own file, unless it would break the world."""
    loader, episode = _open(args)
    folder, data, taken = args.build(args, loader, episode.id)
    if args.id in taken:
        _fail(f"'{args.id}' already exists in episode '{episode.id}'")
    before = loader.validate_world()
    path = loader._episode_dir(episode.id) / folder / f"{args.id}.yaml"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as file:
            yaml.safe_dump(data, file, allow_unicode=True, sort_keys=False)
    except OSError as exc:
        _fail(f"cannot write {path}: {exc.strerror}")
    problems = [p for p in loader.validate_world() if p not in before]
    if problems:
        path.unlink()
        _fail("not added:\n  " + "\n  ".join(problems))
    print(f"Added {path}")


Piece = tuple[str, dict[str, Any], set[str]]


def _entity(args: argparse.Namespace, loader: EntityLoader, episode: str) -> Piece:
    known = loader.load_shared_entities() + loader.load_entities(episode)
    return "entities", {
        "entity_id": args.id,
        "type": args.type,
        "name": args.name,
        "components": {"description": args.description},
        "spatial_anchor": args.anchor,
    }, {entity.entity_id for entity in known}


def _passage(args: argparse.Namespace, loader: EntityLoader, episode: str) -> Piece:
    return "macros", {
        "macro_edge_id": args.id,
        "from_anchor": args.origin,
        "to_anchor": args.to,
        "direction": "unidirectional" if args.one_way else "bidirectional",
        "passage_name": args.name,
    }, {edge.macro_edge_id for edge in loader.load_macro_edges(episode)}


def _action(args: argparse.Namespace, loader: EntityLoader, episode: str) -> Piece:
    clique = {"subject": "player", "verb": args.verb}
    for role in ("target", "instrument", "context"):
        if getattr(args, role) is not None:
            clique[role] = getattr(args, role)
    return "actions", {
        "hyper_edge_id": args.id,
        "name": args.id,
        "clique": clique,
        "operators": [],
        "output": args.output,
    }, {edge.hyper_edge_id for edge in loader.load_hyper_edges(episode)}


def _open(args: argparse.Namespace) -> tuple[EntityLoader, Episode]:
    """Return the world's loader and the episode asked for."""
    try:
        loader = EntityLoader(str(args.world_path))
        loader.load_world_config()
        episodes = {episode.id: episode for episode in loader.load_episodes()}
    except (OSError, ValueError) as exc:
        _fail(str(exc))
    if not episodes:
        _fail("the world has no episodes")
    wanted = args.episode or next(iter(episodes))
    if wanted not in episodes:
        _fail(f"episode '{wanted}' not found")
    return loader, episodes[wanted]


def _fail(message: str) -> NoReturn:
    print(f"Error: {message}", file=sys.stderr)
    raise SystemExit(1)
