# Fortress Engine

**Build worlds. Write no code.**

A semantic graph engine for interactive fiction. Define rooms, items, NPCs, and
puzzles as data — YAML files — and the engine brings them to life. Worlds are
just graphs; the engine is the interpreter.

## What is this?

Fortress Engine is a **data-driven virtual machine for conversational
adventures**. A narrative designer writes YAML files describing rooms, objects,
characters, and puzzles. The engine loads those files, builds a dual-layer
semantic graph, and runs the world turn by turn — parsing player commands,
validating actions through the graph, and producing output through a pluggable
narrator.

It is not a game. It is not tied to any specific world. The same engine can run
a sci-fi mystery, a fantasy dungeon crawl, or a faithful replica of a 1995 DOS
text adventure — without changing a single line of engine code.

## Inspiration

Fortress Engine was inspired by **"La Fortaleza"** (1995), a classic Spanish
text adventure by **Miguel Enrique Cepero** from Cuba's **Merchise Group**. It
was one of the most popular games of its kind in the Spanish-speaking world:
88 rooms, ~120 items, ~50 NPCs, 93 puzzles, and over 22,000 words of original
Spanish prose.

The original Turbo Pascal source code lives at
[merchise/fortaleza](https://github.com/merchise/fortaleza) on GitHub and is
also preserved, along with the port of the game, in
[fortress-games](https://github.com/efirvida/fortress-games/tree/main/fortaleza)
as a tribute and reference. Fortaleza is the first game made with the engine — proof
that a data-driven architecture can faithfully replicate a complex, hand-crafted
interactive fiction work.

## Why a graph engine?

Traditional IF engines encode game logic as nested conditionals in code: "if the
player has the key AND the door is closed AND the troll is dead, then open the
door." As worlds grow, this becomes unmaintainable spaghetti.

Fortress Engine replaces conditionals with **graph topology**:

- **Dual-layer graph**: a **Macro Graph** maps physical space (rooms and their
  connections with access predicates), while **Micro Graphs** inside each room
  model interactions between objects and characters.
- **Hyper-edges with participation cliques**: actions are not functions. They are
  nodes in the micro-graph that require a specific set of participants — player,
  target, instrument, context — to be connected in the graph. If the clique
  doesn't form, the action is impossible. Validation becomes path-finding.
- **Five atomic operators**: the entire state machine of every world boils down
  to five primitive operations — `TRANSFER`, `TRANSFORM`, `COMBINE`, `FLAG`,
  `TELEPORT`. No world-specific logic ever enters the engine.

The result: a designer defines "what connects to what" and "who participates in
which action." The engine figures out the rest.

## Quick example

A room and a passage:

```yaml
# episode-01/rooms/library.yaml
entity_id: library
type: room            # yours: the engine never looks at it
name: "la biblioteca"
components:
  description: "Estantes de madera oscura se alzan hasta el techo."
```

```yaml
# episode-01/macros/library.yaml
- macro_edge_id: library_to_tower
  from_anchor: library
  to_anchor: tower
  direction: unidirectional
  passage_name: "Puerta de roble"
  open: false
  requires_text: "Aura"            # ir roble diciendo Aura
  forbids_item: sword
  death_message: "La puerta detesta el acero. Usted ha muerto."
```

A puzzle as hyper-edges. Edges with the same verb and target are evaluated by
priority; the first whose participation clique forms wins:

```yaml
# episode-01/actions/kill.yaml
- hyper_edge_id: kill_cyclops_with_mace
  name: "Matar al cíclope"
  priority: 10
  clique: { subject: player, verb: matar, target: cyclops, instrument: mace }
  operators:
    - { type: TRANSFER, entity: cyclops, to_container: null }
    - { type: FLAG, flag: cyclops_dead, value: true }
  output: "El cíclope cae con un rugido ensordecedor."

- hyper_edge_id: kill_cyclops_with_anything
  name: "Golpear al cíclope"
  priority: 0
  clique: { subject: player, verb: matar, target: cyclops, instrument_any: true }
  operators: []
  output: "¡Tus golpes rebotan inútilmente en su piel pétrea!"
```

## Features

- **Data-driven worlds** — rooms, items, NPCs, and puzzles defined entirely in
  YAML. No code required to build an adventure.
- **Dual graph architecture** — macro graph for space, micro graphs for
  interactions. Clean separation of topology and semantics.
- **Hyper-edge action system** — actions validated through participation
  cliques, not if/else trees.
- **Five atomic operators** — `TRANSFER`, `TRANSFORM`, `COMBINE`, `FLAG`,
  `TELEPORT`. Every piece of world logic composes from these five building blocks.
- **Pluggable parser** — classic deterministic parser (37 verbs, ~180 nouns,
  partial name matching). A world can use another one.
- **Pluggable narrator** — prints the texts of the world as written. A world can use
  another one. Nothing in the engine uses AI; the plugin interfaces leave room for it.
- **Multi-episode worlds** — split large adventures into episodes with victory
  conditions, carry-over rules between parts.
- **Multi-protagonist support** — the engine treats playable characters as a
  collection from day one. Puzzle cliques can require multiple protagonists.
- **Event sourcing persistence** — saves are logs of what changed in the world, not
  snapshots. Fully replayable, fully debuggable.
- **World validation** — the loader checks for dangling references, duplicate
  priorities, undeclared flags, and unreachable rooms.

## Getting started

**Requirements:** Python 3.11+

```bash
uv sync                                    # or: pip install -e .
uv run fortress-engine run worlds/la_mina
```

Inside the game, `guardar 1` saves and `cargar 1` loads; from the terminal,
`--load 1` continues that game.

The games are in their own repository,
[fortress-games](https://github.com/efirvida/fortress-games): **La Fortaleza** (1995),
both parts, and **Zork I, II and III** as one adventure. To play them with colours,
sound, a map and pictures, use [fortress-tui](https://github.com/efirvida/fortress-tui):

```bash
uv tool install git+https://github.com/efirvida/fortress-tui
fortress-tui fortaleza
```

To create your own world, start from a small one that can already be played, add
pieces to it and check it. `add` refuses whatever would break the world:

```bash
fortress-engine new my-world
fortress-engine add entity my-world cueva --type lugar --name "la cueva"
fortress-engine add passage my-world grieta --from jardin --to cueva --name grieta
fortress-engine add action my-world gritar --verb usar --target llave --output "Tintinea."
fortress-engine list my-world
fortress-engine validate my-world
fortress-engine solve my-world      # can it be completed? shows how
fortress-engine run my-world
fortress-engine test my-world --walkthrough my-world/walkthrough.txt
```

`worlds/la_mina/` is a short game whose YAML files explain themselves: darkness, a
lamp that burns out, a chest, a cart that fills up. `worlds/el_faro/` shows two
protagonists.

`imports: ["std/es"]` in `world.yaml` gives a world the basic Spanish actions
(look, examine, take, drop). Anything the world defines itself goes first.

## A benchmark for programs that reason

A world is a set of puzzles nobody has to have seen, and playing it is the only way
to know whether they were solved. `fortress-engine bench` lets any program play
**blind**: what a person would read goes out as lines of JSON, a command comes in, and
a report tells how far it got and what it cost.

```bash
fortress-engine bench worlds/la_mina --agent "python my_agent.py" --report run.json
```

The same world and seed give the same game. See [`docs/benchmark.md`](docs/benchmark.md).

## Project structure

```
fortress-engine/
├── src/fortress_engine/   # engine source
│   ├── bench.py           # a world played blind, and measured
│   ├── cli/               # command-line interface
│   ├── engine/            # core: graph engine, turn orchestrator
│   ├── entities/          # entity system (UUID, components, anchors)
│   ├── events/            # event bus (engine ↔ UI communication)
│   ├── persistence/       # event sourcing + repository interface
│   ├── plugins/           # parser and narrator plugin interfaces
│   └── stdlib/            # ready-made actions a world can import (data)
├── worlds/
│   ├── la_mina/           # a short, commented world to learn from
│   └── el_faro/           # a small world with two protagonists
├── tests/                 # pytest suite
├── docs/                  # design documents (PRD, GDD, TDD)
├── pyproject.toml
└── LICENSE
```

## Documentation

Design documents live in [`docs/`](docs/):

| Document | Description |
|----------|-------------|
| [`prd.md`](docs/prd.md) | Product Requirements Document — architecture, features, roadmap |
| [`gdd.md`](docs/gdd.md) | Game Design Document — narrative design, world-building conventions |
| [`tdd.md`](docs/tdd.md) | Technical Design Document — implementation details, stack decisions |
| [`benchmark.md`](docs/benchmark.md) | Playing a world blind, to measure a program that reasons |

## License

Fortress Engine is licensed under the **GNU General Public License v3.0**
([LICENSE](LICENSE)).

## Credits

- **Miguel Enrique Cepero** — author of the original "La Fortaleza" (1995),
  without which this project would not exist.
- **Merchise Group** — the Cuban software collective that published the original
  game and preserved its source code for over two decades.
- **Marc Blank** and **Dave Lebling** — authors of *Zork I, II and III* (Infocom,
  1980–1982), after the mainframe *Zork* they wrote at MIT with **Tim Anderson** and
  **Bruce Daniels**.
- **Microsoft's Open Source Programs Office**, **Team Xbox** and **Activision** —
  [published the source code](https://opensource.microsoft.com/blog/2025/11/20/preserving-code-that-shaped-generations-zork-i-ii-and-iii-go-open-source/)
  of the three *Zork* under the MIT licence in November 2025.
- **Jason Scott** (Internet Archive) — preserved that code since 2019 in the
  repositories where it is published:
  [zork1](https://github.com/historicalsource/zork1),
  [zork2](https://github.com/historicalsource/zork2) and
  [zork3](https://github.com/historicalsource/zork3).

## Status

**1.0.0.** The example worlds and the games of `fortress-games` can be completed
from start to end, saved and continued.

What each version brings is in [`CHANGELOG.md`](CHANGELOG.md). AI is not planned
work: it is something the architecture must allow without being redesigned.

Contributions, ideas, and bug reports are welcome.
