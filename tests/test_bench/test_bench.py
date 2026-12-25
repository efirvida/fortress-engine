"""A world played blind: what goes out, what comes in and what is measured."""

import io
import json
import sys
from pathlib import Path

import pytest

from fortress_engine.bench import MAX_COMMANDS, Arena, Observation, play_with, serve
from fortress_engine.cli.main import main
from fortress_engine.entities.loader import EntityLoader

WORLDS = Path(__file__).resolve().parents[2] / "worlds"
MINE = WORLDS / "la_mina"
OPENING = (
    "Tres cristales\nLa abuela quiere ver brillar otra vez los tres cristales "
    "de la mina. Habla con ella: te irá dando pistas.\n\nEntras en la cabaña."
)
LOOK = (
    "Una cabaña con olor a sopa. Un sendero lleva a la mina.\n"
    "Ves: Abuela, Cofre, Farol, Sendero."
)
FALL = (
    "No ves nada. Necesitas luz.\n\nAlgo cruje en la oscuridad.\n\n"
    "Das un paso en falso y ya no sabes volver. La abuela te encontrará por "
    "la mañana.\n\nFin del juego."
)
INTO_THE_DARK = ("ir sendero", "mirar", "tomar gancho", "examinar gancho", "mirar")


def walkthrough() -> list[str]:
    lines = (MINE / "walkthrough.txt").read_text(encoding="utf-8").splitlines()
    return [line for line in lines if not line.startswith("#")]


def report(**changed):
    return {
        "protocol": 1,
        "world_id": "la_mina",
        "world_fingerprint": EntityLoader(str(MINE)).fingerprint(),
        "seed": 0,
        "max_commands": MAX_COMMANDS,
        "undo": False,
        "ended": "playing",
        "won": False,
        "commands": 0,
        "turns": 0,
        "refused": 0,
        "hints": 0,
        "deaths": 0,
        "episodes_completed": 0,
        "episodes": 1,
        "places_visited": 1,
        "flags": {},
    } | changed


# -- From Python ------------------------------------------------------------


def test_nothing_is_played_before_it_starts():
    arena = Arena(MINE)
    for use in (lambda: arena.step("mirar"), arena.report, arena.stop, lambda: arena.manual):
        with pytest.raises(RuntimeError, match=r"^reset\(\) starts the game$"):
            use()


def test_it_tells_what_a_person_would_read_and_nothing_else():
    arena = Arena(MINE)
    assert arena.reset() == Observation(OPENING, 0, "mina", False, False)
    assert arena.step("mirar") == Observation(LOOK, 1, "mina", False, False)
    assert arena.manual == {"name": "La mina de la abuela", "language": "es"}
    assert arena.words == [
        "abrir", "apagar", "atar", "dejar", "encender", "examinar", "hablar",
        "ir", "llenar", "meter", "mirar", "tomar",
    ]
    assert arena.transcript == [
        {"command": "", "text": OPENING}, {"command": "mirar", "text": LOOK},
    ]
    assert arena.report() == report(commands=1, turns=1)


def test_a_world_without_vocabulary_has_no_words(tmp_path):
    from tests.test_entities.test_loader import _minimal_world

    assert Arena(_minimal_world(tmp_path)).words == []


def test_the_walkthrough_wins_and_the_report_says_what_it_took():
    arena = Arena(MINE, watch=["perdido", "no_such_flag"])
    arena.reset()
    for command in walkthrough():
        last = arena.step(command)
    assert (last.done, last.won, last.commands) == (True, True, 22)
    assert arena.report() == report(
        ended="won", won=True, commands=22, turns=22, episodes_completed=1,
        places_visited=4, flags={"perdido": False, "no_such_flag": False},
    )
    # Nothing else happens once it is over.
    assert arena.step("mirar") == Observation("", 22, "mina", True, True)
    assert arena.report()["commands"] == 22


