"""Tests for run command — Phase 3 of epic-4-cli.

These tests define the contract for the run subcommand.
They MUST fail before the implementation exists (RED phase).
"""

import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from fortress_engine.cli.main import main, _build_engine


_WORLD_PATH = Path(__file__).resolve().parent.parent.parent / "worlds" / "_test_minimal"


def _output_of(world, saves, capsys):
    """Return what running *world* prints when nothing is typed."""
    order = ["fortress-engine", "run", str(world), "--saves", str(saves / "saves.db")]
    with pytest.raises(SystemExit), patch("sys.argv", order):
        with patch("builtins.input", side_effect=EOFError):
            main()
    return capsys.readouterr().out


class TestRunCommand:
    """run subcommand contract tests."""

    def test_run_eof_exits_0(self, capsys):
        """EOF on input must exit 0."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=EOFError):
                    main()
        assert exc_info.value.code == 0

    def test_run_ctrl_c_exits_0_with_farewell(self, capsys):
        """Ctrl+C must print farewell and exit 0."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=KeyboardInterrupt):
                    main()
        assert exc_info.value.code == 0
        assert capsys.readouterr().out.endswith("\n\n¡Adiós!\n")

    def test_run_processes_commands(self, capsys):
        """Non-empty lines must be processed by execute_turn."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=["ir norte", EOFError]):
                    main()
        assert exc_info.value.code == 0

    def test_run_skips_empty_lines(self, capsys):
        """Empty lines must be skipped without calling execute_turn."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=["", "  ", EOFError]):
                    main()
        assert exc_info.value.code == 0

    def _play(self, saves, lines, *options):
        argv = ["fortress-engine", "run", str(_WORLD_PATH), "--saves", str(saves), *options]
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", argv):
                with patch("builtins.input", side_effect=[*lines, EOFError]):
                    main()
        return exc_info.value.code

    def test_a_game_continues_in_another_session(self, tmp_path, capsys):
        """--load goes on where the game was saved, without the introduction."""
        saves = tmp_path / "saves" / "games.db"
        assert self._play(saves, ["guardar 2"]) == 0
        first = capsys.readouterr().out
        assert first.endswith("Partida guardada en la ranura 2.\n")

        assert self._play(saves, [], "--load", "2") == 0
        continued = capsys.readouterr().out
        assert continued.startswith("Partida cargada de la ranura 2.\n")

    def test_loading_an_empty_slot_ends_the_session(self, tmp_path, capsys):
        saves = tmp_path / "games.db"
        assert self._play(saves, [], "--load", "3") == 1
        assert capsys.readouterr().out == "No hay partida guardada en la ranura 3.\n"

    def test_playing_without_saving_leaves_no_file(self, tmp_path):
        saves = tmp_path / "saves" / "games.db"
        assert self._play(saves, ["mirar"]) == 0
        assert not saves.parent.exists()

    @pytest.mark.parametrize(
        "written, shown", [("credits: |\n  By Ana.\n", "By Ana.\n\n"), ("", "")]
    )
    def test_run_begins_with_the_credits(self, written, shown, tmp_path, capsys):
        """Whose the game is goes before its first text, if the world says it."""
        world = tmp_path / "world"
        shutil.copytree(_WORLD_PATH, world)
        with (world / "world.yaml").open("a", encoding="utf-8") as config:
            config.write("\n" + written)
        plain = _output_of(_WORLD_PATH, tmp_path, capsys)
        assert _output_of(world, tmp_path, capsys) == shown + plain

    def test_run_quit_command_exits_0(self, capsys):
        """'quit' command must exit 0."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=["quit", EOFError]):
                    main()
        assert exc_info.value.code == 0

    def test_run_narrator_output_printed(self, capsys):
        """Narrator output from execute_turn must be printed to stdout."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=["ir norte", EOFError]):
                    main()
        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        # Narrator should produce some output for movement
        assert captured.out.strip() != ""

    @pytest.mark.parametrize("ending", ["game_over", "game_completed"])
    def test_run_stops_when_the_engine_ends_the_game(self, ending):
        """The loop must not read another line after the game ended (T7)."""
        from fortress_engine.events.event_types import EngineEvent

        bundle = _build_engine(str(_WORLD_PATH))

        def end_game(_line):
            bundle.event_bus.emit(EngineEvent.create(ending, 0, {}))

        with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]), \
             patch("builtins.input", side_effect=["ir norte", "ir norte"]) as read, \
             patch.object(bundle.orchestrator, "execute_turn", side_effect=end_game), \
             patch("fortress_engine.cli.main._build_engine", return_value=bundle), \
             pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 0
        assert read.call_count == 1

    def test_run_build_engine_error_exits_1(self, capsys):
        """Build engine error must exit 1."""
        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", "/nonexistent/path"]):
                main()
        assert exc_info.value.code == 1

    def test_run_execute_turn_system_exit_propagates(self, capsys):
        """SystemExit from execute_turn must propagate through cmd_run."""
        bundle = _build_engine(str(_WORLD_PATH))

        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=["ir norte"]):
                    with patch.object(
                        bundle.orchestrator,
                        "execute_turn",
                        side_effect=SystemExit(42),
                    ):
                        with patch("fortress_engine.cli.main._build_engine", return_value=bundle):
                            main()
        assert exc_info.value.code == 42

    def test_run_generic_exception_exits_1(self, capsys):
        """Generic exception during input loop must exit 1."""
        bundle = _build_engine(str(_WORLD_PATH))

        with pytest.raises(SystemExit) as exc_info:
            with patch("sys.argv", ["fortress-engine", "run", str(_WORLD_PATH)]):
                with patch("builtins.input", side_effect=["ir norte"]):
                    with patch.object(
                        bundle.orchestrator,
                        "execute_turn",
                        side_effect=RuntimeError("Turn error"),
                    ):
                        with patch("fortress_engine.cli.main._build_engine", return_value=bundle):
                            main()
        assert exc_info.value.code == 1
        captured = capsys.readouterr()
        assert "error" in captured.err.lower()
