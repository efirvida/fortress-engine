# Fortress Engine — Agent Instructions

## Project identity

**Python 3.11+** interactive fiction engine. `src/` layout (PEP 517), package name `fortress-engine`.

Version 1.0.0 is released. **The project is the engine; each game is a world.** The games (La Fortaleza, Zork) live in the [fortress-games](https://github.com/efirvida/fortress-games) repository; `worlds/` has only the small ones that explain and test the engine. Implementation follows the docs; see the Testing hard gate below.

## World or engine? (MANDATORY)

The engine is a grammar. A world defines its own words, verbs, actions, puzzles, gates, links, texts and language in YAML. The normative rules are A1–A6 in `docs/tdd.md` §1.3; read them before adding a game or touching `src/`.

**Adding a game**

1. Create `<game>/` in the `fortress-games` repository and write everything there, with its licence, tests and `tui/`. Do not touch `src/`.
2. When something does not work, first ask whether the world declared it. A missing word or rule is **not** an engine limit.
3. To claim an engine limit, prove it: a tiny world, the real parser, and no way to write it. Check the "Qué falta hoy" table in §1.3 first. Never state a limit from a single failed attempt.

**Where a change goes** — the first that works: world data → shared library (`stdlib/`) → parser or narrator plugin → engine.

**Extending the engine** — only when it cannot be expressed, or the same rule must be repeated for every thing in the world:

- Take the smallest piece: an existing role where it is not accepted yet, then a parameter, a condition, a vocabulary option, new state. Never a sixth operator.
- Name and explain it without mentioning any game. If you cannot, it belongs to the world.
- Optional, and off by default: existing worlds and their tests stay unchanged.
- `validate` checks it; its state lives in `WorldState` (save, undo, replay); the solver and audit understand it or say they do not.
- Test it in a tiny world that is not the game that asked for it. Update §1.3 in the same commit, removing the row from the table.

**Porting a published game**: keep the original as a referee under the `tests/` of the game and compare command by command; never run the original's code inside the engine. `credits` in `world.yaml` names its authors and licence, says the rights stay with them, and lists what differs from the original. What the engine can do is corrected, not explained as a difference. See `zork/docs/16-zork-port.md` there.

## Quick commands

```bash
uv sync --extra dev               # or: pip install -e ".[dev]"
uv run pytest                    # run all tests (tests/ mirroring src/)
pytest -n auto                   # the same, one process per core
pytest tests/test_engine/        # single package
pytest -k "test_operators"      # single test pattern
```

CI runs the tests and the coverage gate on every pull request. There is no lint/typecheck config and no codegen. Saved games use SQLite through SQLAlchemy (`Base.metadata.create_all`); Alembic is installed but not initialized.

## Testing hard gate (MANDATORY — whole project)

This gate applies to **every slice, phase, or continuation**, before asking the user to continue, before committing, and before opening a PR:

1. Run branch coverage: `pytest --cov=src/fortress_engine --cov-branch --cov-report=term-missing -q`
2. **TOTAL coverage must be > 99%** (statements AND branches). Below that, STOP: write the missing tests first, re-run, then continue.
3. The only allowed uncovered item is provably unreachable dead code (e.g. a defensive `else` after an exhaustive dispatch), documented with a comment and justification. Anything else uncovered is a defect.
4. Tests must be **strict, not lax**: assert exact messages/values (no substring filters that pass when the validator is broken), cover failure branches (KeyError, rejected wildcards, absent predicates, dispatch fall-through), and count events where the contract says exactly one (e.g. one `turn_ended` per turn).
5. **Integration is part of coverage**: the glue between modules (loader → graph → state → operators → EventBus) must be tested together, not only each module in isolation.
6. Tests belong in the same commit as the code they verify. Never commit code without green tests + coverage above the gate.

## Docs are the spec

Implementation authority lives in three Spanish docs. Read them before writing code — they define the architecture, not just the intent:

| Doc | Role |
|-----|------|
| `docs/prd.md` | Product vision, feature scope (MoSCoW), stack, plugin system, episode/puzzle grammar |
| `docs/gdd.md` | Entity schemas, macro/micro graph design, operator pre/postconditions, turn cycle pseudocode |
| `docs/tdd.md` (2493 lines) | **Authoritative implementation spec.** Class signatures, method contracts, SQLAlchemy models, plugin interfaces, testing strategy, 36-task roadmap |

The TDD's class names are **suggestions** — you can rename them, but preserve the architecture, public interfaces, and separation of responsibilities.

The analysis of the original Fortaleza game and its Turbo Pascal source are in `fortaleza/docs/` of `fortress-games`.

## Architecture constants

These are hard design constraints. Do NOT violate them:

1. **`@dataclass` for runtime, Pydantic only for YAML validation at load time.** Pydantic never touches the hot path.
2. **`player_controlled_entities` is always a list**, never a singleton. The engine supports multi-protagonist from day one.
3. **Engine is strictly single-threaded, synchronous** for v1.0.
4. **Events are synchronous Observer pattern** (`EventBus`). No async, no callbacks.
5. **Persistence is Event Sourcing**, not state snapshots. Only state-changing actions are logged; narration events are derivable from state. Snapshots are performance caches, never the source of truth.
6. **Five atomic operators** compose ALL world logic: `TRANSFER`, `TRANSFORM`, `COMBINE`, `FLAG`, `TELEPORT`. No world-specific logic enters the engine. Their parameters may grow (§1.3, A3); their number may not.
7. **Plugins are loaded via `importlib.metadata.entry_points`**, never hardcoded imports. Parser and narrator must be swappable.

## Code conventions

- **Code identifiers (classes, methods, variables) in English.** YAML data and in-game text in the language of each world.
- **No entity type inheritance.** Entity behavior comes from components + HyperEdges, not class hierarchy. The engine is **entity-agnostic**: `Entity.type` is an opaque string owned by the world creator (e.g. `"item"`, `"room"`, `"npc"`). The engine MUST NOT validate, enumerate, or branch on entity types. World-type names like `"room"`/`"item"`/`"npc"` never appear in engine contracts — the engine's spatial vocabulary is `spatial_anchor`/`anchor` (see `add_anchor`, `from_anchor`/`to_anchor`, `start_anchor`).
- `spatial_anchor == None` means "destroyed" or "in limbo" (see Limbo Room pattern, PRD 4.3).
- Special clique values: `subject == "player"` resolves to `active_protagonist_id` at runtime. `target == "*"` and `instrument == "*"` are wildcards matching any entity of the expected type in the current anchor or inventory.
- HyperEdges are tried in order of `priority` (optional, default 0) and, within the same priority, the more specific one first (tdd.md §4.2, rule E5). This replaces `if/else` logic entirely.

## Dependencies

Core: `pyyaml>=6.0`, `pydantic>=2.0`, `sqlalchemy>=2.0`. Dev extras: `pytest>=8.0`, `pytest-cov>=5.0`, `alembic>=1.13`.

## What NOT to do

- Don't add `class`-based OOP where `@dataclass` suffices.
- Don't serialize Pydantic models into the event log — convert to plain dicts first.
- Don't log narrative events (`action_output`, `entity_entered`) to the event sourcing log. Only events with `has_effects: true`.
- Don't write game logic as conditionals. Every action must be a HyperEdge with a Clique.
- Don't add games here, nor tests that need one: write a tiny world.
