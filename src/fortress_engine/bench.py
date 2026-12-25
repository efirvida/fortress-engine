"""A world played blind, to measure how well a program reasons.

Whoever plays gets what a person would read and nothing else: no state, no
list of things, no map.  It answers with a command, as typed.  At the end a
report tells how far it got and what it cost.

There are two ways in:

- :class:`Arena`, from Python: ``reset()`` and ``step(command)``;
- :func:`serve`, lines of JSON over two streams, for a program in any
  language; ``fortress-engine bench`` speaks it on its standard streams, or
  runs the program that plays and speaks it with that one.

Nothing here knows any world: the same report comes out of all of them.
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import IO, Any

from fortress_engine.engine.session import GameSession, build_session
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.events.event_types import (
    EPISODE_COMPLETED,
    ERROR_OUTPUT,
    GAME_COMPLETED,
    GAME_OVER,
    HINT_GIVEN,
    TURN_ENDED,
    EngineEvent,
)

#: Commands a game may take when nobody says how many.
MAX_COMMANDS = 1000
#: Which version of the lines :func:`serve` writes.
PROTOCOL = 1


@dataclass(frozen=True)
class Observation:
    """What whoever plays gets after a command, or at the start.

    Attributes:
        text: Everything told since the last command, as a person reads it.
        commands: How many commands have been given.
        episode: The id of the part of the world in play.
        done: Whether the game is over, for whatever reason.
        won: Whether it is over because the world was finished.
    """

    text: str
    commands: int
    episode: str
    done: bool
    won: bool


class Arena:
    """A world to be played blind, from its beginning, and measured.

    Args:
        world: Folder of the world.
        seed: Where luck starts; the same one repeats the same game.
        max_commands: After so many the game is over.
        undo: Let a turn be taken back, so that dying is not the end.
        watch: Flags of the world to tell in the report, such as a score.
        cache: Where episodes are kept as read (see ``build_session``).
    """

    def __init__(
        self,
        world: str | Path,
        *,
        seed: int = 0,
        max_commands: int = MAX_COMMANDS,
        undo: bool = False,
        watch: Iterable[str] = (),
        cache: str | Path | None = None,
    ) -> None:
        self._world = Path(world)
        self._seed = seed
        self._max_commands = max_commands
        self._undo = undo
        self._watch = tuple(watch)
        self._cache = cache
        self._fingerprint = EntityLoader(str(world)).fingerprint()
        self._session: GameSession | None = None
        self._told: list[str] = []
        self._events: list[EngineEvent] = []
        self._transcript: list[dict[str, str]] = []
        self._commands = 0
        self._ended: str | None = None
        self._visited: dict[str, int] = {}
        self._counts = dict.fromkeys(
            ("turns", "refused", "hints", "deaths", "episodes_completed"), 0
        )

    # -- Playing ------------------------------------------------------------

    def reset(self) -> Observation:
        """Start the world again and return what it tells first."""
        self._told.clear()
        self._events.clear()
        self._transcript.clear()
        self._commands = 0
        self._ended = None
        self._visited = {}
        self._counts = dict.fromkeys(self._counts, 0)
        session = build_session(
            self._world,
            output=self._told.append,
            seed=self._seed,
            cache=self._cache,
        )
        if not self._undo:
            session.orchestrator.undo_levels = 0
        session.event_bus.subscribe("*", self._events.append)
        self._session = session
        return self._observe("")

    def step(self, command: str) -> Observation:
        """Give *command* to the world and return what came of it.

        Once the game is over nothing else happens.
        """
        session = self._playing()
        if self._ended is None:
            self._commands += 1
            session.orchestrator.execute_turn(command)
        return self._observe(command)

    def stop(self) -> None:
        """End the game because whoever plays gave up."""
        self._playing()
        self._ended = self._ended or "stopped"

    @property
    def manual(self) -> dict[str, Any]:
        """What a person knows before playing: the name and the language."""
        config = self._playing().world_config
        return {"name": str(config["name"]), "language": str(config["language"])}

    @property
    def words(self) -> list[str]:
        """The verbs the world understands: what its help tells a person."""
        vocabulary = EntityLoader(str(self._world)).load_vocabulary()
        return [] if vocabulary is None else sorted(vocabulary.verbs)

    # -- Measuring ----------------------------------------------------------

    def report(self) -> dict[str, Any]:
        """Return how the game went; the same world and seed give the same."""
        session = self._playing()
        return {
            "protocol": PROTOCOL,
            "world_id": str(session.world_config["world_id"]),
            "world_fingerprint": self._fingerprint,
            "seed": self._seed,
            "max_commands": self._max_commands,
            "undo": self._undo,
            "ended": self._ended or "playing",
            "won": self._ended == "won",
            "commands": self._commands,
            **self._counts,
            "episodes": len(session.episodes),
            "places_visited": sum(self._visited.values()),
            "flags": {
                name: session.state.get_flag(name) for name in self._watch
            },
        }

    @property
    def transcript(self) -> list[dict[str, str]]:
        """Every command given and what was told after it, from the start."""
        return [dict(entry) for entry in self._transcript]

    # -- Inside -------------------------------------------------------------

    def _playing(self) -> GameSession:
        if self._session is None:
            raise RuntimeError("reset() starts the game")
        return self._session

    def _observe(self, command: str) -> Observation:
        """Count what has just happened and tell what whoever plays reads."""
        session = self._playing()
        undoing = False
        for event in self._events:
            if event.type == TURN_ENDED:
                self._counts["turns"] += 1
            elif event.type == ERROR_OUTPUT:
                self._counts["refused"] += 1
            elif event.type == HINT_GIVEN:
                self._counts["hints"] += 1
            elif event.type == EPISODE_COMPLETED:
                self._counts["episodes_completed"] += 1
            elif event.type == GAME_COMPLETED:
                self._ended = "won"
            elif event.type == GAME_OVER and self._ended is None:
                if event.payload.get("reason") == "player_quit":
                    self._ended = "quit"
                    continue
                self._counts["deaths"] += 1
                if self._undo and session.orchestrator.can_undo:
                    undoing = True  # the turn can be taken back: not the end
                else:
                    self._ended = "lost"
        self._events.clear()
        if undoing and self._ended is None:
            session.orchestrator.offer_undo()
            self._events.clear()
        state = session.state
        episode = state.current_episode_id
        self._visited[episode] = max(
            self._visited.get(episode, 0), len(state.visited)
        )
        if self._ended is None and self._commands >= self._max_commands:
            self._ended = "out_of_commands"
        text = "\n\n".join(text.strip("\n") for text in self._told)
        self._told.clear()
        self._transcript.append({"command": command, "text": text})
        return Observation(
            text=text,
            commands=self._commands,
            episode=episode,
            done=self._ended is not None,
            won=self._ended == "won",
        )


# ---------------------------------------------------------------------------
# Lines of JSON, for a program in any language
# ---------------------------------------------------------------------------


def serve(
    arena: Arena,
    commands: Iterable[str],
    out: IO[str],
    *,
    words: bool = False,
) -> dict[str, Any]:
    """Play *arena* with whoever writes *commands*; return the report.

    Each line written to *out* is a JSON object with a ``type``:

    - ``start``: ``name``, ``language``, ``max_commands`` and the first
      ``text``; with *words*, the verbs the world understands too;
    - ``observation``: the fields of :class:`Observation`, after each command;
    - ``report``: how the game went, the last line.

    Each line read is a command: plain text, or ``{"command": "..."}``.  The
    game ends when it is over, or when no more lines come.
    """

    def say(kind: str, **fields: Any) -> None:
        out.write(json.dumps({"type": kind, **fields}, ensure_ascii=False))
        out.write("\n")
        out.flush()

    first = arena.reset()
    say(
        "start",
        protocol=PROTOCOL,
        **arena.manual,
        **({"words": arena.words} if words else {}),
        max_commands=arena.report()["max_commands"],
        text=first.text,
    )
    done = first.done
    for line in commands if not done else ():
        observation = arena.step(_command_in(line))
        say("observation", **asdict(observation))
        if observation.done:
            break
    else:
        arena.stop()
    report = arena.report()
    say("report", **report)
    return report


def _command_in(line: str) -> str:
    """Return the command a line carries, as JSON or as it is."""
    line = line.strip()
    if line.startswith("{"):
        try:
            said = json.loads(line)
        except ValueError:
            return line
        if isinstance(said, dict) and isinstance(said.get("command"), str):
            return said["command"]
    return line


def play_with(
    arena: Arena, agent: Sequence[str], *, words: bool = False
) -> dict[str, Any]:
    """Run the program *agent* and play *arena* with it; return the report.

    It reads the lines of :func:`serve` on its standard input and writes its
    commands on its standard output, one in each line.
    """
    with subprocess.Popen(  # noqa: S603 - the program is whoever runs this
        list(agent),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as process:
        assert process.stdin is not None and process.stdout is not None
        try:
            return serve(arena, process.stdout, process.stdin, words=words)
        except BrokenPipeError:  # it left without reading the end
            arena.stop()
            return arena.report()
        finally:
            try:
                process.stdin.close()
            except BrokenPipeError:
                pass


# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------


def add_parsers(subparsers: Any) -> None:
    """Register ``bench`` on the program's *subparsers*."""
    bench = subparsers.add_parser(
        "bench",
        help="Let a program play a world blind and measure it",
        description=(
            "Play a world with lines of JSON: what a person would read goes "
            "out, a command comes in.  The last line is the report."
        ),
    )
    bench.add_argument("world_path", help="Path to the world directory")
    bench.add_argument(
        "--agent", metavar="COMMAND",
        help="Program that plays (default: whoever is on the standard streams)",
    )
    bench.add_argument("--seed", type=int, default=0, help="Default: 0")
    bench.add_argument(
        "--max-commands", type=int, default=MAX_COMMANDS,
        help=f"Commands a game may take (default: {MAX_COMMANDS})",
    )
    bench.add_argument(
        "--undo", action="store_true",
        help="Let turns be taken back, so that dying is not the end",
    )
    bench.add_argument(
        "--words", action="store_true",
        help="Tell the verbs the world understands, as its help does",
    )
    bench.add_argument(
        "--watch", metavar="FLAG", action="append", default=[],
        help="A flag of the world to tell in the report (may be repeated)",
    )
    bench.add_argument(
        "--report", metavar="FILE", type=Path,
        help="Write the report here too, as JSON",
    )
    bench.add_argument(
        "--transcript", metavar="FILE", type=Path,
        help="Write every command and what was told after it, as JSON",
    )
    bench.add_argument(
        "--cache", metavar="FOLDER", type=Path,
        help="Keep episodes as read there, to start sooner next time",
    )
    bench.set_defaults(handler=cmd_bench)


def cmd_bench(args: argparse.Namespace) -> None:
    """Handle the bench subcommand."""
    try:
        arena = Arena(
            args.world_path,
            seed=args.seed,
            max_commands=args.max_commands,
            undo=args.undo,
            watch=args.watch,
            cache=args.cache,
        )
        if args.agent:
            report = play_with(arena, shlex.split(args.agent), words=args.words)
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            report = serve(arena, sys.stdin, sys.stdout, words=args.words)
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    for path, content in (
        (args.report, report),
        (args.transcript, arena.transcript),
    ):
        if path is not None:
            path.write_text(
                json.dumps(content, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
