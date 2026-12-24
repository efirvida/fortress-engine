"""Our Fortaleza against the original Turbo Pascal game, piece by piece."""

from collections import Counter

import pytest

from fortress_engine.entities.loader import EntityLoader
from tests.original.source import (
    LWEIGHT, OPEN_DOOR, SOURCE, endings, load, screen,
)

WORLD = SOURCE.parents[1] / "worlds" / "fortaleza"
PARTS = (1, 2)
ORPHAN_TALISMAN = "nada"  # FORT1: the wasteland tunnel nobody can cross


class Part:
    """One part of the game, seen from both sides."""

    def __init__(self, number: int):
        loader = EntityLoader(str(WORLD))
        episode_id = f"episode-0{number}"
        self.rooms = load(number)
        self.entities = {e.entity_id: e for e in loader.load_entities(episode_id)}
        self.passages = loader.load_macro_edges(episode_id)
        self.actions = loader.load_hyper_edges(episode_id)
        self.episode = {e.id: e for e in loader.load_episodes()}[episode_id]
        self.room_ids = self._walk_both_maps()

    def _walk_both_maps(self) -> dict[int, str]:
        """Pair rooms by crossing same-named passages from the start.

        The labyrinth corridors share name and text: only the way there
        tells them apart.
        """
        exits = {
            (p.from_anchor, p.passage_name): p.to_anchor for p in self.passages
        }
        paired = {1: self.episode.start_anchor}
        pending = [1]
        while pending:
            number = pending.pop()
            for link in self.links(number):
                target = exits[paired[number], link.name]
                if link.to not in paired:
                    paired[link.to] = target
                    pending.append(link.to)
                assert paired[link.to] == target, (number, link.name)
        # Rooms no passage leads to (FORT2 never connected number 30).
        for room in self.rooms.values():
            if room.number not in paired:
                (paired[room.number],) = [
                    e.entity_id
                    for e in self.entities.values()
                    if e.components.get("description") == room.desc
                ]
        return paired

    def room(self, number: int) -> str:
        return self.room_ids[number]

    def things(self):
        """Yield ``(room number, thing, wrapper)``, hidden things included."""
        for room in self.rooms.values():
            for thing in room.things:
                wrapper = None
                while thing is not None:
                    yield room.number, thing, wrapper
                    wrapper = thing
                    thing = thing.args.get("hidden")

    def links(self, room_number: int):
        for thing in self.rooms[room_number].things:
            while thing is not None:
                if thing.is_link:
                    yield thing
                thing = thing.args.get("hidden")

    def entity(self, number: int, thing, wrapper):
        """Return our entity for an original thing."""
        anchor = None if wrapper is not None else self.room(number)
        (found,) = [
            e
            for e in self.entities.values()
            if e.name == thing.name
            and e.components["description"] == thing.desc
            and e.spatial_anchor == anchor
        ]
        return found

    def named(self, entity_id: str) -> str:
        return self.entities[entity_id].name

    def action(self, verb: str, **clique):
        (found,) = [
            a
            for a in self.actions
            if a.clique.verb == verb
            and all(getattr(a.clique, k) == v for k, v in clique.items())
        ]
        return found


_CACHE: dict[int, Part] = {}


@pytest.fixture(params=PARTS)
def part(request) -> Part:
    return _CACHE.setdefault(request.param, Part(request.param))


def _same_words(ours: str, original: str) -> bool:
    """Original names are matched word by word, ignoring case and accents."""
    from fortress_engine.engine.graph import _passage_words

    return set(_passage_words(original)) <= set(_passage_words(ours))


