# Playing blind: a benchmark for programs that reason

A world of Fortress Engine is a set of puzzles with a single way of knowing whether
they were solved: playing. Whoever plays gets **what a person would read and nothing
else** — no state, no list of objects, no map — and answers with a command, as typed.
That is what makes it useful to measure a language model or any other program: it has
to explore, remember, form hypotheses and try them, in a world it has never seen.

- **Nothing to learn by heart.** Any folder of YAML is a world. Write one, or change
  an existing one, and no model has seen it.
- **The same every time.** A world and a seed give the same game, command by command.
  The report carries the fingerprint of the world it was played in.
- **One report for every world.** Finished or not, in how many commands, how many
  were refused, hints asked for, deaths.
- **A known ceiling.** `fortress-engine solve` plays each episode to its end by search,
  with access to the rules: it tells whether the world can be completed at all.

## In one minute

```bash
uv sync
printf 'mirar\nhablar a abuela\n' | uv run fortress-engine bench worlds/la_mina
```

Each line that comes out is a JSON object; each line that goes in is a command.

```json
{"type": "start", "protocol": 1, "name": "La mina de la abuela", "language": "es", "max_commands": 1000, "text": "Tres cristales\n…"}
{"type": "observation", "text": "Una cabaña con olor a sopa. …", "commands": 1, "episode": "mina", "done": false, "won": false}
{"type": "observation", "text": "«Toma la llave del cofre. …»", "commands": 2, "episode": "mina", "done": false, "won": false}
{"type": "report", "protocol": 1, "world_id": "la_mina", "ended": "stopped", "won": false, "commands": 2, …}
```

## Two ways in

### A program in any language

`fortress-engine bench WORLD` speaks on its standard streams, so a harness starts it
and talks to it. Or let the engine start the program that plays:

```bash
fortress-engine bench worlds/la_mina --agent "python my_agent.py" --report run.json --transcript run.txt.json
```

The agent reads the lines above on its standard input and writes one command per line
on its standard output, plain or as `{"command": "…"}`. When it stops writing, or
leaves, the game is over (`"ended": "stopped"`). With `--agent` only the report is
printed.

```python
# my_agent.py — the whole contract
import json, sys

for line in sys.stdin:
    told = json.loads(line)
    if told["type"] == "report" or told.get("done"):
        break
    print(choose_a_command(told["text"]), flush=True)   # your model goes here
```

| Option | |
|---|---|
| `--seed N` | Where luck starts (default 0) |
| `--max-commands N` | After so many the game is over (default 1000) |
| `--undo` | Turns can be taken back, so that dying is not the end |
| `--words` | The `start` line tells the verbs the world understands, as its help tells a person |
| `--watch FLAG` | A flag of the world to tell in the report, such as a score; may be repeated |
| `--report FILE`, `--transcript FILE` | Keep the report, and every command with what was told after it |
| `--cache FOLDER` | Keep episodes as read there: a large world starts at once the next time |

### From Python

```python
from fortress_engine.bench import Arena

arena = Arena("worlds/la_mina", seed=0, max_commands=200)
told = arena.reset()
while not told.done:
    told = arena.step(choose_a_command(told.text))
print(arena.report())
```

`reset()` and `step()` return an `Observation`: `text`, `commands`, `episode`, `done`
and `won`. `arena.transcript` is everything said so far; `arena.words`, the verbs.

## The report

| Field | |
|---|---|
| `ended` | `won`, `lost` (died), `quit` (said so in the game), `out_of_commands`, `stopped` (the program gave up) or `playing` |
| `won` | Whether every episode was finished |
| `commands` | Commands given |
| `turns` | Turns of the world that went by: a command that is not understood takes none |
| `refused` | Commands the world did not understand or could not carry out |
| `hints` | Hints asked for, where the world offers them |
| `deaths` | Times it died; more than one only with `--undo` |
| `episodes_completed`, `episodes` | Parts of the world finished, and how many there are |
| `places_visited` | Places it has been in, over all the episodes |
| `flags` | The flags named with `--watch` |
| `world_id`, `world_fingerprint`, `seed`, `max_commands`, `undo` | What it takes to repeat the game |

A fair comparison keeps `world_fingerprint`, `seed`, `max_commands`, `undo` and
`--words` the same, and says whether hints were allowed: they are part of the game,
so they are counted, not forbidden.

## What is and is not told

Told: the texts of the game, exactly as a person reads them, in the language of the
world; its name and language at the start. Not told: ids, flags, where things are,
which commands exist (unless `--words`), how far the goal is. Saving and loading are
not available; undoing, only with `--undo`.

## Which worlds

- `worlds/la_mina` (Spanish, 22 commands to win): darkness, a lamp that burns out, a
  locked chest. Good to check a harness.
- `worlds/el_faro` (Spanish): two protagonists who have to cooperate.
- [fortress-games](https://github.com/efirvida/fortress-games): **La Fortaleza**
  (Spanish, two parts, 88 places) and **Zork I, II and III** (English). They are long,
  hard, and published: a model may have read about them.
- **Your own.** `fortress-engine new my-world` makes a small one that can already be
  played; `validate` checks it and `solve` proves it can be finished. Since a world is
  only data, variations of one are cheap to make and nobody has seen them.
