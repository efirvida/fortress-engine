"""CLI entry point for fortress-engine.

Provides the `fortress-engine` console script with four subcommands:
run, validate, test, and audit-graph. Bridges the engine core to the
terminal.
"""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fortress_engine import bench
from fortress_engine.cli import editor
from fortress_engine.engine.session import GameSession, build_session
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.persistence import SQLiteWorldStateRepository
from fortress_engine.events.event_types import (
    EPISODE_COMPLETED,
    GAME_COMPLETED,
    GAME_OVER,
    EngineEvent,
)


# ---------------------------------------------------------------------------
# Engine builder
# ---------------------------------------------------------------------------


def _build_engine(
    world_path: str,
    parser_name: str | None = None,
    narrator_name: str | None = None,
    episode_id: str | None = None,
    output: Callable[[str], None] | None = None,
    saves: Path | None = None,
    seed: int = 0,
    show_credits: bool = False,
) -> GameSession:
    """Validate the world and build its session.

    With *show_credits*, prints whose the game is before its first text.

    Raises SystemExit(1) on world/config/plugin/episode errors.
    """
    path = Path(world_path)
    if not (path / "world.yaml").is_file():
        print(f"Error: world.yaml not found at {path / 'world.yaml'}", file=sys.stderr)
        raise SystemExit(1)

    try:
        loader = EntityLoader(str(path))
        problems = loader.validate_world()
        if problems:
            for problem in problems:
                print(f"World validation error: {problem}", file=sys.stderr)
            raise SystemExit(1)
        whose = loader.load_world_config()["credits"] if show_credits else ""
        if whose:
            print(f"{whose.strip()}\n")
        return build_session(
            path,
            episode_id,
            parser_name=parser_name,
            narrator_name=narrator_name,
            output=output,
            repository=SQLiteWorldStateRepository(saves) if saves else None,
            seed=seed,
        )
    except Exception as e:
        print(f"Error building engine: {e}", file=sys.stderr)
        raise SystemExit(1) from e


# ---------------------------------------------------------------------------
# CLI main
# ---------------------------------------------------------------------------


