"""EntityLoader — recursive YAML loading with Pydantic validation, producing
runtime dataclasses.

Follows world-loading spec and tdd.md §4.12.
Entity-agnostic: no entity type constants, no closed type sets.
Pydantic is used ONLY at load time — runtime objects are plain dataclasses.
"""

from __future__ import annotations

import gc
import hashlib
import pickle
import re
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache
from importlib import metadata
from dataclasses import dataclass, field as dc_field, replace as dc_replace
from pathlib import Path
from typing import Annotated, Any, Literal, cast

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from fortress_engine.entities.components import ALIASES
from fortress_engine.entities.entity import (
    CarryOver,
    Entity,
    Episode,
    GoalCondition,
    GoalConditions,
    Hint,
)
from fortress_engine.engine.graph import (
    Clique,
    HyperEdge,
    MacroEdge,
)

# Regex to extract episode directory component from a path.
# Episode directories that hold graph edges instead of entities.
_EDGE_DIRS: frozenset[str] = frozenset({"macros", "actions"})

_EPISODE_DIR_RE = re.compile(r"episode-(\d+)")


# ---------------------------------------------------------------------------
# Pydantic load-time models
# ---------------------------------------------------------------------------


# Action libraries that come with the engine: data, never required.
_STDLIB_DIR = Path(__file__).resolve().parents[1] / "stdlib"


class CarryOverYAML(BaseModel):
    """Pydantic model for carry_over rules in episode YAML."""
    inventory: list[str] = []
    flags: list[str] = []


class GoalConditionYAML(BaseModel):
    """Pydantic model for a single goal condition."""
    type: str
    params: dict[str, Any] = {}


class GoalConditionsYAML(BaseModel):
    """Pydantic model for the goal conditions block."""
    conditions: list[dict[str, Any]] = []
    output: str = ""
    side_effects: list[dict[str, Any]] = []


class HintYAML(BaseModel):
    """Pydantic model for an episode's hint (tdd.md §3.8)."""
    model_config = ConfigDict(extra="forbid")

    texts: list[str] = Field(min_length=1)
    when: list[dict[str, Any]] = []


class EpisodeYAML(BaseModel):
    """Pydantic model for episode YAML files (episodes/*.yaml)."""
    id: str
    name: str
    order: int
    description: str | None = None
    requires: list[str] = []
    start_anchor: str
    goal: GoalConditionsYAML
    carry_over: CarryOverYAML
    hints: list[HintYAML] = []
    full_progress: int | None = Field(default=None, ge=1)


class PluginConfigYAML(BaseModel):
    """Pydantic model for plugin configuration in world.yaml.

    The YAML model uses ``plugin`` as the field name (per approved spec).
    The runtime ``PluginConfig`` (factory.py) uses ``name`` — the
    conversion between them happens in the factory/bootstrap layer.
    """
    model_config = ConfigDict(extra="forbid")

    plugin: str
    options: dict[str, Any] = {}


class WorldYAML(BaseModel):
    """Pydantic model for world.yaml.

    ``protagonists`` lists the ids of the player-controlled entities, defined
    in ``shared/``; the first one starts active.  ``defeat_flag`` names the
    flag that means the game is lost (tdd.md §4.1, rule T4).  ``undo_levels``
    is how many turns the player can undo, 0 for none (rule T12).
    ``prompt`` is what asks for each command.  ``credits`` says whose the
    game is; whoever shows the world shows it before the first text.
    ``text_fidelity: strict`` refuses narrators that rewrite the texts
    (§4.14).  ``imports``
    lists action libraries to add to every episode (tdd.md §3.2).
    """
    world_id: str
    name: str
    language: str = "es"
    protagonists: list[str] = []
    defeat_flag: str = "player_dead"
    undo_levels: int = Field(default=10, ge=0)
    prompt: str = "> "
    credits: str = ""
    text_fidelity: Literal["strict", "decorated"] = "decorated"
    imports: list[str] = []
    parser: str | PluginConfigYAML = PluginConfigYAML(plugin="classic")  # type: ignore[assignment]
    narrator: str | PluginConfigYAML = PluginConfigYAML(plugin="template")  # type: ignore[assignment]

    @field_validator("parser", "narrator", mode="before")
    @classmethod
    def _coerce_string_to_plugin_config(cls, v: Any) -> Any:
        """Coerce a bare string value to ``PluginConfigYAML(plugin=v)``.

        Passes through dicts (for normal Pydantic validation of the
        PluginConfigYAML model) and PluginConfigYAML instances unchanged.
        """
        if isinstance(v, str):
            return PluginConfigYAML(plugin=v)
        if isinstance(v, dict):
            return v
        if isinstance(v, PluginConfigYAML):
            return v
        raise ValueError(
            f"Plugin config must be a string or a mapping, got {type(v).__name__}"
        )


