"""World-building commands, used as an author would."""

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from fortress_engine.cli.main import main
from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader


@pytest.fixture
def cli(capsys):
    """Run a command; return its exit code, output and errors."""

    def run(*argv: object) -> tuple[int, str, str]:
        code = 0
        with patch("sys.argv", ["fortress-engine", *map(str, argv)]):
            try:
                main()
            except SystemExit as exit_info:
                code = exit_info.code
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return run


@pytest.fixture
def mundo(tmp_path, cli) -> Path:
    path = tmp_path / "mundo"
    assert cli("new", path) == (
        0, f"Created {path}. Try: fortress-engine run {path}\n", ""
    )
    return path


def files(path: Path) -> set[str]:
    return {str(p.relative_to(path)) for p in path.rglob("*") if p.is_file()}


def test_the_new_world_is_valid_and_can_be_won(mundo, cli):
    assert cli("validate", mundo)[0] == 0
    assert cli("audit-graph", mundo, "--strict")[0] == 0
    code, out, _ = cli("test", mundo, "--walkthrough", mundo / "walkthrough.txt")
    assert (code, out.splitlines()[-1]) == (0, "PASS")
    assert cli("solve", mundo)[0] == 0


def test_new_never_writes_over_something(tmp_path, cli):
    (tmp_path / "nota.txt").write_text("mía")
    assert cli("new", tmp_path) == (
        1, "", f"Error: cannot create {tmp_path}: File exists\n"
    )
    assert files(tmp_path) == {"nota.txt"}


def test_adding_pieces_until_they_can_be_played(mundo, cli):
    cueva = mundo / "inicio" / "entities" / "cueva.yaml"
    assert cli(
        "add", "entity", mundo, "cueva", "--type", "lugar", "--name", "la cueva",
        "--description", "Húmeda.",
    ) == (0, f"Added {cueva}\n", "")
    assert yaml.safe_load(cueva.read_text(encoding="utf-8")) == {
        "entity_id": "cueva", "type": "lugar", "name": "la cueva",
        "components": {"description": "Húmeda."}, "spatial_anchor": None,
    }
    for argv in (
        ["entity", mundo, "seta", "--type", "cosa", "--name", "Seta", "--in", "cueva"],
        ["passage", mundo, "grieta", "--from", "sala", "--to", "cueva", "--name", "grieta"],
        ["passage", mundo, "tobogan", "--from", "cueva", "--to", "sala",
         "--name", "tobogán", "--one-way", "--episode", "inicio"],
        ["action", mundo, "oler", "--verb", "usar", "--target", "seta",
         "--instrument", "llave", "--context", "protagonista", "--output", "Huele a tierra."],
        ["action", mundo, "nada", "--verb", "usar", "--output", "Nada."],
    ):
        assert cli("add", *argv)[0] == 0
    oler = EntityLoader(str(mundo)).load_hyper_edges("inicio")
    clique = next(e.clique for e in oler if e.hyper_edge_id == "oler")
    assert (clique.target, clique.instrument, clique.context) == (
        "seta", "llave", "protagonista"
    )
    texts: list[str] = []
    session = build_session(mundo, output=texts.append)
    for command in ("ir grieta", "ir tobogan", "usar"):
        session.orchestrator.execute_turn(command)
    assert texts[-3:] == ["Entras en la cueva.", "Entras en la sala.", "Nada."]


@pytest.mark.parametrize(
    ("argv", "error"),
    [
        (["entity", "llave", "--type", "cosa", "--name", "Otra"],
         "'llave' already exists in episode 'inicio'"),
        (["passage", "puerta", "--from", "sala", "--to", "jardin", "--name", "x"],
         "'puerta' already exists in episode 'inicio'"),
        (["action", "abrir_puerta", "--verb", "usar", "--output", "x"],
         "'abrir_puerta' already exists in episode 'inicio'"),
        (["entity", "seta", "--type", "cosa", "--name", "Seta", "--in", "luna"],
         "not added:\n  Episode 'inicio': entity 'seta' has dangling "
         "spatial_anchor 'luna'"),
        (["entity", "seta", "--type", "cosa", "--name", "Seta", "--episode", "fin"],
         "episode 'fin' not found"),
    ],
)
def test_what_would_break_the_world_is_not_added(mundo, cli, argv, error):
    before = files(mundo)
    piece, name, *options = argv
    assert cli("add", piece, mundo, name, *options) == (1, "", f"Error: {error}\n")
    assert files(mundo) == before


def test_problems_the_world_already_had_do_not_block(mundo, cli):
    (mundo / "inicio" / "cosas" / "rota.yaml").write_text(
        "{entity_id: rota, type: cosa, name: Rota, spatial_anchor: luna}"
    )
    assert cli("add", "entity", mundo, "seta", "--type", "cosa", "--name", "Seta")[0] == 0


def test_a_file_in_the_way_is_respected(mundo, cli):
    path = mundo / "inicio" / "entities" / "seta.yaml"
    path.parent.mkdir()
    path.write_text("{entity_id: hongo, type: cosa, name: Hongo}")
    assert cli("add", "entity", mundo, "seta", "--type", "cosa", "--name", "Seta") == (
        1, "", f"Error: cannot write {path}: File exists\n"
    )
    assert "hongo" in path.read_text()


@pytest.mark.parametrize("name", ["../fuera", "Seta", "a b", ""])
def test_ids_are_safe_file_names(mundo, cli, name):
    code, _, err = cli("add", "entity", mundo, name, "--type", "cosa", "--name", "x")
    assert code == 2
    assert f"'{name}' may only have a-z, 0-9, '_' and '-'" in err


def test_listing(mundo, cli):
    code, out, _ = cli("list", mundo)
    assert code == 0
    assert out.startswith(
        "Episode inicio: Inicio\n\n"
        "cosa (1)\n  llave: Llave (in sala)\n\n"
        "lugar (2)\n  sala: la sala\n  jardin: el jardín\n\n"
        "persona (1)\n  protagonista: Protagonista\n\n"
        "passages (2)\n  puerta: puerta (sala -> jardin)\n"
    )
    assert "  abrir_puerta: usar - Abrir la puerta con la llave\n" in out


def test_worlds_that_cannot_be_opened(tmp_path, mundo, cli):
    missing = tmp_path / "nada"
    assert cli("list", missing) == (
        1, "", f"Error: World path not found: {missing}\n"
    )
    (mundo / "episodes" / "inicio.yaml").unlink()
    assert cli("list", mundo) == (1, "", "Error: the world has no episodes\n")