def main() -> None:
    """Entry point for the fortress-engine console script."""
    parser = argparse.ArgumentParser(
        prog="fortress-engine",
        description="Fortress Engine — Interactive Fiction Engine",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # run subcommand
    run_parser = subparsers.add_parser("run", help="Run an interactive session")
    run_parser.add_argument("world_path", help="Path to the world directory")
    run_parser.add_argument(
        "--load", metavar="SLOT", type=int, choices=(1, 2, 3),
        help="Continue the game saved in SLOT (1-3)",
    )
    run_parser.add_argument(
        "--saves", metavar="FILE", default="saves/games.db",
        help="Where games are saved (default: saves/games.db)",
    )
    run_parser.add_argument(
        "--seed", type=int, default=None,
        help="Repeat the luck of a game (default: a new one each time)",
    )
    run_parser.add_argument("--parser", default=None, help="Parser plugin (default: the world's)")
    run_parser.add_argument("--narrator", default=None, help="Narrator plugin (default: the world's)")

    # validate subcommand
    validate_parser = subparsers.add_parser("validate", help="Validate world integrity")
    validate_parser.add_argument("world_path", help="Path to the world directory")
    validate_parser.add_argument("--verbose", action="store_true", help="Verbose output")

    # test subcommand
    test_parser = subparsers.add_parser("test", help="Run walkthrough test")
    test_parser.add_argument("world_path", help="Path to the world directory")
    test_parser.add_argument(
        "--walkthrough", required=True, help="Path to walkthrough file"
    )
    test_parser.add_argument("--episode", default=None, help="Episode to test (default: first)")
    test_parser.add_argument("--parser", default=None, help="Parser plugin (default: the world's)")
    test_parser.add_argument("--narrator", default=None, help="Narrator plugin (default: the world's)")

    # audit-graph subcommand
    audit_parser = subparsers.add_parser(
        "audit-graph", help="Audit macro graph integrity"
    )
    audit_parser.add_argument("world_path", help="Path to the world directory")
    audit_parser.add_argument(
        "--episode", default=None, help="Episode to audit (default: first loaded)"
    )
    audit_parser.add_argument(
        "--json", action="store_true", help="Emit deterministic JSON report"
    )
    audit_parser.add_argument(
        "--include-info", action="store_true", help="Include INFO findings"
    )
    audit_parser.add_argument(
        "--strict", action="store_true", help="Fail on WARN findings too"
    )

    # solve subcommand
    solve_parser = subparsers.add_parser(
        "solve", help="Verify episode completability by playing it"
    )
    solve_parser.add_argument("world_path", help="Path to the world directory")
    solve_parser.add_argument(
        "--episode", default=None,
        help="Episode to solve (default: first loaded)",
    )
    solve_parser.add_argument(
        "--answers", default=None,
        help="Path to curated answers YAML override",
    )
    solve_parser.add_argument(
        "--json", action="store_true",
        help="Emit deterministic JSON verdict",
    )
    solve_parser.add_argument(
        "--max-turns", type=int, default=10_000,
        help="Maximum turn budget (default: 10000)",
    )

    editor.add_parsers(subparsers)
    bench.add_parsers(subparsers)

    args = parser.parse_args()

    if args.command is None:
        parser.print_help(sys.stderr)
        raise SystemExit(2)

    # Dispatch to subcommand handlers
    if args.command == "run":
        cmd_run(args)
    elif args.command == "validate":
        cmd_validate(args)
    elif args.command == "test":
        cmd_test(args)
    elif args.command == "audit-graph":
        cmd_audit_graph(args)
    elif args.command == "solve":
        cmd_solve(args)
    elif "handler" in args:
        args.handler(args)
    else:  # pragma: no cover — argparse ensures only known subcommands reach here
        parser.print_help(sys.stderr)
        raise SystemExit(2)


# ---------------------------------------------------------------------------
# Subcommand handlers (stubs — implemented in Phase 3/4)
# ---------------------------------------------------------------------------


def cmd_run(args: argparse.Namespace) -> None:
    """Handle the run subcommand.

    Builds the engine, then asks for commands until EOF, Ctrl+C, quit or
    the end of the game.
    """
    # A continued game must not begin with the introduction of a new one.
    muted = args.load is not None

    def show(text: str) -> None:
        if not muted:
            print(text)

    bundle = _build_engine(
        args.world_path,
        parser_name=args.parser,
        narrator_name=args.narrator,
        output=show,
        saves=Path(args.saves),
        seed=secrets.randbits(32) if args.seed is None else args.seed,
        show_credits=True,
    )
    if args.load is not None:
        muted = False
        if not bundle.orchestrator.load_game(str(args.load)):
            raise SystemExit(1)

    # The session ends when the engine says so (tdd.md §4.1, rule T7).
    ending_events: list[EngineEvent] = []
    for event_type in (GAME_OVER, GAME_COMPLETED):
        bundle.event_bus.subscribe(event_type, ending_events.append)

    # Input loop
    orchestrator = bundle.orchestrator
    prompt: str = bundle.world_config["prompt"]
    try:
        while not ending_events:
            try:
                line = input(prompt)
            except EOFError:
                break
            except KeyboardInterrupt:
                print()
                orchestrator.tell("farewell")
                break

            # Skip empty lines
            if not line.strip():
                continue

            # Words to leave, unless the world has its own
            if line.strip().lower() in ("quit", "exit") and not (
                orchestrator.names_command("quit")
            ):
                break

            # Execute turn
            orchestrator.execute_turn(line)

            # A death can be undone; leaving and winning end the session.
            if (
                ending_events
                and ending_events[-1].payload.get("reason") == "player_death"
                and orchestrator.can_undo
            ):
                ending_events.clear()
                orchestrator.offer_undo()
    except SystemExit:
        raise
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        raise SystemExit(1) from e

    raise SystemExit(0)


def cmd_validate(args: argparse.Namespace) -> None:
    """Handle the validate subcommand.

    Validates world integrity and prints results.
    """
    path = Path(args.world_path)

    # Check if world.yaml exists
    if not (path / "world.yaml").is_file():
        print(f"Error: world.yaml not found at {path / 'world.yaml'}", file=sys.stderr)
        raise SystemExit(1)

    try:
        loader = EntityLoader(str(path))
        problems = loader.validate_world()

        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            raise SystemExit(1)

        print("World validation passed.")
        raise SystemExit(0)

    except SystemExit:
        raise
    except Exception as e:
        print(f"Error validating world: {e}", file=sys.stderr)
        raise SystemExit(1) from e


def cmd_test(args: argparse.Namespace) -> None:
    """Handle the test subcommand.

    Plays a walkthrough file (one command per line, ``#`` comments).  PASS
    means the goal of the selected episode was reached.
    """
    walkthrough_path = Path(args.walkthrough)
    try:
        lines = walkthrough_path.read_text(encoding="utf-8").splitlines()
    except OSError as e:
        print(f"Error reading walkthrough: {e}", file=sys.stderr)
        raise SystemExit(1) from e

    bundle = _build_engine(
        args.world_path,
        parser_name=args.parser,
        narrator_name=args.narrator,
        episode_id=args.episode,
        output=print,
    )
    episode_id = bundle.state.current_episode_id
    completed: list[str] = []
    bundle.event_bus.subscribe(
        EPISODE_COMPLETED,
        lambda event: completed.append(event.payload["episode_id"]),
    )

    for line in lines:
        command = line.strip()
        if command and not command.startswith("#"):
            print(f"> {command}")
            bundle.orchestrator.execute_turn(command)

    passed = episode_id in completed
    print("PASS" if passed else "FAIL")
    raise SystemExit(0 if passed else 1)


def cmd_audit_graph(args: argparse.Namespace) -> None:
    """Handle the audit-graph subcommand.

    Runs the static graph audit for the selected episode (first loaded by
    default) and prints a grouped human report or deterministic JSON.

    Exit codes: 0 = no ERROR findings (nor WARN with ``--strict``), 1 = some,
    2 = usage / missing or malformed world / unknown episode.
    """
    from fortress_engine.autoplay.graph_audit import GraphAudit

    path = Path(args.world_path)

    # Check if world.yaml exists
    if not (path / "world.yaml").is_file():
        print(f"Error: world.yaml not found at {path / 'world.yaml'}", file=sys.stderr)
        raise SystemExit(2)

    try:
        loader = EntityLoader(str(path))
        # Validate world.yaml structure so malformed worlds exit 2.
        loader.load_world_config()
        episodes = loader.load_episodes()
        if not episodes:
            print("Error: no episodes found", file=sys.stderr)
            raise SystemExit(2)

        if args.episode is None:
            episode = episodes[0]
        else:
            matches = [ep for ep in episodes if ep.id == args.episode]
            if not matches:
                print(f"Error: Episode '{args.episode}' not found", file=sys.stderr)
                raise SystemExit(2)
            episode = matches[0]

        report = GraphAudit(loader, episode).run()
    except SystemExit:
        raise
    except Exception as e:
        print(f"Error auditing world: {e}", file=sys.stderr)
        raise SystemExit(2) from e

    findings = [
        f for f in report.findings if args.include_info or f.severity != "INFO"
    ]

    if args.json:
        payload = report.to_dict()
        payload["findings"] = [f.to_dict() for f in findings]
        print(json.dumps(payload, sort_keys=True))
    else:
        _print_audit_human(findings)

    failing = {"ERROR", "WARN"} if args.strict else {"ERROR"}
    raise SystemExit(1 if any(f.severity in failing for f in findings) else 0)


def cmd_solve(args: argparse.Namespace) -> None:
    """Handle the solve subcommand.

    Runs the static graph audit and the solver for the selected episode.
    Exit codes: 0 = completable, 1 = not completable (diagnosis),
    2 = usage / missing or malformed world / unknown episode.
    """
    from fortress_engine.autoplay.solver import AnswerBook, Solver

    path = Path(args.world_path)

    if not (path / "world.yaml").is_file():
        print(f"Error: world.yaml not found at {path / 'world.yaml'}", file=sys.stderr)
        raise SystemExit(2)

    try:
        loader = EntityLoader(str(path))
        loader.load_world_config()
        episodes = loader.load_episodes()
        if not episodes:
            print("Error: no episodes found", file=sys.stderr)
            raise SystemExit(2)

        if args.episode is None:
            episode = episodes[0]
        else:
            matches = [ep for ep in episodes if ep.id == args.episode]
            if not matches:
                print(
                    f"Error: Episode '{args.episode}' not found",
                    file=sys.stderr,
                )
                raise SystemExit(2)
            episode = matches[0]

        kb = AnswerBook(
            episode_id=episode.id,
            world_path=str(path),
            answers_path=args.answers,
        )

        solver = Solver(loader, episode)
        verdict = solver.solve(max_turns=args.max_turns)
    except SystemExit:
        raise
    except Exception as e:
        print(f"Error solving world: {e}", file=sys.stderr)
        raise SystemExit(2) from e

    if args.json:
        print(json.dumps(verdict.to_dict(), sort_keys=True))
    else:
        _print_solve_human(verdict)

    raise SystemExit(0 if verdict.completable else 1)


def _print_solve_human(verdict) -> None:
    """Print human-readable solve result: verdict line, walkthrough, diagnosis."""
    if verdict.completable:
        print(f"Verdict: SOLVABLE ({verdict.total_turns} turns)")
    elif verdict.exhausted or verdict.static_errors:
        print(f"Verdict: NOT SOLVABLE ({verdict.total_turns} turns)")
    else:
        print(
            f"Verdict: NOT SOLVED ({verdict.total_turns} turns; "
            "there was more to try)"
        )

    if verdict.static_errors:
        print("\nStatic Errors:")
        for finding in verdict.static_errors:
            print(f"  [{finding.category}] {finding.location} — {finding.message}")

    if verdict.walkthrough:
        print("\nWalkthrough:")
        for i, cmd in enumerate(verdict.walkthrough, 1):
            print(f"  {i:>2}. {cmd}")

    if verdict.stuck_rooms:
        print(f"\nStuck Rooms: {', '.join(verdict.stuck_rooms)}")

    if verdict.unsatisfiable_gates:
        print("\nUnsatisfiable Gates:")
        for gate in verdict.unsatisfiable_gates:
            print(
                f"  {gate.passage} | {gate.predicate}: {gate.required} "
                f"— {gate.reason}"
            )


def _print_audit_human(findings: list[Any]) -> None:
    """Print findings grouped by severity (INFO omitted when filtered)."""
    groups: dict[str, list[Any]] = {"ERROR": [], "WARN": [], "INFO": []}
    for finding in findings:
        groups[finding.severity].append(finding)

    printed_any = False
    for severity in ("ERROR", "WARN", "INFO"):
        items = groups[severity]
        if not items:
            continue
        printed_any = True
        print(f"{severity} ({len(items)})")
        for finding in items:
            print(f"  [{finding.category}] {finding.location} — {finding.message}")

    if not printed_any:
        print("No findings.")