def test_what_is_refused_and_the_hints_asked_are_counted():
    arena = Arena(MINE)
    arena.reset()
    told = [arena.step(c).text for c in ("pista", "xyzzy", "deshacer")]
    assert told == [
        "La abuela sabe más de lo que cuenta.",
        "No conozco la palabra «xyzzy».",
        "No conozco la palabra «deshacer».",
    ]
    assert arena.report() == report(commands=3, turns=2, refused=2, hints=1)


def test_dying_is_the_end_unless_turns_can_be_taken_back():
    arena = Arena(MINE)
    arena.reset()
    for command in INTO_THE_DARK:
        last = arena.step(command)
    assert last == Observation(FALL, 5, "mina", True, False)
    assert arena.report() == report(
        ended="lost", commands=5, turns=5, deaths=1, places_visited=2
    )

    forgiving = Arena(MINE, undo=True)
    forgiving.reset()
    for command in INTO_THE_DARK:
        last = forgiving.step(command)
    assert last == Observation(
        FALL + "\n\n(Escribe DESHACER para volver atrás.)", 5, "mina", False, False
    )
    assert forgiving.step("deshacer").text == "Deshecho: «mirar»."
    assert forgiving.report() == report(
        undo=True, commands=6, turns=5, deaths=1, places_visited=2
    )


def test_leaving_giving_up_and_running_out_are_told_apart():
    left = Arena(MINE)
    left.reset()
    assert left.step("terminar") == Observation("Fin del juego.", 1, "mina", True, False)
    assert left.report() == report(ended="quit", commands=1, turns=1)

    gave_up = Arena(MINE)
    gave_up.reset()
    gave_up.stop()
    assert gave_up.report() == report(ended="stopped")
    left.stop()
    assert left.report()["ended"] == "quit"  # it was over already

    short = Arena(MINE, max_commands=2)
    short.reset()
    assert [short.step("mirar").done for _ in range(3)] == [False, True, True]
    assert short.report() == report(
        ended="out_of_commands", max_commands=2, commands=2, turns=2
    )


def test_starting_again_forgets_the_game_before_and_luck_repeats():
    arena = Arena(MINE, seed=5)
    arena.reset()
    for command in INTO_THE_DARK:
        arena.step(command)
    first = arena.transcript
    assert arena.reset() == Observation(OPENING, 0, "mina", False, False)
    assert arena.report() == report(seed=5)
    for command in INTO_THE_DARK:
        arena.step(command)
    assert arena.transcript == first


def test_the_cache_changes_nothing_of_the_game(tmp_path):
    plain, kept = Arena(MINE), Arena(MINE, cache=tmp_path)
    assert kept.reset() == plain.reset()
    assert [path.suffix for path in tmp_path.iterdir()] == [".episode"]


# -- Lines of JSON ----------------------------------------------------------


def lines_of(out: io.StringIO) -> list[dict]:
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_lines_go_out_and_commands_come_in():
    out = io.StringIO()
    commands = ["mirar\n", '{"command": "xyzzy"}\n', "{not json\n", '{"order": 1}\n']
    told = serve(Arena(MINE), commands, out, words=True)
    start, *observations, last = lines_of(out)
    assert start == {
        "type": "start", "protocol": 1, "name": "La mina de la abuela",
        "language": "es", "words": Arena(MINE).words,
        "max_commands": MAX_COMMANDS, "text": OPENING,
    }
    assert observations == [
        {"type": "observation", "text": LOOK, "commands": 1, "episode": "mina",
         "done": False, "won": False},
        {"type": "observation", "text": "No conozco la palabra «xyzzy».",
         "commands": 2, "episode": "mina", "done": False, "won": False},
        {"type": "observation", "text": "No conozco la palabra «{not».",
         "commands": 3, "episode": "mina", "done": False, "won": False},
        {"type": "observation", "text": "No conozco la palabra «{\"order\":».",
         "commands": 4, "episode": "mina", "done": False, "won": False},
    ]
    # Whoever stops writing has given up.
    assert told == report(ended="stopped", commands=4, turns=4, refused=3)
    assert last == {"type": "report", **told}


def test_the_words_are_told_only_if_asked():
    out = io.StringIO()
    serve(Arena(MINE), [], out)
    assert "words" not in lines_of(out)[0]