class EntityYAML(BaseModel):
    """Pydantic model for entity YAML files (rooms, items, npcs, shared)."""
    entity_id: str
    type: str
    name: str
    components: dict[str, Any] = {}

    @field_validator("components")
    @classmethod
    def _aliases_are_a_list(cls, components: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(components.get(ALIASES, []), list):
            raise ValueError(f"'{ALIASES}' must be a list of names")
        return components

    spatial_anchor: str | None = None


class CliqueYAML(BaseModel):
    """Pydantic model for the clique block inside a hyper edge YAML."""
    model_config = ConfigDict(extra="forbid")

    subject: str | None = None
    verb: str = ""
    target: str | None = None
    instrument: str | None = None
    context: str | None = None
    instrument_not: str | None = None
    instrument_any: bool = False
    flag: str | None = None
    flag_not: str | None = None
    component: dict[str, Any] | None = None
    location: str | None = None
    carries: str | None = None


class HyperEdgeYAML(BaseModel):
    """Pydantic model for hyper edge YAML files."""
    model_config = ConfigDict(extra="forbid")

    hyper_edge_id: str
    name: str
    priority: int = 0
    clique: CliqueYAML
    operators: list[dict[str, Any]] = []
    output: str | None = None
    when: list[dict[str, Any]] = []
    time_passes: bool | Annotated[int, Field(ge=1)] = True
    refusal: str | None = None
    asks: str | None = None


class MacroEdgeYAML(BaseModel):
    """Pydantic model for macro edge YAML files.

    Gates are generic predicates — there is no connection-type field.  A
    world YAML that still writes a legacy connection-type/password/answer
    field FAILS loudly at load time (``extra="forbid"``) instead of
    silently dropping it.
    """
    model_config = ConfigDict(extra="forbid")

    macro_edge_id: str
    from_anchor: str
    to_anchor: str
    direction: str
    passage_name: str
    passage_description: str = ""
    question: str | None = None
    requires_text: str | None = None
    requires_item: str | None = None
    forbids_item: str | None = None
    requires_flag: str | None = None
    forbids_flag: str | None = None
    death_message: str | None = None
    refusal: str | None = None
    open: bool = True
    crossing_text: str | None = None
    revealed_by: str | None = None
    when: list[dict[str, Any]] = []
    position: int | None = None


class VocabularyYAML(BaseModel):
    """Pydantic model for ``shared/vocabulary.yaml``.

    Defines per-world vocabulary: verb synonyms, stopwords, routing
    prepositions, speech markers, speech verbs, narrator messages,
    movement verbs, and system command surfaces.  ``opening_verbs`` open a
    passage without crossing it; ``all_words`` mean "everything";
    ``carried_first_verbs`` look for their object in the inventory before
    looking around.

    How names are understood (tdd.md §4.15): ``name_choice`` settles which of
    several fitting names is meant, ``scopes`` says where each verb (or the
    roles ``@instrument`` and ``@context``) looks and in what order,
    ``speaking_verbs``, ``instrument_verbs`` and ``recipient_verbs`` are the
    only ones that take spoken text, an instrument or a recipient when given
    (for the rest those words are part of the name), and
    ``strip_speech`` drops the stopwords from it.  ``directions`` maps the
    name of a passage to the other words for it: any of them alone is moving
    that way, with the first of ``movement_verbs``.

    Several orders at once: ``order_separators`` part them,
    ``repeat_words`` alone give the last one again, and ``pronouns`` stand
    for the last thing a command was about.  ``conjunctions`` join several
    things for the same verb, and ``except_words`` leave some out of all.

    Orders to others: a name before one of ``address_marks``, or between one
    of ``address_verbs`` and a mark or one of its own words, is who has to do
    the rest.

    With ``loose_orders`` the first word that means something is the order:
    the ``stopwords`` before it do not count, nor does what follows a system
    command.
    """
    model_config = ConfigDict(extra="forbid")

    language: str | None = None
    verbs: dict[str, list[str]]
    stopwords: list[str]
    prepositions: dict[str, list[str]]
    speech_markers: list[str]
    speech_verbs: list[str]
    messages: dict[str, str] = {}
    movement_verbs: list[str] = []
    system_commands: dict[str, list[str]] = {}
    opening_verbs: list[str] = []
    all_words: list[str] = []
    carried_first_verbs: list[str] = []
    name_choice: Literal["best", "first"] = "best"
    scopes: dict[str, list[Literal["around", "carried"]]] = {}
    speaking_verbs: list[str] = []
    instrument_verbs: list[str] = []
    recipient_verbs: list[str] = []
    strip_speech: bool = False
    directions: dict[str, list[str]] = {}
    order_separators: list[str] = []
    repeat_words: list[str] = []
    pronouns: list[str] = []
    conjunctions: list[str] = []
    except_words: list[str] = []
    address_marks: list[str] = []
    address_verbs: dict[str, list[str]] = {}
    loose_orders: bool = False

    @model_validator(mode="after")
    def _address_verbs_exist(self) -> VocabularyYAML:
        unknown = set(self.address_verbs) - set(self.verbs)
        if unknown:
            raise ValueError(f"unknown address verbs: {sorted(unknown)}")
        return self

    @model_validator(mode="after")
    def _pronouns_are_heard(self) -> VocabularyYAML:
        lost = set(self.pronouns) & set(self.stopwords)
        if lost:
            raise ValueError(f"pronouns that are stopwords: {sorted(lost)}")
        return self

    @model_validator(mode="after")
    def _directions_can_be_taken(self) -> VocabularyYAML:
        if self.directions and not self.movement_verbs:
            raise ValueError("directions need a movement verb")
        return self

    @model_validator(mode="after")
    def _scopes_name_verbs(self) -> VocabularyYAML:
        unknown = set(self.scopes) - set(self.verbs) - {
            "@instrument", "@context"
        }
        if unknown:
            raise ValueError(f"scopes of unknown verbs: {sorted(unknown)}")
        return self


# ---------------------------------------------------------------------------
# Runtime dataclasses (no Pydantic)
# ---------------------------------------------------------------------------


@dataclass
class Vocabulary:
    """Runtime vocabulary — plain dataclass, never Pydantic.

    Mirrors all sections of ``VocabularyYAML`` with the same semantics
    but no validation overhead at runtime.
    """

    language: str | None
    verbs: dict[str, list[str]]
    stopwords: list[str]
    prepositions: dict[str, list[str]]
    speech_markers: list[str]
    speech_verbs: list[str]
    messages: dict[str, str]
    movement_verbs: list[str]
    system_commands: dict[str, list[str]]
    opening_verbs: list[str] = dc_field(default_factory=list)
    all_words: list[str] = dc_field(default_factory=list)
    carried_first_verbs: list[str] = dc_field(default_factory=list)
    name_choice: str = "best"
    scopes: dict[str, list[str]] = dc_field(default_factory=dict)
    speaking_verbs: list[str] = dc_field(default_factory=list)
    instrument_verbs: list[str] = dc_field(default_factory=list)
    recipient_verbs: list[str] = dc_field(default_factory=list)
    strip_speech: bool = False
    directions: dict[str, list[str]] = dc_field(default_factory=dict)
    order_separators: list[str] = dc_field(default_factory=list)
    repeat_words: list[str] = dc_field(default_factory=list)
    pronouns: list[str] = dc_field(default_factory=list)
    conjunctions: list[str] = dc_field(default_factory=list)
    except_words: list[str] = dc_field(default_factory=list)
    address_marks: list[str] = dc_field(default_factory=list)
    address_verbs: dict[str, list[str]] = dc_field(default_factory=dict)
    loose_orders: bool = False


# ---------------------------------------------------------------------------
# Conversion helpers — Pydantic model → dataclass
# ---------------------------------------------------------------------------


def _carry_over_from_model(m: CarryOverYAML) -> CarryOver:
    return CarryOver(inventory=list(m.inventory), flags=list(m.flags))


def _goal_condition_from_dict(d: dict[str, Any]) -> GoalCondition:
    """Convert a conditions dict entry to a GoalCondition dataclass.

    Supports both flat format (params inline: ``{type, entity, room}``)
    and nested format (``{type, params: {...}}``).
    """
    if "params" in d and isinstance(d["params"], dict):
        return GoalCondition(type=d.get("type", ""), params=dict(d["params"]))
    return GoalCondition(
        type=d.get("type", ""),
        params={k: v for k, v in d.items() if k != "type"},
    )


def _goal_item_from_dict(item: dict[str, Any]) -> GoalCondition | dict[str, Any]:
    """Convert a condition, recursing into ``and`` / ``or`` nodes."""
    if "and" in item or "or" in item:
        return {
            key: [_goal_item_from_dict(child) for child in children]
            for key, children in item.items()
            if key in ("and", "or")
        }
    return _goal_condition_from_dict(item)


def _goal_conditions_from_model(m: GoalConditionsYAML) -> GoalConditions:
    """Convert GoalConditionsYAML → GoalConditions dataclass.

    Each entry is an atomic condition or an ``and`` / ``or`` node.
    """
    converted = [_goal_item_from_dict(item) for item in m.conditions]
    return GoalConditions(
        conditions=converted,
        output=m.output,
        side_effects=list(m.side_effects),
    )


def _episode_from_model(m: EpisodeYAML) -> Episode:
    return Episode(
        id=m.id,
        name=m.name,
        order=m.order,
        description=m.description,
        requires=list(m.requires),
        start_anchor=m.start_anchor,
        goal=_goal_conditions_from_model(m.goal),
        carry_over=_carry_over_from_model(m.carry_over),
        hints=[
            Hint(list(h.texts), [_goal_item_from_dict(item) for item in h.when])
            for h in m.hints
        ],
        full_progress=m.full_progress,
    )


def _entity_from_model(m: EntityYAML) -> Entity:
    return Entity(
        entity_id=m.entity_id,
        type=m.type,
        name=m.name,
        components=dict(m.components),
        spatial_anchor=m.spatial_anchor,
    )


def _clique_from_model(m: CliqueYAML) -> Clique:
    return Clique(
        subject=m.subject,
        verb=m.verb,
        target=m.target,
        context=m.context,
        instrument=m.instrument,
        instrument_not=m.instrument_not,
        instrument_any=m.instrument_any,
        flag=m.flag,
        flag_not=m.flag_not,
        component=dict(m.component) if m.component is not None else None,
        location=m.location,
        carries=m.carries,
    )


def _hyper_edge_from_model(m: HyperEdgeYAML) -> HyperEdge:
    return HyperEdge(
        hyper_edge_id=m.hyper_edge_id,
        name=m.name,
        priority=m.priority,
        clique=_clique_from_model(m.clique),
        operators=list(m.operators),
        output=m.output,
        when=[_goal_item_from_dict(item) for item in m.when],
        time_passes=m.time_passes,
        refusal=m.refusal,
        asks=m.asks,
    )


def _macro_edge_from_model(m: MacroEdgeYAML) -> MacroEdge:
    return MacroEdge(
        macro_edge_id=m.macro_edge_id,
        from_anchor=m.from_anchor,
        to_anchor=m.to_anchor,
        direction=m.direction,
        passage_name=m.passage_name,
        passage_description=m.passage_description,
        question=m.question,
        requires_text=m.requires_text,
        requires_item=m.requires_item,
        forbids_item=m.forbids_item,
        requires_flag=m.requires_flag,
        forbids_flag=m.forbids_flag,
        death_message=m.death_message,
        refusal=m.refusal,
        open=m.open,
        crossing_text=m.crossing_text,
        revealed_by=m.revealed_by,
        when=[_goal_item_from_dict(item) for item in m.when],
        position=m.position,
    )


# ---------------------------------------------------------------------------
# YAML helpers
# ---------------------------------------------------------------------------


# The C loader reads the same several times faster; not every install has it.
_YAML_LOADER: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def _load_yaml(path: Path) -> Any:
    """Load and parse a single YAML file."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.load(f, Loader=_YAML_LOADER)
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in {path}: {exc}") from exc


#: What an episode is made of once read.
_EPISODE_DATA = {"entities", "macro_edges", "hyper_edges"}


@cache
def _engine_reads() -> str:
    """Tell one way of reading a world from another: the code that does it."""
    try:
        version = metadata.version("fortress-engine")
    except metadata.PackageNotFoundError:
        version = ""
    digest = hashlib.sha256(version.encode())
    package = Path(__file__).resolve().parent.parent
    for path in sorted((*package.glob("entities/*.py"), package / "engine" / "graph.py")):
        try:
            digest.update(path.read_bytes())
        except OSError:  # packed where sources are not files: the version says it
            digest.update(path.name.encode())
    return digest.hexdigest()


@contextmanager
def _nothing_to_collect() -> Iterator[None]:
    """Keep the garbage collector from walking what is being read.

    Reading only makes objects that stay: with thousands of rules, looking for
    garbage among them again and again takes longer than reading them.
    """
    was_on = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if was_on:
            gc.enable()


def _glob_yaml(directory: Path) -> list[Path]:
    """Return all .yaml / .yml files in *directory* (non-recursive)."""
    result = sorted(directory.glob("*.yaml"))
    result.extend(sorted(directory.glob("*.yml")))
    return result


def _glob_yaml_recursive(directory: Path) -> list[Path]:
    """Return all .yaml / .yml files under *directory* (recursive)."""
    result = sorted(directory.rglob("*.yaml"))
    result.extend(sorted(directory.rglob("*.yml")))
    return result


def _validate_pydantic(model_cls, data: Any, path: Path, label: str) -> Any:
    """Validate *data* with *model_cls* and return the model instance.

    Raises ValueError with a descriptive message on validation failure.
    """
    try:
        if isinstance(data, list):
            return [model_cls(**item) for item in data]
        return model_cls(**data)
    except ValidationError as exc:
        raise ValueError(
            f"Invalid {label} in {path}: {exc}"
        ) from exc


# ---------------------------------------------------------------------------
# EntityLoader
# ---------------------------------------------------------------------------


class EntityLoader:
    """Load a multi-file YAML world into runtime dataclasses.

    Pydantic is used exclusively at load time for structural validation.
    Runtime objects are plain ``@dataclass`` instances.
    """

    def __init__(
        self, world_path: str, cache: str | Path | None = None
    ) -> None:
        """Read the world at *world_path*.

        *cache* is a folder where each episode is kept as read, so that the
        next time it is not read again: a large world starts in a moment.
        It must be a folder nobody else writes in, since what is kept there
        is trusted.  Without it nothing is written anywhere.
        """
        self._world_path = Path(world_path).resolve()
        if not self._world_path.is_dir():
            raise FileNotFoundError(
                f"World path not found: {self._world_path}"
            )
        self._cache = None if cache is None else Path(cache)

    # -------------------------------------------------------------------
    # World config
    # -------------------------------------------------------------------

    def fingerprint(self) -> str:
        """Hash every YAML file the world is made of, imports included.

        Tells one version of the world from another.  What else its folder may
        have (the look an interface gives it, tests) is not the world.
        """
        digest = hashlib.sha256()
        parts = {"world.yaml", "episodes", "shared"}
        parts |= {self._episode_dir(e.id).name for e in self.load_episodes()}
        own = [
            path for path in self._world_path.rglob("*.yaml")
            if path.relative_to(self._world_path).parts[0] in parts
        ]
        for root, files in (
            (self._world_path, own),
            *((root, root.rglob("*.yaml")) for root in self.imported_dirs()),
        ):
            for path in sorted(files):
                name = path.relative_to(root).as_posix()
                content = path.read_bytes()
                digest.update(f"{name}\0{len(content)}\0".encode())
                digest.update(content)
        return digest.hexdigest()

    def imported_dirs(self) -> list[Path]:
        """Return the folders ``world.yaml`` imports actions from.

        ``std/<name>`` is a library that comes with the engine; anything else
        is a path relative to the world.
        """
        result: list[Path] = []
        for name in self.load_world_config()["imports"]:
            library = name.removeprefix("std/")
            directory = (
                self._world_path / name
                if library == name
                else _STDLIB_DIR / library
            ).resolve()
            if not directory.is_dir():
                raise FileNotFoundError(
                    f"world.yaml imports '{name}', which does not exist"
                )
            result.append(directory)
        return result

    def load_world_config(self) -> dict[str, Any]:
        """Load and validate ``world.yaml``, returning a plain dict."""
        path = self._world_path / "world.yaml"
        if not path.is_file():
            raise FileNotFoundError(f"world.yaml not found at {path}")

        raw = _load_yaml(path)
        model = _validate_pydantic(WorldYAML, raw, path, "world config")
        return cast(WorldYAML, model).model_dump()

    # -------------------------------------------------------------------
    # Vocabulary
    # -------------------------------------------------------------------

    def load_vocabulary(self, world_path: Path | None = None) -> Vocabulary | None:
        """Load per-world vocabulary from ``<world>/shared/vocabulary.yaml``.

        When *world_path* is given, that directory is used instead of
        the loader's configured world path.

        Returns ``None`` when the vocabulary file is absent (allowing
        the parser's default-vocabulary cascade).  Raises ``ValueError``
        when the file exists but is malformed or fails validation.

        Vocabulary precedence (per design, §3): constructor override >
        world file > DEFAULT constant.  This loader only handles the
        world-file tier; controller/bootstrap maps the cascade.
        """
        target = (world_path or self._world_path) / "shared" / "vocabulary.yaml"
        if not target.is_file():
            return None

        raw = _load_yaml(target)
        model = _validate_pydantic(
            VocabularyYAML, raw, target, "vocabulary"
        )
        v = cast(VocabularyYAML, model)
        return Vocabulary(
            language=v.language,
            verbs={k: list(w) for k, w in v.verbs.items()},
            stopwords=list(v.stopwords),
            prepositions={k: list(w) for k, w in v.prepositions.items()},
            speech_markers=list(v.speech_markers),
            speech_verbs=list(v.speech_verbs),
            messages=dict(v.messages),
            movement_verbs=list(v.movement_verbs),
            system_commands={k: list(w) for k, w in v.system_commands.items()},
            opening_verbs=list(v.opening_verbs),
            all_words=list(v.all_words),
            carried_first_verbs=list(v.carried_first_verbs),
            name_choice=v.name_choice,
            scopes={k: list(w) for k, w in v.scopes.items()},
            speaking_verbs=list(v.speaking_verbs),
            instrument_verbs=list(v.instrument_verbs),
            recipient_verbs=list(v.recipient_verbs),
            strip_speech=v.strip_speech,
            directions={k: list(w) for k, w in v.directions.items()},
            order_separators=list(v.order_separators),
            repeat_words=list(v.repeat_words),
            pronouns=list(v.pronouns),
            conjunctions=list(v.conjunctions),
            except_words=list(v.except_words),
            address_marks=list(v.address_marks),
            address_verbs={k: list(w) for k, w in v.address_verbs.items()},
            loose_orders=v.loose_orders,
        )

    # -------------------------------------------------------------------
    # Episodes
    # -------------------------------------------------------------------

    def load_episodes(self) -> list[Episode]:
        """Load all episodes from ``episodes/*.yaml``, sorted by order."""
        episodes_dir = self._world_path / "episodes"
        if not episodes_dir.is_dir():
            return []

        result: list[Episode] = []
        for path in _glob_yaml(episodes_dir):
            # ``answers.yaml`` is the solver's curated knowledge base (per-
            # episode mapping), not an episode.  The exemption is filename-
            # exact so any other stray episode file is still validated.
            if path.name == "answers.yaml":
                continue
            raw = _load_yaml(path)
            model = _validate_pydantic(EpisodeYAML, raw, path, "episode")
            result.append(_episode_from_model(cast(EpisodeYAML, model)))
        return sorted(result, key=lambda episode: episode.order)

    # -------------------------------------------------------------------
    # Shared entities
    # -------------------------------------------------------------------

    def load_shared_entities(self) -> list[Entity]:
        """Load entities from ``shared/`` (player, vocabulary, etc.).

        Skips ``vocabulary.yaml`` — it's loaded separately by
        :meth:`load_vocabulary` and would fail Pydantic validation as an
        entity.
        """
        shared_dir = self._world_path / "shared"
        if not shared_dir.is_dir():
            return []
        result: list[Entity] = []
        for path in _glob_yaml(shared_dir):
            if path.name == "vocabulary.yaml":
                continue
            raw = _load_yaml(path)
            models = _validate_pydantic(EntityYAML, raw, path, "entity")
            if isinstance(models, list):
                result.extend(_entity_from_model(m) for m in models)
            else:
                result.append(_entity_from_model(models))
        return result

    # -------------------------------------------------------------------
    # Rooms / items / NPCs
    # -------------------------------------------------------------------

    def load_entities(self, episode_id: str) -> list[Entity]:
        """Load every entity of the episode.

        Any directory other than ``macros/`` and ``actions/`` holds entities:
        its name is a convention of the world, not of the engine.
        """
        episode_dir = self._episode_dir(episode_id)
        if not episode_dir.is_dir():
            return []
        result: list[Entity] = []
        for directory in sorted(episode_dir.iterdir()):
            if directory.is_dir() and directory.name not in _EDGE_DIRS:
                result.extend(self._load_entities_from_dir(directory))
        return result

    def load_rooms(self, episode_id: str) -> list[Entity]:
        """Load room entities from ``episode-XX/rooms/*.yaml``."""
        return self._load_entities_from_episode_subdir(episode_id, "rooms")

    def load_items(self, episode_id: str) -> list[Entity]:
        """Load item entities from ``episode-XX/items/*.yaml``."""
        return self._load_entities_from_episode_subdir(episode_id, "items")

    def load_npcs(self, episode_id: str) -> list[Entity]:
        """Load NPC entities from ``episode-XX/npcs/*.yaml``."""
        return self._load_entities_from_episode_subdir(episode_id, "npcs")

    # -------------------------------------------------------------------
    # Graph
    # -------------------------------------------------------------------

    def load_macro_edges(self, episode_id: str) -> list[MacroEdge]:
        """Load MacroEdges from ``episode-XX/macros/*.yaml``.

        Edges declared ``direction == "bidirectional"`` are expanded into a
        reverse copy (swapped anchors, generated ID, copied predicates,
        outcomes, and ``open`` state) so the macro graph is traversable in
        both directions — completing the semantics specified in
        ``docs/tdd.md:198`` and ``docs/gdd.md:261``.  A reverse edge that
        already exists (same passage in the opposite direction) is NOT
        duplicated.  ``unidirectional`` edges stay single-sided.
        """
        macro_dir = self._episode_dir(episode_id) / "macros"

        result: list[MacroEdge] = []
        for path in _glob_yaml(macro_dir):
            raw = _load_yaml(path)
            models = _validate_pydantic(MacroEdgeYAML, raw, path, "macro edge")
            if isinstance(models, list):
                result.extend(
                    _macro_edge_from_model(m) for m in models
                )
            else:
                result.append(_macro_edge_from_model(models))

        return self._expand_bidirectional(result)

    @staticmethod
    def _expand_bidirectional(edges: list[MacroEdge]) -> list[MacroEdge]:
        """Return declared edges plus reverse copies for bidirectional ones.

        A reverse copy swaps ``from_anchor``/``to_anchor``, keeps the same
        ``passage_name`` and predicate/outcome fields, copies the mutable
        ``open`` value, and uses ``<id>_reverse`` as its ID.  If an edge in
        the opposite direction with the same passage name already exists in
        *edges*, no reverse copy is created.
        """
        expanded: list[MacroEdge] = list(edges)
        existing: set[tuple[str, str, str]] = {
            (e.from_anchor, e.to_anchor, e.passage_name) for e in edges
        }
        for edge in edges:
            if edge.direction != "bidirectional":
                continue
            reverse_key = (edge.to_anchor, edge.from_anchor, edge.passage_name)
            if reverse_key in existing:
                # A reverse declaration already exists — do not duplicate.
                continue
            reverse = dc_replace(
                edge,
                macro_edge_id=f"{edge.macro_edge_id}_reverse",
                from_anchor=edge.to_anchor,
                to_anchor=edge.from_anchor,
            )
            expanded.append(reverse)
            existing.add(reverse_key)
        return expanded

    @_nothing_to_collect()
    def load_hyper_edges(self, episode_id: str) -> list[HyperEdge]:
        """Load the actions of an episode, then the ones the world imports.

        An imported action whose id is already taken is left out: that is how
        a world, or an earlier import, replaces it.
        """
        result = self._load_actions(self._episode_dir(episode_id) / "actions")
        for directory in self.imported_dirs():
            taken = {he.hyper_edge_id for he in result}
            result.extend(
                he
                for he in self._load_actions(directory)
                if he.hyper_edge_id not in taken
            )
        return result

    @staticmethod
    def _load_actions(directory: Path) -> list[HyperEdge]:
        """Load every HyperEdge under *directory* (recursive)."""
        result: list[HyperEdge] = []
        for path in _glob_yaml_recursive(directory):
            raw = _load_yaml(path)
            models = _validate_pydantic(
                HyperEdgeYAML, raw, path, "hyper edge"
            )
            if isinstance(models, list):
                result.extend(
                    _hyper_edge_from_model(m) for m in models
                )
            else:
                result.append(_hyper_edge_from_model(models))
        return result

    # -------------------------------------------------------------------
    # Aggregated episode data
    # -------------------------------------------------------------------

    def load_episode_data(
        self, episode_id: str, episode: Episode
    ) -> dict[str, Any]:
        """Load all episode data into a dict of entity and edge lists.

        With a cache, what was read of this very world by this very engine
        is used again.
        """
        kept = self._kept(episode_id)
        if kept is not None and kept.is_file():
            try:
                with _nothing_to_collect():
                    found = pickle.loads(kept.read_bytes())
                if isinstance(found, dict) and set(found) == _EPISODE_DATA:
                    return found
            except Exception:  # noqa: BLE001 - whatever is wrong, read again
                pass
        data = {
            "entities": self.load_entities(episode_id),
            "macro_edges": self.load_macro_edges(episode_id),
            "hyper_edges": self.load_hyper_edges(episode_id),
        }
        if kept is not None:
            self._keep(kept, data)
        return data

    def _kept(self, episode_id: str) -> Path | None:
        """Return where *episode_id* is kept as read, if there is a cache.

        The name tells the world, the episode, every file of the world and
        the engine that read them: any change makes it another one.
        """
        if self._cache is None:
            return None
        digest = hashlib.sha256(
            f"{self.fingerprint()}\0{_engine_reads()}".encode()
        ).hexdigest()[:20]
        return self._cache / (
            f"{self._world_path.name}.{episode_id}.{digest}.episode"
        )

    @staticmethod
    def _keep(kept: Path, data: dict[str, Any]) -> None:
        """Write *data* whole or not at all; a cache that fails is no error."""
        world, episode, _, _ = kept.name.rsplit(".", 3)
        try:
            kept.parent.mkdir(parents=True, exist_ok=True)
            for old in kept.parent.glob(f"{world}.{episode}.*.episode"):
                old.unlink()
            partial = kept.with_suffix(".partial")
            partial.write_bytes(pickle.dumps(data, pickle.HIGHEST_PROTOCOL))
            partial.replace(kept)
        except OSError:
            pass

    # -------------------------------------------------------------------
    # Integrity validation
    # -------------------------------------------------------------------

    def validate_world(self) -> list[str]:
        """Return every integrity problem of the world (empty = valid).

        Every reference an episode makes must point to something that exists
        IN that episode: its own entities, ``shared/`` and whatever earlier
        episodes carry over.  See ``entities/validation.py``.
        """
        from fortress_engine.entities.validation import validate_world

        return validate_world(self)

    # -------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------

    def _episode_dir(self, episode_id: str) -> Path:
        """Resolve the episode directory from an episode ID.

        Tries ``episode-XX`` (where XX is the numeric suffix of the ID)
        as the primary convention.
        """
        m = _EPISODE_DIR_RE.search(episode_id)
        if m:
            return self._world_path / f"episode-{m.group(1)}"
        # Fallback: use the episode_id directly as the directory name
        return self._world_path / episode_id

    def _load_entities_from_dir(self, directory: Path) -> list[Entity]:
        """Load Entity objects from all YAML files in *directory* (flat)."""
        result: list[Entity] = []
        for path in _glob_yaml(directory):
            raw = _load_yaml(path)
            models = _validate_pydantic(EntityYAML, raw, path, "entity")
            if isinstance(models, list):
                result.extend(_entity_from_model(m) for m in models)
            else:
                result.append(_entity_from_model(models))
        return result

    def _load_entities_from_episode_subdir(
        self, episode_id: str, subdir: str
    ) -> list[Entity]:
        """Load Entity objects from ``episode-XX/<subdir>/*.yaml``."""
        directory = self._episode_dir(episode_id) / subdir
        return self._load_entities_from_dir(directory)