def test_source_is_read_completely():
    first, second = load(1), load(2)
    assert (len(first), len(second)) == (50, 55)
    kinds = Counter(t.kind for r in first.values() for t in r.things)
    assert kinds == {
        "OpenLink": 64, "Thing": 49, "Linking": 44, "Troll": 13, "Guard": 8,
        "Hidden": 6, "DangerLink": 6, "RiddleLink": 4, "DangerLink2": 1,
    }
    raw = (SOURCE / "FORT2.PAS").read_bytes().lower()
    start = raw.index(b"procedure setdata")
    body = raw[start : raw.index(b"procedure successsound;", start)]
    nested = sum(
        1 for r in second.values() for t in r.things
        if t.kind == "Hidden" and t.hidden is not None
    )
    assert body.count(b"new(") == sum(len(r.things) for r in second.values()) + nested


def test_every_room_exists_once(part):
    ours = {e.entity_id: e for e in part.entities.values() if e.type == "room"}
    assert sorted(part.room_ids.values()) == sorted(ours)
    for room in part.rooms.values():
        copy = ours[part.room(room.number)]
        assert (copy.name, copy.components["description"]) == (room.name, room.desc)


def test_every_passage_is_the_original_one(part):
    expected = 0
    for number, thing, wrapper in part.things():
        if not thing.is_link:
            continue
        expected += 1
        (ours,) = [
            p for p in part.passages
            if p.from_anchor == part.room(number) and p.passage_name == thing.name
        ]
        assert ours.to_anchor == part.room(thing.to)
        assert ours.direction == "unidirectional"
        assert ours.passage_description == thing.desc
        assert ours.crossing_text == thing.text
        assert (ours.revealed_by is None) == (wrapper is None)

        key = thing.args.get("key") or thing.args.get("answer")
        locked = key not in (None, "", OPEN_DOOR)
        assert ours.requires_text == (key if locked else None)
        assert ours.open is (thing.kind == "OpenLink" or key == OPEN_DOOR)
        assert ours.question == thing.args.get("riddle")

        talisman = thing.args.get("talisman")
        if thing.kind == "DangerLink" and talisman == ORPHAN_TALISMAN:
            assert ours.requires_flag == "nunca"
        elif thing.kind == "DangerLink":
            assert _same_words(part.named(ours.requires_item), talisman)
        else:
            assert ours.requires_item is None
        if thing.kind == "DangerLink2":
            assert _same_words(part.named(ours.forbids_item), talisman)
        else:
            assert ours.forbids_item is None
        assert (ours.death_message is not None) == thing.kind.startswith("Danger")
    assert len(part.passages) == expected


def test_every_thing_is_the_original_one(part):
    seen = set()
    for number, thing, wrapper in part.things():
        if thing.is_link:
            continue
        ours = part.entity(number, thing, wrapper)
        seen.add(ours.entity_id)
        if thing.kind == "Thing":
            assert ours.components["weight"] == thing.weight
            assert ours.components.get("portable", True) is (
                thing.weight <= LWEIGHT
            )
        else:
            assert ours.components["portable"] is False
    extra = {
        e.name for e in part.entities.values()
        if e.type != "room" and e.entity_id not in seen
    }
    # Created by Fort.Goal when the sorcerer's daughter dies.
    assert extra == (set() if part.episode.id == "episode-01" else {"Cáliz"})


def test_every_creature_wants_and_says_the_same(part):
    for number, thing, wrapper in part.things():
        if thing.kind != "Troll":
            continue
        ours = part.entity(number, thing, wrapper)
        assert ours.components["speech"] == thing.unhappy
        gifts = [
            a for a in part.actions
            if a.clique.verb == "dar" and a.clique.context == ours.entity_id
        ]
        right, wrong = sorted(gifts, key=lambda a: -a.priority)
        assert part.named(right.clique.target).lower() == thing.likes.lower()
        assert wrong.clique.target == "*"
        happy = part.action("preguntar", target=ours.entity_id)
        assert happy.output == thing.happy
        flag = {"type": "FLAG", "flag": happy.clique.flag}
        assert {**flag, "value": True} in right.operators
        assert {**flag, "value": False} in wrong.operators