def test_no_line_is_read_after_the_end():
    def commands():
        yield from walkthrough()
        raise AssertionError("a command was asked for after winning")

    out = io.StringIO()
    told = serve(Arena(MINE), commands(), out)
    assert told["ended"] == "won"
    assert [line["type"] for line in lines_of(out)] == (
        ["start"] + ["observation"] * 22 + ["report"]
    )


def test_a_game_with_no_commands_to_give_is_over_at_once():
    out = io.StringIO()

    def commands():
        raise AssertionError("a command was asked for")
        yield

    told = serve(Arena(MINE, max_commands=0), commands(), out)
    assert told == report(ended="out_of_commands", max_commands=0)
    assert [line["type"] for line in lines_of(out)] == ["start", "report"]


# -- A program that plays ---------------------------------------------------

PLAYER = """
import json, sys
script = {script!r}
for line, command in zip(sys.stdin, script):
    assert json.loads(line)["type"] in ("start", "observation")
    print(command, flush=True)
"""


def player(tmp_path, script) -> list[str]:
    program = tmp_path / "player.py"
    program.write_text(PLAYER.format(script=list(script)), encoding="utf-8")
    return [sys.executable, str(program)]


def test_a_program_plays_to_the_end(tmp_path):
    assert play_with(Arena(MINE), player(tmp_path, walkthrough())) == report(
        ended="won", won=True, commands=22, turns=22, episodes_completed=1,
        places_visited=4,
    )


def test_a_program_that_stops_has_given_up(tmp_path):
    assert play_with(Arena(MINE), player(tmp_path, ["mirar"])) == report(
        ended="stopped", commands=1, turns=1
    )


def test_a_program_that_leaves_without_reading_has_given_up():
    gone = [sys.executable, "-c", "import sys; sys.stdin.close()"]
    told = play_with(Arena(MINE), gone)
    assert (told["ended"], told["commands"]) == ("stopped", 0)


# -- The command line -------------------------------------------------------


def run(monkeypatch, capsys, *arguments, typed=""):
    monkeypatch.setattr(sys, "argv", ["fortress-engine", "bench", *arguments])
    monkeypatch.setattr(sys, "stdin", io.StringIO(typed))
    main()
    return capsys.readouterr().out


def test_the_command_speaks_on_its_own_streams(monkeypatch, capsys, tmp_path):
    kept, told = tmp_path / "report.json", tmp_path / "told.json"
    out = run(
        monkeypatch, capsys, str(MINE), "--seed", "3", "--max-commands", "9",
        "--undo", "--words", "--watch", "perdido", "--report", str(kept),
        "--transcript", str(told), "--cache", str(tmp_path / "cache"),
        typed="mirar\n",
    )
    start, observation, last = [json.loads(line) for line in out.splitlines()]
    assert (start["type"], start["max_commands"], len(start["words"])) == ("start", 9, 12)
    assert observation["text"] == LOOK
    expected = report(
        seed=3, max_commands=9, undo=True, ended="stopped", commands=1, turns=1,
        flags={"perdido": False},
    )
    assert last == {"type": "report", **expected}
    assert json.loads(kept.read_text(encoding="utf-8")) == expected
    assert json.loads(told.read_text(encoding="utf-8")) == [
        {"command": "", "text": OPENING}, {"command": "mirar", "text": LOOK},
    ]
    assert len(list((tmp_path / "cache").iterdir())) == 1


def test_the_command_runs_a_program_and_prints_only_the_report(
    monkeypatch, capsys, tmp_path
):
    program = " ".join(player(tmp_path, ["mirar", "terminar"]))
    out = run(monkeypatch, capsys, str(MINE), "--agent", program)
    assert json.loads(out) == report(ended="quit", commands=2, turns=2)


def test_the_command_says_why_a_world_cannot_be_played(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(sys, "argv", ["fortress-engine", "bench", str(tmp_path / "none")])
    with pytest.raises(SystemExit) as stopped:
        main()
    assert stopped.value.code == 1
    assert capsys.readouterr().err == (
        f"Error: World path not found: {tmp_path / 'none'}\n"
    )
