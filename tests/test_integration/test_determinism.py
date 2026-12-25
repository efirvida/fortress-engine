"""Rule T13 (tdd.md §4.1) and ``text_fidelity`` (§4.14)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from fortress_engine.engine import session as session_module
from fortress_engine.engine.session import build_session
from fortress_engine.entities.loader import EntityLoader
from fortress_engine.plugins.narrator_interface import (
    MinimalNarrator,
    NarratorInterface,
)
from fortress_engine.plugins.template_narrator import TemplateNarrator
from tests.test_integration.test_roles_and_passages import world  # noqa: F401

WORLDS = Path(__file__).resolve().parents[2] / "worlds"

PLAY = """
import json, sys
from pathlib import Path
from fortress_engine.engine.session import build_session
world, script = map(Path, sys.argv[1:])
session = build_session(world)
session.event_bus.subscribe("*", lambda e: print(
    e.type, e.turn_number, json.dumps(e.payload, default=repr)))
for line in script.read_text(encoding="utf-8").splitlines():
    if line and not line.startswith("#"):
        session.orchestrator.execute_turn(line)
print(json.dumps(session.state.to_dict()))
"""


@pytest.mark.parametrize(
    ("name", "script"),
    [("el_faro", "walkthrough.txt"), ("la_mina", "walkthrough.txt")],
)
def test_the_same_commands_give_the_same_events(name, script):
    """Python orders sets differently in each run; the game must not."""
    runs = [
        subprocess.run(
            [sys.executable, "-c", PLAY, WORLDS / name, WORLDS / name / script],
            env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONIOENCODING": "utf-8"},
            capture_output=True, encoding="utf-8", check=True,
        ).stdout.splitlines()
        for seed in ("1", "2")
    ]
    assert len(runs[0]) > 50
    assert runs[0] == runs[1]


class Decorator(NarratorInterface):
    """A narrator that says nothing about keeping the texts."""

    @property
    def language(self) -> str:
        return self._language

    def initialize(self, event_bus) -> None:
        pass

    def handle_event(self, event, view):
        return None


def test_who_is_faithful():
    assert TemplateNarrator().faithful is True
    assert MinimalNarrator().faithful is True
    assert Decorator().faithful is False


@pytest.mark.parametrize(
    ("asked", "named"), [(None, "template"), ("ia", "ia")]
)
def test_a_strict_world_keeps_its_texts(monkeypatch, world, asked, named):  # noqa: F811
    monkeypatch.setattr(
        session_module, "create_narrator", lambda *args: Decorator()
    )
    world.write("world.yaml", {
        "world_id": "m", "name": "M", "protagonists": ["ana"], "text_fidelity": "strict"})
    with pytest.raises(ValueError) as error:
        build_session(world.path, narrator_name=asked)
    assert str(error.value) == (
        f"narrator '{named}' rewrites the texts and the world does not "
        "allow it (text_fidelity: strict)"
    )
    assert build_session(WORLDS / "el_faro").narrator.faithful is False


def test_the_setting(world):  # noqa: F811
    config = {"world_id": "m", "name": "M", "protagonists": ["ana"]}
    loader = EntityLoader(str(world.path))
    assert loader.load_world_config()["text_fidelity"] == "decorated"
    world.write("world.yaml", {**config, "text_fidelity": "strict"})
    assert world.play("mirar") != []
    world.write("world.yaml", {**config, "text_fidelity": "casi"})
    with pytest.raises(ValueError, match="text_fidelity"):
        loader.load_world_config()


@pytest.mark.parametrize("told", [True, False])
def test_a_narrator_hears_only_what_it_narrates(
    monkeypatch, world, told  # noqa: F811
):
    heard = []

    class Listener(Decorator):
        def handle_event(self, event, view):
            heard.append((event.type, view.place.entity_id))
            return event.type

        if not told:
            def narrates(self, event_type):
                return event_type == "turn_ended"

    monkeypatch.setattr(
        session_module, "create_narrator", lambda *args: Listener()
    )
    printed = []
    session = build_session(world.path, output=printed.append)
    heard.clear()
    printed.clear()
    session.orchestrator.execute_turn("mirar")
    assert printed == [kind for kind, _ in heard]
    if told:
        assert {"turn_started", "turn_ended"} < set(printed)
    else:
        assert heard == [("turn_ended", "casa")]


def test_what_each_narrator_narrates():
    kinds = ("action_output", "flag_set", "turn_ended")
    assert [TemplateNarrator().narrates(k) for k in kinds] == [True, False, False]
    assert [Decorator().narrates(k) for k in kinds] == [True, True, True]