def test_every_guard_dies_only_by_its_weapon(part):
    for number, thing, wrapper in part.things():
        if thing.kind not in ("Guard", "Daugther"):
            continue
        ours = part.entity(number, thing, wrapper)
        assert ours.components["guard"] is True
        deaths = [
            a for a in part.actions
            if a.clique.verb == "matar"
            and a.clique.target == ours.entity_id
            and {"type": "TRANSFER", "entity": ours.entity_id, "to_container": None}
            in a.operators
        ]
        assert len(deaths) == 1
        assert _same_words(part.named(deaths[0].clique.instrument), thing.weapon)
        assert deaths[0].clique.instrument_any is True
        assert deaths[0].output.startswith(thing.confession)


def test_every_hidden_thing_needs_its_tool(part):
    for number, thing, wrapper in part.things():
        if thing.kind != "Hidden":
            continue
        ours = part.entity(number, thing, wrapper)
        assert ours.components["breakable"] is True
        ways = [
            a for a in part.actions
            if a.clique.verb == "romper" and a.clique.target == ours.entity_id
        ]
        if thing.hidden is None:  # breaker "NADA": nothing breaks it
            assert ways == []
            continue
        tools = {a.clique.instrument for a in ways}
        if thing.breaker == "":  # breaks with anything, or bare hands
            assert tools == {"@none", None}
        else:
            (tool,) = tools
            assert _same_words(part.named(tool), thing.breaker)
        for way in ways:
            if thing.hidden.is_link:
                (passage,) = [
                    p for p in part.passages
                    if p.from_anchor == part.room(number)
                    and p.passage_name == thing.hidden.name
                ]
                reveal = {"type": "FLAG", "flag": passage.revealed_by, "value": True}
            else:
                hidden = part.entity(number, thing.hidden, thing)
                reveal = {
                    "type": "TELEPORT",
                    "entity": hidden.entity_id,
                    "to_anchor": part.room(number),
                }
            assert reveal in way.operators


def test_goals_are_the_original_ones():
    """``Fort.Goal`` of each part (TCollection counts rooms from zero)."""
    one, two = Part(1), Part(2)

    def goal(part):
        return {
            (c.type, part.named(c.params["entity"]), c.params.get("room"))
            for c in part.episode.goal.conditions
        }

    assert goal(one) == {
        ("entity_dead", name, None)
        for name in (
            "Centro del cerebro", "Centro del corazón", "Centro del estomago",
            "Centro de los pulmones", "Troll",
        )
    }
    assert goal(two) == {
        ("entity_in_room", name, two.room(index + 1))
        for name, index in {
            "Rosa diamante": 30, "Bote": 11, "Antorcha": 0,
            "Cinta de Moebius": 42, "Escudo de Aquiles": 39, "Espejo": 3,
            "Péndulo": 2,
        }.items()
    } | {
        ("entity_dead", "Hija del Hechicero", None),
        ("entity_dead", "Monstruo", None),
    }


def test_everything_is_listed_where_it_was(part):
    for room in part.rooms.values():
        for index, thing in enumerate(room.things):
            wrapper = None
            while thing is not None:
                if thing.is_link:
                    (ours,) = [
                        p.position for p in part.passages
                        if p.from_anchor == part.room(room.number)
                        and p.passage_name == thing.name
                    ]
                else:
                    ours = part.entity(
                        room.number, thing, wrapper
                    ).components["position"]
                assert ours == index
                wrapper, thing = thing, thing.args.get("hidden")


def test_the_screens_are_the_original_ones(part):
    """What the program showed before and after playing, line by line."""
    number = int(part.episode.id[-1])
    assert part.episode.description == screen(f"INSTR{number}", "Inst")
    assert part.episode.goal.output == "\n".join(endings(number)).rstrip("\n")
    (advice,) = part.episode.hints
    assert (advice.texts, advice.when) == ([screen("ADVIC", "Advc")], [])
